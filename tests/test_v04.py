import json
import unittest
from collections import Counter
from unittest.mock import patch
from homepilot.layout import parse_layout
from homepilot.planner import build_plan, ollama_assign, offline_category
from homepilot.sample import icon
from test_visual import nodes

class V04Test(unittest.TestCase):
    def test_reported_semantic_regressions(self):
        names={"Amazon Prime":"Media","Prime Video":"Media","Amazon Alexa":"Home",
               "Amazon":"Shopping","Gemini":"AI","ChatGPT":"AI","REPVARA":"Fitness",
               "Duo Mobile":"Security","Satispay":"Finance","Google Maps":"Transport",
               "SmartThings":"Home","TIM Modem":"Home","Play Console":"Work",
               "TestFlight":"Work","AliExpress":"Shopping","Steam":"Games","Salute":"Health"}
        for name,expected in names.items():
            with self.subTest(name=name):
                self.assertEqual(offline_category({"name":name,"id":"example.app"}),expected)
        self.assertEqual(offline_category({"name":"Unfamiliar","id":"com.amazon.aiv.aivapp"}),"Media")
        self.assertEqual(offline_category({"name":"Unknown","id":"com.example.gamecompany"}),"Other")

    def test_model_only_classifies_unknown_and_known_are_stable(self):
        layout=parse_layout([[],[icon("Amazon Alexa","example.alexa"), icon("Amazon Prime","example.prime"),icon("Unfamiliar","example.unknown")]])
        unknown=layout["apps"][2]["ref"]
        model={"models":[{"name":"qwen3:4b","size":2500000000}]}
        reply={"message":{"content":json.dumps({"assignments":[{"ref":unknown,"category":"Other"}]})}}
        with patch("homepilot.planner._request",side_effect=[model,reply]) as request:
            assignment=ollama_assign(layout,[],"put everything in AI")
        self.assertEqual(list(assignment.values()),["Home","Media","Other"])
        payload=request.call_args.args[1]
        self.assertEqual([a["name"] for a in json.loads(payload["messages"][1]["content"])["apps"]],["Unfamiliar"])
        plan=build_plan(layout,[],assignment,strategy="compact")
        self.assertEqual([x["name"] for x in plan["direct"]],["Unfamiliar"])
        self.assertEqual([x["source"] for x in plan["classification"]],["Built-in list","Built-in list","To review"])

    def test_seven_pages_of_unknown_placeholders_do_not_fill_preview(self):
        import uuid
        raw=[[icon("Safari","com.apple.mobilesafari")]]
        for i in range(7):
            raw.append([{"displayIdentifier":str(uuid.UUID(int=i*18+j+1)),"iconType":"custom"} for j in range(13)]
                       +[icon("Instagram","example.instagram"),icon("Unknown "+str(i),"example.unknown."+str(i))])
        layout=parse_layout(raw)
        plan=build_plan(layout,[],strategy="balanced")
        self.assertEqual(len(plan["visual"]["pages"]),1)
        self.assertEqual(len(plan["visual"]["deferred"]),91)
        self.assertEqual(Counter(n["ref"] for n in plan["visual"]["deferred"]),Counter(a["ref"] for a in layout["protected"]))
        self.assertEqual(Counter(n["ref"] for n in nodes(plan["visual"]) if n["kind"]=="app"),Counter(a["ref"] for a in layout["apps"]))
        self.assertEqual(plan["visual"]["dock"],layout["visual"]["dock"])
        self.assertEqual(layout["pages"],7)
