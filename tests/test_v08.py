import unittest
from collections import Counter
from homepilot.layout import parse_layout
from homepilot.sample import icon
from homepilot.planner import build_plan,external_prompt
from test_visual import nodes

class DesignedPages(unittest.TestCase):
    def setUp(self):
        self.layout=parse_layout([[],[icon("ChatGPT","demo.chat"),icon("Claude","demo.claude"),icon("Gemini","demo.gemini"),icon("Camera","demo.camera"),icon("Maps","demo.maps")]])
        self.assignments={"1.0":"AI","1.1":"AI","1.2":"AI","1.3":"Foto e video","1.4":"Trasporti"}
        self.pages=[{"title":"Ogni giorno","items":["1.4","1.3","1.0",{"folder":"Assistenti","apps":["1.2","1.1"]}]}]
    def plan(self,pages):
        return build_plan(self.layout,[],self.assignments,strategy="thematic",favorites=["1.0"],designed_pages=pages)
    def test_explicit_visual_order_and_inventory(self):
        b=self.plan(self.pages)
        self.assertTrue(b["designed"])
        self.assertEqual(b["visual"]["page_titles"],["Ogni giorno"])
        self.assertEqual([x["ref"] for x in b["visual"]["pages"][0][:4]],["1.4","1.3","1.0","suggested-0"])
        self.assertEqual([a["ref"] for a in b["folders"][0]["apps"]],["1.2","1.1"])
        self.assertEqual(Counter(x["ref"] for x in nodes(b["visual"]) if x["kind"]=="app"),Counter(a["ref"] for a in self.layout["apps"]))
    def test_missing_duplicate_mixed_favorite_unknown_rejected(self):
        for entries in [["1.0","1.1"],["1.0","1.0","1.2","1.3","1.4"],["1.0","1.2","1.4",{"folder":"Wrong","apps":["1.1","1.3"]}],["1.2","1.3","1.4",{"folder":"AI","apps":["1.0","1.1"]}],["1.0","1.1","1.2","1.3","9.9"]]:
            with self.subTest(entries=entries),self.assertRaises(ValueError):
                self.plan([{"title":"Pagina","items":entries}])
    def test_keeps_widget_page_and_places_designed_page_next(self):
        layout=parse_layout([[],[icon("Pinned","demo.fixed"),{"elementType":"widget","widgetIdentifier":"demo.w","gridSize":"small"}],[icon("Maps","demo.maps")]])
        p=build_plan(layout,[],{"2.0":"Trasporti"},strategy="thematic",designed_pages=[{"title":"Mobilità","items":["2.0"]}])
        self.assertEqual(p["visual"]["widget_pages"],[0])
        self.assertEqual(p["visual"]["pages"][0][:2],layout["visual"]["pages"][0])
        self.assertEqual(p["visual"]["pages"][1][0]["ref"],"2.0")
    def test_prompt_requests_pages_and_explicit_favorites(self):
        prompt=external_prompt(self.layout,[],{},"test",favorites=["1.0"])
        self.assertIn('"pages"',prompt)
        self.assertIn('"favorite_refs": ["1.0"]',prompt)
