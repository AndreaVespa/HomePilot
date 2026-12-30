import copy
import unittest
from collections import Counter
from unittest.mock import patch
from homepilot.layout import parse_layout
from homepilot.planner import build_plan, ai_status, test_local_ai
from homepilot.sample import DEMO, icon

def nodes(visual):
    def walk(node):
        if not node:return
        yield node
        if node["kind"]=="folder":
            for page in node["pages"]:
                for item in page:yield from walk(item)
    for node in visual["dock"]:
        yield from walk(node)
    for page in visual["pages"]:
        for node in page:
            yield from walk(node)

class VisualTest(unittest.TestCase):
    def test_original_tree_all_occurrences(self):
        layout=parse_layout(DEMO)
        visual=layout["visual"]
        self.assertEqual(len(visual["pages"]),2)
        self.assertEqual(visual["dock"][0]["name"],"Telefono")
        refs=Counter(n["ref"] for n in nodes(visual) if n["kind"]=="app")
        self.assertEqual(refs,Counter(a["ref"] for a in layout["apps"]))
        self.assertTrue(any(n["kind"]=="folder" and n["name"]=="Varie" for n in nodes(visual)))
    def test_proposal_preserves_dock_and_defers_widget(self):
        layout=parse_layout(DEMO);plan=build_plan(layout,[]);v=plan["visual"]
        self.assertEqual(v["dock"],layout["visual"]["dock"])
        self.assertIn(layout["visual"]["pages"][0][6],v["deferred"])
        self.assertEqual(Counter(n["ref"] for n in nodes(v) if n["kind"]=="app"),Counter(a["ref"] for a in layout["apps"]))
    def test_anchor_nested_pinned(self):
        layout=parse_layout(DEMO); pinned=next(a["ref"] for a in layout["apps"] if a["name"]=="Spotify")
        plan=build_plan(layout,[pinned])
        self.assertEqual(plan["visual"]["pages"][0][7],layout["visual"]["pages"][0][7])
        self.assertEqual(sum(n["kind"]=="app" for n in nodes(plan["visual"])),len(layout["apps"]))
    def test_anchor_protected_inside_folder(self):
        raw=copy.deepcopy(DEMO);raw[1][7]["iconLists"][0].append({"listType":"widget","displayName":"Speciale"})
        layout=parse_layout(raw);plan=build_plan(layout,[])
        self.assertEqual(plan["visual"]["pages"][0][7],layout["visual"]["pages"][0][7])
        self.assertEqual(sum(n["kind"]=="app" for n in nodes(plan["visual"])),len(layout["apps"]))
    def test_large_proposal(self):
        raw=[[],[icon("Instagram","demo.instagram."+str(i)) for i in range(100)]]
        plan=build_plan(parse_layout(raw),[])
        self.assertEqual(sum(n["kind"]=="app" for n in nodes(plan["visual"])),100)
    def test_ai_status_distinguishes_loaded(self):
        with patch("homepilot.planner._request",side_effect=[{"models":[{"name":"qwen3:4b","size":2500000000}]},{"models":[]}]):
            info=ai_status();self.assertTrue(info["online"]);self.assertTrue(info["installed"]);self.assertFalse(info["loaded"])
        with patch("homepilot.planner._request",side_effect=RuntimeError("offline")):
            self.assertFalse(ai_status()["online"])
    def test_ai_inference_test(self):
        with patch("homepilot.planner._request",side_effect=[{"models":[{"name":"qwen3:4b","size":2500000000}]},{"models":[]},{"message":{"content":"OK"}}]):
            self.assertTrue(test_local_ai()["ok"])

class AssetsTest(unittest.IsolatedAsyncioTestCase):
    async def test_fetch_only_assets_for_verified_layout(self):
        import sys,types,base64
        from unittest.mock import AsyncMock,MagicMock
        from homepilot.device import read_visual_assets
        client=MagicMock()
        client.__aenter__=AsyncMock(return_value=client)
        client.__aexit__=AsyncMock(return_value=False)
        service=MagicMock()
        service.__aenter__=AsyncMock(return_value=service)
        service.__aexit__=AsyncMock(return_value=False)
        service.get_icon_state=AsyncMock(return_value=DEMO)
        png=b"\x89PNG\r\n\x1a\n"+b"test"
        service.get_icon_pngdata=AsyncMock(return_value=png)
        service.get_wallpaper_preview_image=AsyncMock(return_value=png)
        provider=types.SimpleNamespace(create_using_usbmux=AsyncMock(return_value=client))
        services=types.SimpleNamespace(SpringBoardServicesService=MagicMock(return_value=service))
        usb=types.SimpleNamespace(list_devices=AsyncMock(return_value=[types.SimpleNamespace(serial="fake",connection_type="USB")]))
        layout=parse_layout(DEMO)
        with patch.dict(sys.modules,{"pymobiledevice3.lockdown":provider,"pymobiledevice3.services.springboard":services,"pymobiledevice3.usbmux":usb}):
            result=await read_visual_assets(layout["fingerprint"],[layout["apps"][0]["id"]],True)
            self.assertEqual(base64.b64decode(result["icons"][layout["apps"][0]["id"]]),png)
            self.assertEqual(base64.b64decode(result["reference"]),png)
            with self.assertRaises(ValueError):
                await read_visual_assets("stale",[layout["apps"][0]["id"]])
        service.get_icon_pngdata.assert_awaited_once()
