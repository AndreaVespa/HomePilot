import asyncio
import copy
import plistlib
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch
from homepilot.apply import build_target,make_archive,signature,execute,BackupStore
from homepilot.layout import parse_layout
from homepilot.planner import build_plan,exported_design,validate_external
from homepilot.sample import icon
from homepilot import __main__ as server

RAW=[[icon("Telefono","com.apple.mobilephone")],
     [icon("Wallet","demo.wallet"),icon("Satispay","demo.satispay"),icon("ChatGPT","demo.chat")],
     [icon("Maps","demo.maps"),icon("ChatGPT","demo.chat")]]
INSTALLED={i:{"ApplicationType":"System" if i.startswith("com.apple") else "User"} for i in
           ("com.apple.mobilephone","demo.wallet","demo.satispay","demo.chat","demo.maps","demo.library")}
INSTALLED["com.apple.hidden"]={"ApplicationType":"System","SBAppTags":["hidden"]}
INSTALLED["demo.plugin"]={"ApplicationType":"Plugin"}
def plan(raw=RAW):
    layout=parse_layout(raw)
    assign={a["ref"]:{"demo.wallet":"Finanza","demo.satispay":"Finanza","demo.chat":"AI","demo.maps":"Trasporti"}[a["id"]] for a in layout["apps"] if not a["dock"]}
    return build_plan(layout,[],assign,strategy="thematic",designed_pages=[
        {"title":"Quotidiano","items":[{"folder":"Finanze","apps":["1.1","1.0"]},"1.2","2.1","2.0"]}])
class Fake:
    def __init__(self,raw=RAW,installed=INSTALLED,accept=True):
        self.raw=copy.deepcopy(raw);self.installed=installed;self.accept=accept;self.calls=[];self.reads=0
    async def inspect(self):return copy.deepcopy(self.raw),copy.deepcopy(self.installed)
    async def read(self):self.reads+=1;return copy.deepcopy(self.raw)
    async def send(self,a):
        self.calls.append(copy.deepcopy(a))
        if self.accept:
            def dec(x):
                if isinstance(x,str):return icon(x,x)
                if x.get("listType")=="folder":return {**x,"iconLists":[[dec(c) for c in p] for p in x["iconLists"]]}
                return x
            self.raw=[[dec(x) for x in a["buttonBar"]]]+[[dec(x) for x in p] for p in a["iconLists"]]
class Construction(unittest.TestCase):
    def test_archive_has_ignored_folder_and_duplicates(self):
        target,extra=build_target(RAW,plan())
        archive=make_archive(target,INSTALLED)
        self.assertEqual(extra,0)
        self.assertEqual(archive["ignored"],["com.apple.hidden","demo.library"])
        self.assertEqual(archive["buttonBar"],["com.apple.mobilephone"])
        self.assertEqual(archive["iconLists"][0][0]["iconLists"],[["demo.satispay","demo.wallet"]])
        self.assertEqual(archive["iconLists"][0].count("demo.chat"),2)
    def test_export_rebound_only_on_exact_capture(self):
        layout=parse_layout(RAW);p=plan()
        result=exported_design(layout,[],"new-capture",p)
        self.assertEqual(result["capture"],"new-capture")
        assignments,favs=validate_external(layout,[],{},"new-capture",result)
        new=build_plan(layout,[],assignments,strategy="thematic",favorites=favs,designed_pages=result["pages"])
        self.assertEqual(p["visual"]["pages"],new["visual"]["pages"])
        with self.assertRaises(ValueError):exported_design(parse_layout([[],[icon("A","a")]]),[],"new",p)
    def test_unrecognized_protected_or_incomplete_inventory_never_written(self):
        with self.assertRaises(ValueError):make_archive(RAW,{"demo.wallet":{"ApplicationType":"User"}})
        with self.assertRaises(ValueError):make_archive([[],[{"displayIdentifier":"123e4567-e89b-12d3-a456-426614174000"}]],INSTALLED)
    def test_widget_instance_and_config_preserved(self):
        raw=copy.deepcopy(RAW)
        w={"iconType":"custom","gridSize":"small","bundleIdentifier":"demo.weather","userSelectedElementIdentifier":"unique-widget","iconLists":[]}
        raw.append([w])
        target,extra=build_target(raw,plan(raw))
        self.assertEqual(extra,1)
        archive=make_archive(target,INSTALLED)
        self.assertEqual(archive["iconLists"][-1][0]["uniqueIdentifier"],"unique-widget")
        self.assertEqual(archive["iconLists"][-1][0]["bundleIdentifier"],"demo.weather")

class Transaction(unittest.IsolatedAsyncioTestCase):
    async def test_apply_and_restore_are_verified(self):
        with tempfile.TemporaryDirectory() as d:
            store=BackupStore(d);fake=Fake()
            result=await execute("device",RAW,plan(),transport=fake,backups=store,delay=0)
            self.assertTrue(result["match"]);self.assertEqual(len(fake.calls),1)
            self.assertGreaterEqual(fake.reads,3)
            self.assertEqual(store.load_latest("device")["raw"],RAW)
            restored=await execute("device",RAW,None,transport=fake,backups=store,restore=True,delay=0)
            self.assertTrue(restored["match"]);self.assertEqual(signature(fake.raw),signature(RAW))
            self.assertEqual(len(fake.calls),2)
    async def test_failed_write_never_retried(self):
        with tempfile.TemporaryDirectory() as d:
            store=BackupStore(d);fake=Fake(accept=False)
            result=await execute("device",RAW,plan(),transport=fake,backups=store,delay=0)
            self.assertFalse(result["match"]);self.assertEqual(len(fake.calls),1)
            self.assertEqual(store.load_latest("device")["raw"],RAW)
    async def test_stale_capture_and_backup_failure_no_write(self):
        with tempfile.TemporaryDirectory() as d:
            fake=Fake();fake.raw[1].reverse()
            with self.assertRaises(ValueError):await execute("device",RAW,plan(),transport=fake,backups=BackupStore(d),delay=0)
            self.assertEqual(fake.calls,[])
            fake=Fake();store=BackupStore(d)
            with patch.object(store,"save",side_effect=OSError("disk")):
                with self.assertRaises(OSError):await execute("device",RAW,plan(),transport=fake,backups=store,delay=0)
            self.assertEqual(fake.calls,[])

class Endpoint(unittest.TestCase):
    def setUp(self):
        import http.server
        self.http=http.server.ThreadingHTTPServer(("127.0.0.1",0),server.Handler)
        self.origin=f"http://127.0.0.1:{self.http.server_port}"
        self.thread=threading.Thread(target=self.http.serve_forever,daemon=True);self.thread.start()
    def tearDown(self):
        self.http.shutdown();self.http.server_close();self.thread.join()
    def request(self,path,body):
        import json,urllib.request
        req=urllib.request.Request(self.origin+"/api/"+path,data=json.dumps(body).encode(),headers={"Content-Type":"application/json","Origin":self.origin,"X-HomePilot-Token":server.TOKEN})
        with urllib.request.urlopen(req,timeout=4) as r:return json.load(r)
    def test_apply_requires_real_capture_revision_confirmation_and_blocks_repeats(self):
        import urllib.error
        with patch("homepilot.__main__.execute_apply",new_callable=AsyncMock,return_value={"match":True,"status":"verified"}) as apply:
            capture=server.capture(RAW,"DEMO")
            with self.assertRaises(urllib.error.HTTPError):self.request("apply",{"confirm":True})
            real=server.capture(RAW,"iPhone USB · lettura reale","fake-serial")
            key={"capture_id":real["capture_id"],"fingerprint":real["fingerprint"]}
            with patch("homepilot.__main__.memory_for",return_value=({"categories":{},"favorites":[]},None)):
                p=self.request("plan",{**key,"mode":"offline","strategy":"thematic"})
            with self.assertRaises(urllib.error.HTTPError):self.request("apply",{**key,"confirm":True,"revision":0})
            with self.assertRaises(urllib.error.HTTPError):self.request("apply",{**key,"revision":p["revision"]})
            apply.assert_not_awaited()
            result=self.request("apply",{**key,"confirm":True,"revision":p["revision"]})
            self.assertTrue(result["match"]);apply.assert_awaited_once()
            with self.assertRaises(urllib.error.HTTPError):self.request("apply",{**key,"confirm":True,"revision":p["revision"]})
            apply.assert_awaited_once()
