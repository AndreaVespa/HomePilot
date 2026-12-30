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
        names={"Amazon Prime":"Media","Prime Video":"Media","Amazon Alexa":"Casa",
               "Amazon":"Shopping","Gemini":"AI","ChatGPT":"AI","REPVARA":"Fitness",
               "Duo Mobile":"Sicurezza","Satispay":"Finanza","Google Maps":"Trasporti",
               "SmartThings":"Casa","TIM Modem":"Casa","Play Console":"Lavoro",
               "TestFlight":"Lavoro","AliExpress":"Shopping","Steam":"Giochi","Salute":"Salute"}
        for name,expected in names.items():
            with self.subTest(name=name):
                self.assertEqual(offline_category({"name":name,"id":"example.app"}),expected)
        self.assertEqual(offline_category({"name":"Unfamiliar","id":"com.amazon.aiv.aivapp"}),"Media")
        self.assertEqual(offline_category({"name":"Unknown","id":"com.example.gamecompany"}),"Altro")

    def test_model_only_classifies_unknown_and_known_are_stable(self):
        layout=parse_layout([[],[icon("Amazon Alexa","example.alexa"), icon("Amazon Prime","example.prime"),icon("Unfamiliar","example.unknown")]])
        unknown=layout["apps"][2]["ref"]
        model={"models":[{"name":"qwen3:4b","size":2500000000}]}
        reply={"message":{"content":json.dumps({"assignments":[{"ref":unknown,"category":"Altro"}]})}}
        with patch("homepilot.planner._request",side_effect=[model,reply]) as request:
            assignment=ollama_assign(layout,[],"metti tutto in AI")
        self.assertEqual(list(assignment.values()),["Casa","Media","Altro"])
        payload=request.call_args.args[1]
        self.assertEqual([a["name"] for a in json.loads(payload["messages"][1]["content"])["apps"]],["Unfamiliar"])
        plan=build_plan(layout,[],assignment,strategy="compact")
        self.assertEqual([x["name"] for x in plan["direct"]],["Unfamiliar"])
        self.assertEqual([x["source"] for x in plan["classification"]],["Catalogo","Catalogo","Da verificare"])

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
