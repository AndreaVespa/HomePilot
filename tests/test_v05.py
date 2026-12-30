import asyncio
import json
import threading
import unittest
import urllib.request
import urllib.error
from http.server import ThreadingHTTPServer
from unittest.mock import patch, AsyncMock, MagicMock
from collections import Counter
import sys
import types
from homepilot import __main__ as server
from homepilot.discovery import discover
from homepilot.device import read_usb, read_visual_assets
from homepilot.layout import parse_layout
from homepilot.sample import DEMO
from homepilot.planner import build_plan
from homepilot.visual import move_preview
from test_visual import nodes

class MoveTest(unittest.TestCase):
    def test_move_is_lossless_and_original_immutable(self):
        plan=build_plan(parse_layout(DEMO),[],strategy="compact")
        moved=move_preview(plan,0,0,23)
        self.assertEqual(moved["visual"]["pages"][0][23],plan["visual"]["pages"][0][0])
        self.assertIsNone(plan["visual"]["pages"][0][23])
        self.assertEqual(Counter(n["ref"] for n in nodes(moved["visual"]) if n["kind"]=="app"),
                         Counter(n["ref"] for n in nodes(plan["visual"]) if n["kind"]=="app"))
    def test_move_cannot_override_anchor_or_bad_slot(self):
        plan=build_plan(parse_layout(DEMO),["1.0"])
        for src,dst in [(0,1),(1,0),(1,100),(-1,1),(True,1)]:
            with self.subTest(src=src,dst=dst):
                with self.assertRaises(ValueError): move_preview(plan,0,src,dst)

class ConnectionTest(unittest.IsolatedAsyncioTestCase):
    async def test_sdk_fallback(self):
        with patch("homepilot.discovery.platform.system",return_value="Windows"),patch("homepilot.discovery.version",return_value="11.84.0"),patch("homepilot.discovery.windows_mux_probe",new_callable=AsyncMock,side_effect=ConnectionRefusedError()),patch("homepilot.discovery.sdk_probe",new_callable=AsyncMock,return_value=["USB"]):
            result=await discover()
        self.assertTrue(result["ok"])
        self.assertEqual(result["usb"],1)
        self.assertEqual(result["method"],"SDK USBMux")

    async def test_wrong_device_never_paired_for_assets(self):
        create=AsyncMock()
        provider=types.SimpleNamespace(create_using_usbmux=create)
        service=types.SimpleNamespace(SpringBoardServicesService=MagicMock())
        usb=types.SimpleNamespace(list_devices=AsyncMock(return_value=[types.SimpleNamespace(serial="other",connection_type="USB")]))
        with patch.dict(sys.modules,{"pymobiledevice3.lockdown":provider,"pymobiledevice3.services.springboard":service,"pymobiledevice3.usbmux":usb}):
            with self.assertRaisesRegex(RuntimeError,"non è più collegato"):
                await read_visual_assets(parse_layout(DEMO)["fingerprint"],[],serial="original")
        create.assert_not_awaited()

    async def test_pairing_failure_guidance(self):
        provider=types.SimpleNamespace(create_using_usbmux=AsyncMock(side_effect=RuntimeError("private")))
        service=types.SimpleNamespace(SpringBoardServicesService=MagicMock())
        usb=types.SimpleNamespace(list_devices=AsyncMock(return_value=[types.SimpleNamespace(serial="test",connection_type="USB")]))
        with patch.dict(sys.modules,{"pymobiledevice3.lockdown":provider,"pymobiledevice3.services.springboard":service,"pymobiledevice3.usbmux":usb}):
            with self.assertRaisesRegex(RuntimeError,"Autorizza questo computer"):
                await read_usb()

class SessionTest(unittest.TestCase):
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
    def test_manual_edit_and_move_restored_without_model(self):
        layout=self.request("demo")
        key={"fingerprint":layout["fingerprint"],"capture_id":layout["capture_id"]}
        with patch("homepilot.__main__.ollama_assign",side_effect=AssertionError("unexpected AI")):
            plan=self.request("plan",{**key,"mode":"offline","strategy":"compact"})
            ref=plan["classification"][0]["ref"]
            revised=self.request("revise",{**key,"revision":plan["revision"],"changes":{ref:"Fitness"}})
        row=next(a for a in revised["classification"] if a["ref"]==ref)
        self.assertEqual((row["category"],row["source"]),("Fitness","Manuale"))
        with self.assertRaises(urllib.error.HTTPError):
            self.request("revise",{**key,"revision":plan["revision"],"changes":{ref:"Giochi"}})
        moved=self.request("move",{**key,"revision":revised["revision"],"page":0,"from":0,"to":23})
        saved=self.request("session")
        self.assertEqual(saved["plan"],moved)
        self.assertNotIn("serial",saved["layout"])

    def test_cache_and_capture_identity(self):
        with patch("homepilot.__main__.read_usb",new_callable=AsyncMock,return_value=(DEMO,"private-serial")):
            layout=self.request("usb")
            key={"fingerprint":layout["fingerprint"],"capture_id":layout["capture_id"]}
            ident=layout["apps"][0]["id"]
            fake={"icons":{ident:"testPNG"},"reference":"preview","failed":[]}
            with patch("homepilot.__main__.read_visual_assets",new_callable=AsyncMock,return_value=fake) as read:
                self.assertEqual(self.request("assets",{**key,"ids":[ident],"wallpaper":True}),fake)
                self.assertEqual(self.request("assets",{**key,"ids":[ident],"wallpaper":True}),fake)
                read.assert_awaited_once()
                self.assertEqual(read.call_args.kwargs["serial"],"private-serial")
            saved=self.request("session")
            self.assertEqual(saved["icons"],fake["icons"])
            self.assertNotIn("private-serial",json.dumps(saved))
            replacement=self.request("usb")
            self.assertNotEqual(layout["capture_id"],replacement["capture_id"])
            with self.assertRaises(urllib.error.HTTPError):
                self.request("assets",{**key,"ids":[ident]})
