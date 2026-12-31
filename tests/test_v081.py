"""Regression: consecutive external proposals on the same capture."""
import json
import os
from pathlib import Path
import subprocess
import shutil
import threading
import unittest
import urllib.request
import urllib.error
from http.server import ThreadingHTTPServer
from homepilot import __main__ as server
from homepilot.sample import icon
from homepilot.planner import external_prompt
try:
    from playwright.sync_api import sync_playwright, expect
except ImportError:
    sync_playwright=None

RAW=[[],[icon("Wallet","demo.wallet"),icon("Satispay","demo.satispay"),
         icon("ChatGPT","demo.chatgpt"),icon("Claude","demo.claude"),icon("Maps","demo.maps")]]
ASSIGNMENTS={"1.0":"Finanza","1.1":"Finanza","1.2":"AI","1.3":"AI","1.4":"Trasporti"}

def payload(capture_id,second=False):
    return {"capture":capture_id,"assignments":ASSIGNMENTS,
            "favorites":["1.3"] if second else ["1.0"],
            "pages":[{"title":"Nuova" if second else "Prima",
                      "items":[{"folder":"Finanze","apps":["1.0","1.1"]},"1.3","1.2","1.4"] if second else ["1.0","1.1","1.2","1.3","1.4"]}]}

class ConsecutiveProposals(unittest.TestCase):
    def setUp(self):
        self.http=ThreadingHTTPServer(("127.0.0.1",0),server.Handler)
        self.origin=f"http://127.0.0.1:{self.http.server_port}"
        self.thread=threading.Thread(target=self.http.serve_forever,daemon=True);self.thread.start()
        self.capture=server.capture(RAW,"DEMO · dati simulati")
    def tearDown(self):
        self.http.shutdown();self.http.server_close();self.thread.join()
    def request(self,path,body=None):
        req=urllib.request.Request(self.origin+"/api/"+path,data=json.dumps(body or {}).encode(),
            headers={"Content-Type":"application/json","Origin":self.origin,"X-HomePilot-Token":server.TOKEN})
        with urllib.request.urlopen(req,timeout=4) as response:return json.load(response)
    def import_plan(self,external,manual=None):
        return self.request("plan",{"fingerprint":self.capture["fingerprint"],"capture_id":self.capture["capture_id"],
                                    "mode":"external","strategy":"balanced","favorites":manual or [],"external":external})
    def test_api_replacement_and_invalid_keeps_last_revision(self):
        first=self.import_plan(payload(self.capture["capture_id"]),["1.2"])
        self.assertEqual(first["favorites"],["1.2","1.0"])
        self.assertEqual(first["manual_favorites"],["1.2"])
        self.assertTrue(first["designed"]) # pages must not be silently ignored
        second=self.import_plan(payload(self.capture["capture_id"],True),first["manual_favorites"])
        self.assertGreater(second["revision"],first["revision"])
        self.assertEqual(second["favorites"],["1.2","1.3"])
        self.assertEqual(second["visual"]["pages"][0][0]["name"],"Finanze")
        self.assertEqual(self.request("session")["plan"],second)
        self.assertEqual(second["visual"]["page_titles"],["Nuova"])
        with self.assertRaises(urllib.error.HTTPError):
            self.import_plan(payload("old",True))
        self.assertEqual(self.request("session")["plan"],second)
    def test_manual_favorite_still_protected(self):
        with self.assertRaises(urllib.error.HTTPError) as err:
            self.import_plan(payload(self.capture["capture_id"],True),["1.0"])
        self.assertIn("Wallet",json.load(err.exception)["error"])
    def test_prompt_requests_verification_and_finances(self):
        prompt=external_prompt(self.capture,[],{},"test")
        self.assertIn("scheda Apple App Store",prompt)
        self.assertIn("cartella Finanze",prompt)
        self.assertIn("cartella Salute",prompt)
        self.assertIn("non inventare un'identità",prompt)
    @unittest.skipUnless(shutil.which("node"),"Node opzionale per il test JS")
    def test_javascript_import_handler(self):
        subprocess.run(["node",str(Path(__file__).with_name("test_external_import.js"))],check=True,capture_output=True,text=True)
    @unittest.skipUnless(sync_playwright and (Path("/usr/lib/chromium/chromium").is_file() or os.environ.get("HOME_PILOT_TEST_BROWSER")),"Browser reale non disponibile (test UI opzionale)")
    def test_browser_paste_replaces_previous_visual(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=os.environ.get("HOME_PILOT_TEST_BROWSER","/usr/lib/chromium/chromium"),headless=True,args=["--no-sandbox"])
            try:
                page=browser.new_page()
                page.goto(self.origin)
                expect(page.locator("#count")).to_contain_text("5 app")
                page.locator("#mode").select_option("external")
                page.locator("#strategy").select_option("balanced")
                page.locator("#inventory summary").click()
                page.get_by_role("checkbox",name="Accesso rapido ChatGPT").check()
                page.locator("#external-result").fill(json.dumps(payload(self.capture["capture_id"])))
                expect(page.locator("#external-state")).to_contain_text("Proposta 1 applicata")
                expect(page.locator("#theme-nav")).to_contain_text("Prima")
                expect(page.get_by_role("checkbox",name="Accesso rapido Wallet")).not_to_be_checked()
                expect(page.get_by_role("checkbox",name="Accesso rapido ChatGPT")).to_be_checked()
                page.locator("#external-result").fill(json.dumps(payload(self.capture["capture_id"],True)))
                expect(page.locator("#external-state")).to_contain_text("Proposta 2 applicata")
                expect(page.locator("#theme-nav")).to_contain_text("Nuova")
                expect(page.locator("#proposed-phone").get_by_role("button",name="Apri cartella Finanze")).to_be_visible()
                expect(page.locator("#proposed-phone").locator(".phone-app").filter(has_text="Wallet")).to_have_count(0)
                page.locator("#external-result").fill(json.dumps(payload("wrong",True)))
                expect(page.locator("#external-state")).to_contain_text("Non applicato")
                expect(page.locator("#theme-nav")).to_contain_text("Nuova")
                self.assertEqual(self.request("session")["plan"]["revision"],2)
            finally: browser.close()
