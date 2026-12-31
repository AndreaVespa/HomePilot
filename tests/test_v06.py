import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, AsyncMock
from collections import Counter
import threading
import urllib.request
import urllib.error
from http.server import ThreadingHTTPServer
from homepilot.preferences import Preferences
from homepilot.planner import build_plan, ollama_assign
from homepilot.layout import parse_layout
from homepilot.sample import DEMO, icon
from homepilot import __main__ as server
from test_visual import nodes

class MemoryTest(unittest.TestCase):
    def test_roundtrip_preserves_unseen_favorites_and_reset(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"prefs.json"
            prefs=Preferences(path)
            self.assertEqual(prefs.read()["categories"],{})
            self.assertFalse(path.exists())
            prefs.update(categories={"demo.a":"Fitness"},favorites=["demo.a","demo.b"],visible_ids={"demo.a","demo.b"})
            prefs.update(favorites=["demo.c"],visible_ids={"demo.a","demo.c"})
            data=Preferences(path).read()
            self.assertEqual(data["categories"],{"demo.a":"Fitness"})
            self.assertEqual(data["favorites"],["demo.b","demo.c"])
            self.assertEqual(prefs.reset()["favorites"],[])
    def test_corrupt_file_never_overwritten_implicitly(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"prefs.json";path.write_text("{bad")
            prefs=Preferences(path)
            with self.assertRaises(RuntimeError): prefs.update(categories={"demo.a":"Media"})
            self.assertEqual(path.read_text(),"{bad")
            self.assertEqual(prefs.reset()["categories"],{})
    def test_invalid_category_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            prefs=Preferences(Path(d)/"prefs.json")
            with self.assertRaises(ValueError): prefs.update(categories={"demo.a":"fake"})

class PriorityTest(unittest.TestCase):
    def test_quick_apps_first_and_anchored_pins_win(self):
        layout=parse_layout(DEMO)
        plan=build_plan(layout,["1.0"],strategy="compact",favorites=["1.0","1.1","1.2"])
        self.assertEqual(plan["visual"]["pages"][0][0]["ref"],"1.0")
        self.assertEqual([n["ref"] for n in plan["visual"]["pages"][0][1:3]],["1.1","1.2"])
        self.assertEqual(plan["quick_count"],2)
        self.assertEqual(Counter(n["ref"] for n in nodes(plan["visual"]) if n["kind"]=="app"),
                         Counter(a["ref"] for a in layout["apps"]))
    def test_memory_precedes_catalog_and_ai(self):
        layout=parse_layout([[],[icon("Amazon Alexa","com.amazon.echo"),icon("Mystery","demo.unknown")]])
        learned={"com.amazon.echo":"Media","demo.unknown":"Fitness"}
        with patch("homepilot.planner._request",side_effect=AssertionError("no inference needed")):
            assignments=ollama_assign(layout,[],learned=learned)
        plan=build_plan(layout,[],assignments,learned=learned)
        self.assertEqual([r["category"] for r in plan["classification"]],["Media","Fitness"])
        self.assertEqual([r["source"] for r in plan["classification"]],["Remembered","Remembered"])

class MemoryHttpTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.http=ThreadingHTTPServer(("127.0.0.1",0),server.Handler)
        cls.origin="http://127.0.0.1:"+str(cls.http.server_port)
        cls.thread=threading.Thread(target=cls.http.serve_forever,daemon=True);cls.thread.start()
    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown();cls.http.server_close();cls.thread.join()
    def request(self,path,body=None):
        req=urllib.request.Request(self.origin+"/api/"+path,data=json.dumps(body or {}).encode(),
            headers={"Content-Type":"application/json","Origin":self.origin,"X-HomePilot-Token":server.TOKEN})
        with urllib.request.urlopen(req,timeout=4) as response:return json.load(response)
    def key(self,layout):
        return {"fingerprint":layout["fingerprint"],"capture_id":layout["capture_id"]}
    def test_persistence_reacquisition_and_demo_isolation(self):
        with tempfile.TemporaryDirectory() as d,patch("homepilot.__main__.preferences",Preferences(Path(d)/"prefs.json")),patch("homepilot.__main__.read_usb",new_callable=AsyncMock,return_value=(DEMO,"private-serial")):
            layout=self.request("usb");key=self.key(layout)
            plan=self.request("plan",{**key,"mode":"offline","favorites":["1.1"],"remember_favorites":True})
            self.assertEqual(plan["quick_count"],1)
            revised=self.request("revise",{**key,"revision":plan["revision"],"changes":{"1.2":"Fitness"},"remember":True})
            self.assertEqual(next(r for r in revised["classification"] if r["ref"]=="1.2")["source"],"Manual")
            # Reacquire: only stable bundle IDs matter, not original session references.
            second=self.request("usb")
            mem=self.request("memory")
            self.assertEqual(mem["favorites"],["1.1"])
            self.assertEqual(mem["category_count"],1)
            generated=self.request("plan",{**self.key(second),"mode":"offline","favorites":mem["favorites"]})
            row=next(r for r in generated["classification"] if r["ref"]=="1.2")
            self.assertEqual((row["category"],row["source"]),("Fitness","Remembered"))
            demo=self.request("demo");dp=self.request("plan",{**self.key(demo),"mode":"offline","remember_favorites":True})
            self.request("revise",{**self.key(demo),"revision":dp["revision"],"changes":{"1.2":"Work"},"remember":True})
            self.assertFalse(self.request("memory")["enabled"])
            with self.assertRaises(urllib.error.HTTPError): self.request("memory-reset",{"confirm":True})
            last=self.request("usb")
            self.assertEqual(self.request("memory")["category_count"],1)
            self.request("memory-reset",{"confirm":True})
            self.assertEqual(self.request("memory")["category_count"],0)
            self.assertIsNone(self.request("session")["plan"])
    def test_ai_failure_explicitly_falls_back(self):
        layout=self.request("demo")
        with patch("homepilot.__main__.ollama_assign",side_effect=RuntimeError("AI failure")):
            plan=self.request("plan",{**self.key(layout),"mode":"ollama"})
        self.assertEqual(plan["mode"],"offline")
        self.assertEqual(plan["requested_mode"],"ollama")
        self.assertIn("Ollama",plan["ai_warning"])
        self.assertEqual(plan["app_count"],len(layout["apps"]))
