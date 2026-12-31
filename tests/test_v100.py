"""Standalone app behaviour and data saved by earlier Italian versions."""
import json
from pathlib import Path
import re
import tempfile
import unittest
from homepilot import __version__
from homepilot.__main__ import should_quit
from homepilot.layout import parse_layout
from homepilot.planner import CATEGORIES, LEGACY_CATEGORIES, build_plan, exported_design
from homepilot.preferences import Preferences
from homepilot.sample import icon

ROOT=Path(__file__).resolve().parents[1]

class Standalone(unittest.TestCase):
    def test_quits_only_after_the_window_is_gone(self):
        self.assertFalse(should_quit(10,True,False))
        self.assertTrue(should_quit(91,True,False))
        self.assertFalse(should_quit(91,False,False))   # minimized window
        self.assertTrue(should_quit(601,False,False))
        self.assertFalse(should_quit(9999,True,True))   # never while writing to the iPhone
    def test_version_shown_matches_package(self):
        html=(ROOT/"homepilot/web/index.html").read_text(encoding="utf-8")
        self.assertIn(f"HomePilot <span>{__version__}</span>",html)
        self.assertTrue((ROOT/"homepilot/web/icon.png").is_file())

class Legacy(unittest.TestCase):
    def test_every_old_category_has_a_current_one(self):
        self.assertTrue(set(LEGACY_CATEGORIES.values())<=set(CATEGORIES))
    def test_italian_preferences_still_load(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"prefs.json"
            path.write_text(json.dumps({"version":1,"categories":{"demo.a":"Finanza","demo.b":"Media"},"favorites":["demo.a"]}),encoding="utf-8")
            data=Preferences(path).read()
            self.assertEqual(data["categories"],{"demo.a":"Finance","demo.b":"Media"})
            self.assertEqual(data["favorites"],["demo.a"])
    def test_italian_proposal_still_opens(self):
        layout=parse_layout([[],[icon("A","demo.a"),icon("B","demo.b")]])
        plan=build_plan(layout,[],{"1.0":"Work","1.1":"Work"},strategy="thematic",
                        designed_pages=[{"title":"One","items":["1.0","1.1"]}])
        for row in plan["classification"]: row["category"]="Lavoro"
        self.assertEqual(exported_design(layout,[],"new",plan)["assignments"],{"1.0":"Work","1.1":"Work"})
    def test_no_italian_left_in_the_interface(self):
        text="".join((ROOT/"homepilot/web"/f).read_text(encoding="utf-8") for f in ("index.html","app.js"))
        self.assertIsNone(re.search(r"\b(della|nella|proposta|cartella|pagine|collega|anteprima)\b",text,re.I))
