import copy
import json
import struct
import threading
import unittest
from collections import Counter
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from unittest.mock import patch,AsyncMock
import urllib.error
import urllib.request
from homepilot.layout import parse_layout
from homepilot.sample import icon,DEMO
from homepilot.planner import build_plan,THEMES,external_prompt,validate_external,ollama_assign,ai_status
from homepilot.visual import move_preview
from homepilot.mirror import MirrorSession
from homepilot.verification import verify_plan
from homepilot import __main__ as server
from test_visual import nodes

class LayoutV07(unittest.TestCase):
    def test_theme_pages_preserve_108_occurrences(self):
        cats=[cat for _,cats in THEMES for cat in cats]
        apps=[icon("App "+str(i),"com.example.app"+str(i)) for i in range(108)]
        raw=[[]]+[apps[i:i+18] for i in range(0,len(apps),18)]
        layout=parse_layout(raw)
        assignments={a["ref"]:cats[i%len(cats)] for i,a in enumerate(layout["apps"])}
        plan=build_plan(layout,[],assignments,strategy="thematic",favorites=["1.0"])
        self.assertEqual(Counter(n["ref"] for n in nodes(plan["visual"]) if n["kind"]=="app"),
                         Counter(a["ref"] for a in layout["apps"]))
        titles=plan["visual"]["page_titles"]
        self.assertTrue(titles[0].startswith("Quotidiano"))
        self.assertEqual(plan["visual"]["pages"][0][0]["ref"],"1.0")
        for title,page in zip(titles,plan["visual"]["pages"]):
            self.assertLessEqual(sum(n is not None for n in page),16)
            cats_for_theme=next(c for t,c in THEMES if title.startswith(t))
            for node in filter(None,page):
                if node["ref"]=="1.0":continue
                if node["kind"]=="folder":
                    self.assertLessEqual(sum(len(x) for x in node["pages"]),12)
                    self.assertTrue(all(assignments[a["ref"]] in cats_for_theme for p in node["pages"] for a in p))
                else:self.assertIn(assignments[node["ref"]],cats_for_theme)
    def test_recognized_widget_page_preserved(self):
        raw=[[],[icon("Amazon","demo.amazon"),{"elementType":"widget","widgetIdentifier":"example.weather","gridSize":"medium","displayName":"Meteo"}],
             [icon("Instagram","demo.instagram"),icon("Steam","demo.steam")]]
        layout=parse_layout(raw)
        widget=layout["visual"]["pages"][0][1]
        self.assertEqual(widget["widget"],{"size":"medium","columns":4,"rows":2})
        plan=build_plan(layout,[],strategy="thematic")
        self.assertEqual(plan["visual"]["widget_pages"],[0])
        self.assertEqual(plan["visual"]["pages"][0][:2],layout["visual"]["pages"][0])
        self.assertTrue(any(a["id"]=="demo.amazon" for a in plan["retained"]))
        with self.assertRaises(ValueError): move_preview(plan,0,0,2)

    def test_external_prompt_omits_bundle_and_validates_revision(self):
        layout=parse_layout([[],[icon("Mystery","private.bundle"),icon("Gemini","private.gemini")]])
        prompt=external_prompt(layout,[],{},"session","ordina per funzione")
        self.assertNotIn("private.bundle",prompt)
        rows={"capture":"session","assignments":{"1.0":"Lavoro","1.1":"Giochi"},"favorites":["1.0"]}
        result,favs=validate_external(layout,[],{},"session",rows)
        self.assertEqual(result,{"1.0":"Lavoro","1.1":"AI"})
        self.assertEqual(favs,["1.0"])
        for bad in [{**rows,"capture":"other"},{**rows,"assignments":{"1.0":"Media"}},{**rows,"favorites":["9.9"]}]:
            with self.assertRaises(ValueError): validate_external(layout,[],{},"session",bad)
    def test_optional_model_only_local_allowlist(self):
        with patch("homepilot.planner._request",side_effect=[{"models":[{"name":"qwen3:8b","size":5000000000}]},{"models":[]}]):
            self.assertTrue(ai_status("qwen3:8b")["installed"])
        with self.assertRaises(ValueError): ollama_assign(parse_layout(DEMO),[],model="cloud")
    def test_verification_matches_logical_placement_not_order(self):
        layout=parse_layout([[],[icon("A","demo.a"),icon("B","demo.b"),icon("A","demo.a")]])
        plan=build_plan(layout,[],strategy="balanced")
        self.assertTrue(verify_plan(plan,layout)["match"])
        changed=parse_layout([[],[icon("A","demo.a")],[icon("B","demo.b"),icon("A","demo.a")]])
        result=verify_plan(plan,changed)
        self.assertFalse(result["match"]);self.assertEqual(result["matched"],1)

class MirrorApiTest(unittest.TestCase):
    def setUp(self):
        self.requests=[];self.fail_input=False
        owner=self
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args):pass
            def handle_request(self):
                length=int(self.headers.get("Content-Length",0))
                body=json.loads(self.rfile.read(length)) if length else None
                owner.requests.append((self.path,body,self.headers.get("X-API-Key"),self.headers.get("X-Control-Session")))
                if self.headers.get("X-API-Key")!="local-key":self.send_error(401);return
                status=200;data={};png=False
                if self.path.endswith("/devices"):data={"devices":[{"id":"usb:1","name":"Test phone","connection":"usb"}]}
                elif self.path.endswith("/screenshot"):
                    data=b"\x89PNG\r\n\x1a\n"+struct.pack(">I",13)+b"IHDR"+struct.pack(">II",100,200);png=True
                elif self.path.endswith("/status"):data={"geometry":{"version":9,"width":100,"height":200}}
                elif self.path.endswith("/acquire"):data={"sessionToken":"lease"}
                elif "/input/" in self.path:status=409 if owner.fail_input else 202
                elif self.path.endswith("/release"):status=204
                else:status=404
                content=data if png else json.dumps(data).encode()
                self.send_response(status)
                self.send_header("Content-Type","image/png" if png else "application/json")
                if png:self.send_header("X-Screenshot-Geometry-Version","9")
                self.send_header("Content-Length",str(len(content)));self.end_headers()
                if status!=204:self.wfile.write(content)
            do_GET=handle_request
            do_POST=handle_request
        self.http=ThreadingHTTPServer(("127.0.0.1",0),Handler)
        self.t=threading.Thread(target=self.http.serve_forever,daemon=True);self.t.start()
        self.mirror=MirrorSession()
    def tearDown(self):
        self.http.shutdown();self.http.server_close();self.t.join()
    def connect(self):
        data=self.mirror.connect(self.http.server_port,"local-key")
        self.assertNotIn("local-key",json.dumps(data))
        self.mirror.select("usb:1")
        return self.mirror.frame()
    def test_frame_and_confirmed_drag_releases_lease(self):
        frame=self.connect()
        self.assertEqual((frame["width"],frame["height"]),(100,200))
        data={"frame":frame["token"],"kind":"drag","x":10,"y":20,"x2":80,"y2":180,"confirm":True}
        self.assertTrue(self.mirror.gesture(data)["dispatched"])
        tap=next(r for r in self.requests if "/input/" in r[0])
        self.assertTrue(tap[0].endswith("/touch-path"))
        self.assertEqual(tap[1]["geometryVersion"],9)
        self.assertEqual(tap[3],"lease")
        self.assertTrue(self.requests[-1][0].endswith("/release"))
        with self.assertRaises(ValueError):self.mirror.gesture(data)
        self.assertEqual(sum("/input/" in r[0] for r in self.requests),1)
    def test_unconfirmed_and_out_of_bounds_never_dispatch(self):
        frame=self.connect()
        body={"frame":frame["token"],"kind":"tap","x":100,"y":20,"confirm":True}
        with self.assertRaises(ValueError):self.mirror.gesture(body)
        with self.assertRaises(ValueError):self.mirror.gesture({**body,"x":10,"confirm":False})
        self.assertFalse(any("/input/" in r[0] for r in self.requests))
    def test_failed_dispatch_releases_and_is_not_retried(self):
        frame=self.connect();self.fail_input=True
        body={"frame":frame["token"],"kind":"tap","x":10,"y":20,"confirm":True}
        with self.assertRaises(RuntimeError):self.mirror.gesture(body)
        self.assertTrue(self.requests[-1][0].endswith("/release"))
        with self.assertRaises(ValueError):self.mirror.gesture(body)
        self.assertEqual(sum("/input/" in r[0] for r in self.requests),1)

class IntegrationV07(unittest.TestCase):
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
    def test_external_import_end_to_end_and_stale_capture(self):
        capture=self.request("demo")
        key={"fingerprint":capture["fingerprint"],"capture_id":capture["capture_id"]}
        prompt=self.request("external-prompt",key)
        self.assertIn(capture["capture_id"],prompt["prompt"])
        payload={"capture":capture["capture_id"],"assignments":{a["ref"]:"Altro" for a in capture["apps"] if not a["dock"]},"favorites":[]}
        plan=self.request("plan",{**key,"mode":"external","strategy":"thematic","external":payload})
        self.assertEqual(plan["mode"],"external")
        self.assertEqual(plan["app_count"],len(capture["apps"]))
        new=self.request("demo")
        with self.assertRaises(urllib.error.HTTPError):
            self.request("plan",{"fingerprint":new["fingerprint"],"capture_id":new["capture_id"],"mode":"external","external":payload})
    def test_verify_uses_original_serial_and_keeps_plan(self):
        raw=[[],[icon("App A","demo.a"),icon("App B","demo.b")]]
        with patch("homepilot.__main__.read_usb",new_callable=AsyncMock,return_value=(raw,"private-id")):
            capture=self.request("usb")
        key={"fingerprint":capture["fingerprint"],"capture_id":capture["capture_id"]}
        with patch("homepilot.__main__.memory_for",return_value=({"categories":{},"favorites":[]},None)):
            plan=self.request("plan",{**key,"mode":"offline","strategy":"balanced"})
        with patch("homepilot.__main__.read_usb",new_callable=AsyncMock,return_value=raw) as read:
            result=self.request("verify",{**key,"revision":plan["revision"]})
            read.assert_awaited_once_with(serial="private-id")
        self.assertTrue(result["match"])
        self.assertEqual(self.request("session")["plan"],plan)
