import base64
import copy
import json
import plistlib
import threading
import unittest
from unittest.mock import patch, AsyncMock, MagicMock
from collections import Counter
import urllib.request
import urllib.error
from http.server import ThreadingHTTPServer
import asyncio
import sys
import types
from homepilot.layout import parse_layout
from homepilot.sample import DEMO, icon
from homepilot.planner import build_plan, ollama_assign, CATEGORIES
from homepilot import __main__ as server
from homepilot.device import read_usb

class LayoutTest(unittest.TestCase):
    def setUp(self):
        self.raw=copy.deepcopy(DEMO)
        self.layout=parse_layout(self.raw)
    def test_inventory(self):
        self.assertEqual(len(self.layout["apps"]),16)
        self.assertEqual(len(self.layout["protected"]),1)
        self.assertEqual(self.layout["pages"],2)
        self.assertEqual(len([a for a in self.layout["apps"] if a["dock"]]),2)
    def test_nested_folder_and_dupes(self):
        self.raw[2].append(copy.deepcopy(self.raw[1][0]))
        layout=parse_layout(self.raw)
        matching=[a for a in layout["apps"] if a["id"]=="net.whatsapp.WhatsApp"]
        self.assertEqual(len(matching),2)
        self.assertTrue(all(a["duplicate"] for a in matching))
        self.assertEqual(len(set(a["ref"] for a in matching)),2)
    def test_unknown_webclip_and_gap_protected(self):
        self.raw[2].extend([{"bundleIdentifier":"com.apple.mobilesafari","displayIdentifier":"clip","displayName":"Web clip"}, None])
        # Property lists cannot encode None in XML; binary plist does.
        layout=parse_layout(self.raw)
        self.assertEqual(len(layout["apps"]),16)
        self.assertEqual(len(layout["protected"]),3)
    def test_unknown_layout_rejected(self):
        for bad in [None,{},[],[{}]]:
            with self.assertRaises(ValueError): parse_layout(bad)
    def test_plan_lossless_and_original_unchanged(self):
        pinned=[self.layout["apps"][2]["ref"]]
        before=copy.deepcopy(self.raw)
        plan=build_plan(self.layout,pinned)
        seen=[a["ref"] for f in plan["folders"] for a in f["apps"]]+[a["ref"] for a in plan["retained"]]
        self.assertEqual(Counter(seen),Counter(a["ref"] for a in self.layout["apps"]))
        self.assertEqual(before,self.raw)
        self.assertTrue(plan["preview_only"])
        self.assertTrue(any(a["ref"]==pinned[0] for a in plan["retained"]))
    def test_folder_capacity(self):
        raw=[[],[icon("Instagram","demo.instagram."+str(i)) for i in range(23)]]
        plan=build_plan(parse_layout(raw),[])
        self.assertEqual([len(x) for x in plan["folders"][0]["folder_pages"]],[9,9,5])
    def test_reject_incomplete_or_unknown_assignments(self):
        with self.assertRaises(ValueError): build_plan(self.layout,[],{})
        with self.assertRaises(ValueError): build_plan(self.layout,["unknown"])
    def test_ollama_response_validation(self):
        self.raw[2].extend([icon("Unknown A","demo.unknown.a"),icon("Unknown B","demo.unknown.b")])
        self.layout=parse_layout(self.raw)
        apps=[a for a in self.layout["apps"] if a["name"].startswith("Unknown")]
        model={"models":[{"name":"qwen3:4b","size":2500000000}]}
        rows=[{"ref":a["ref"],"category":"Other"} for a in apps]
        with patch("homepilot.planner._request",side_effect=[model,{"message":{"content":json.dumps({"assignments":rows})}}]):
            self.assertEqual(len(ollama_assign(self.layout,[])),len([a for a in self.layout["apps"] if not a["dock"]]))
        rows[-1]=rows[0]
        with patch("homepilot.planner._request",side_effect=[model,{"message":{"content":json.dumps({"assignments":rows})}}]):
            with self.assertRaises(RuntimeError): ollama_assign(self.layout,[])
    def test_remote_model_rejected(self):
        self.raw[2].append(icon("Unknown","demo.unknown"))
        self.layout=parse_layout(self.raw)
        with patch("homepilot.planner._request",return_value={"models":[{"name":"qwen3:4b","size":2500000000,"remote_host":"example.org"}]}):
            with self.assertRaises(RuntimeError): ollama_assign(self.layout,[])

class UsbTest(unittest.TestCase):
    def test_usb_reads_and_closes(self):
        fake_client=MagicMock()
        fake_client.__aenter__=AsyncMock(return_value=fake_client)
        fake_client.__aexit__=AsyncMock(return_value=False)
        fake_service=MagicMock()
        fake_service.__aenter__=AsyncMock(return_value=fake_service)
        fake_service.__aexit__=AsyncMock(return_value=False)
        fake_service.get_icon_state=AsyncMock(return_value=DEMO)
        create=AsyncMock(return_value=fake_client)
        provider=types.SimpleNamespace(create_using_usbmux=create)
        service=types.SimpleNamespace(SpringBoardServicesService=MagicMock(return_value=fake_service))
        usb=types.SimpleNamespace(list_devices=AsyncMock(return_value=[types.SimpleNamespace(serial="fake",connection_type="USB")]))
        with patch.dict(sys.modules,{"pymobiledevice3.lockdown":provider,"pymobiledevice3.services.springboard":service,"pymobiledevice3.usbmux":usb}):
            self.assertEqual(asyncio.run(read_usb()),DEMO)
        create.assert_awaited_once_with(serial="fake",connection_type="USB",pair_timeout=30)
        fake_service.get_icon_state.assert_awaited_once_with(format_version="2")
        fake_service.__aexit__.assert_awaited_once()
        fake_client.__aexit__.assert_awaited_once()

class HttpTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.http=ThreadingHTTPServer(("127.0.0.1",0),server.Handler)
        cls.origin="http://127.0.0.1:"+str(cls.http.server_port)
        cls.thread=threading.Thread(target=cls.http.serve_forever,daemon=True);cls.thread.start()
    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown();cls.http.server_close();cls.thread.join()
    def request(self,path,body,token=True):
        headers={"Content-Type":"application/json","Origin":self.origin}
        if token: headers["X-HomePilot-Token"]=server.TOKEN
        req=urllib.request.Request(self.origin+"/api/"+path,data=json.dumps(body).encode(),headers=headers)
        with urllib.request.urlopen(req,timeout=3) as response:return json.load(response)
    def test_demo_plan_snapshot(self):
        with urllib.request.urlopen(self.origin+"/",timeout=3) as response:
            self.assertIn(b"HomePilot",response.read())
        capture=self.request("demo",{})
        plan=self.request("plan",{"fingerprint":capture["fingerprint"],"pinned":[],"mode":"offline"})
        self.assertEqual(plan["app_count"],16)
        snap=self.request("snapshot",{"fingerprint":capture["fingerprint"]})
        self.assertEqual(plistlib.loads(base64.b64decode(snap["base64"])),DEMO)
        imported=self.request("import",{"data":snap["base64"]})
        self.assertEqual(imported["fingerprint"],capture["fingerprint"])
    def test_reject_requests_without_token(self):
        with self.assertRaises(urllib.error.HTTPError) as err:self.request("demo",{},token=False)
        self.assertEqual(err.exception.code,403)
    def test_apply_requires_explicit_confirmation(self):
        with self.assertRaises(urllib.error.HTTPError) as err:self.request("apply",{})
        self.assertEqual(err.exception.code,400)
    def test_stale_snapshot_rejected(self):
        self.request("demo",{})
        with self.assertRaises(urllib.error.HTTPError) as err:self.request("plan",{"fingerprint":"bad","mode":"offline"})
        self.assertEqual(err.exception.code,400)
if __name__=="__main__":unittest.main()
