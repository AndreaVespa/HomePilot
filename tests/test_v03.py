import copy
import unittest
from collections import Counter
from homepilot.layout import parse_layout
from homepilot.planner import build_plan
from homepilot.sample import DEMO,icon
from test_visual import nodes
from pathlib import Path

class V03Test(unittest.TestCase):
    def test_uuid_only_never_treated_as_app_or_visible_identifier(self):
        raw=copy.deepcopy(DEMO)
        uuid="F686281D-6590-4D05-B622-7EFD9F6A87B1"
        raw[1].append({"displayIdentifier":uuid,"iconType":"custom"})
        layout=parse_layout(raw)
        self.assertNotIn(uuid,[a["id"] for a in layout["apps"]])
        self.assertEqual(layout["protected"][-1]["name"],"Elemento protetto")
    def test_uuid_with_real_bundle_and_name(self):
        raw=[[],[{"displayIdentifier":"F686281D-6590-4D05-B622-7EFD9F6A87B1","bundleIdentifier":"test.example","displayName":"Example"}]]
        layout=parse_layout(raw)
        self.assertEqual(layout["apps"][0]["id"],"test.example")
    def test_balanced_preserves_every_app_and_splits_large_folders(self):
        raw=[[],[icon("Instagram","demo.instagram."+str(i)) for i in range(41)]+[icon("Unknown","demo.unknown"),icon("Spotify","demo.spotify")]]
        layout=parse_layout(raw)
        result=build_plan(layout,[],strategy="balanced")
        self.assertEqual([len(x["apps"]) for x in result["folders"]],[18,18,5])
        self.assertEqual(len(result["direct"]),2)
        actual=Counter(n["ref"] for n in nodes(result["visual"]) if n["kind"]=="app")
        self.assertEqual(actual,Counter(a["ref"] for a in layout["apps"]))
    def test_visual_reference_never_used_as_background(self):
        script=(Path(__file__).parents[1]/"homepilot/web/app.js").read_text(encoding="utf-8")
        self.assertNotIn("phone-background",script)
        self.assertIn("result.reference",script)
        self.assertIn("reference-image",script)
    def test_update_environment_fixed(self):
        project=Path(__file__).parents[1]
        setup=(project/"Prepare-Environment.cmd").read_text(encoding="utf-8")
        self.assertIn("%LOCALAPPDATA%",setup)
        self.assertIn("version('pymobiledevice3')",setup)
        self.assertIn("Prepare-Environment.cmd",(project/"Start-HomePilot.cmd").read_text(encoding="utf-8"))
