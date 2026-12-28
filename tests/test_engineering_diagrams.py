"""End-to-end rendering, domain uncertainty and notation-specific boundaries."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET

SKILL = Path(__file__).resolve().parents[1] / "skills/software-engineering"
NS = "{http://www.w3.org/2000/svg}"


def node(key, col, **properties):
    return {"id": key, "label": key.title(), "row": 0, "col": col, **properties}


def view(kind, *nodes, **options):
    return {"type": kind, "title": "Project view", "nodes": list(nodes),
            "edges": [{"from": nodes[0]["id"], "to": nodes[1]["id"]}], **options}


class DiagramTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.skill = self.base / "standalone skill"
        shutil.copytree(SKILL, self.skill, ignore=shutil.ignore_patterns("__pycache__"))
        self.source = self.base / "diagram.json"
        self.output = self.source.with_suffix(".svg")

    def draw(self, data, status=0, replace=True):
        self.source.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
        args = [sys.executable, "-I", "-S", self.skill / "scripts/draw.py", self.source]
        if replace:
            args.append("--replace")
        result = subprocess.run(args, cwd=self.base, timeout=10, capture_output=True, text=True)
        self.assertEqual(result.returncode, status, result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        if status == 0:
            root = ET.parse(self.output).getroot()
            self.assertEqual(root.tag, NS + "svg")
            self.assertEqual(root.findtext(NS + "title"), data["title"])
            self.assertEqual(root.attrib["role"], "img")
            return root.find(NS + "g[last()]")

    def test_portable_deterministic_passive_svg(self):
        (self.base / "json.py").write_text("raise RuntimeError('untrusted import')")
        payload = '<script>alert("not executed")</script> & symbols'
        data = {"type": "sequence", "title": payload,
                "participants": [{"id": "app", "label": "App"}, {"id": "api", "label": "API"}],
                "events": [{"from": "app", "to": "api", "label": "Read <item>"}]}
        self.draw(data, replace=False)
        original = self.output.read_bytes()
        self.assertNotIn(b"<script>", original)
        self.assertIn(b"&lt;item&gt;", original)
        self.draw(data, 2, replace=False)
        self.draw(data)
        self.assertEqual(self.output.read_bytes(), original)
        self.assertFalse(list(self.base.rglob("*.pyc")))
        self.assertFalse((self.base / "business-logic").exists())

    def test_raci_preserves_unknown_versus_no_assignment(self):
        data = {"type": "raci", "title": "Payment responsibilities",
                "roles": [{"id": "cashier", "label": "Cashier"}, {"id": "lead", "label": "Payments lead"},
                          {"id": "supervisor", "label": "Sales supervisor"}],
                "activities": [{"label": "Monitor payments", "assignments": {"cashier": "-"}}]}
        texts = [e.text for e in self.draw(data).findall(NS + "text")]
        self.assertEqual(texts.count("?"), 2)
        self.assertEqual(texts.count("-"), 1)
        for assignments in [{"unknown": "R"}, {"lead": "A", "cashier": "AR"},
                            {"lead": "R", "cashier": "I", "supervisor": "C"}]:
            data["activities"][0]["assignments"] = assignments
            self.draw(data, 2)
        data["activities"][0]["assignments"] = {"cashier": "R", "lead": "A", "supervisor": "C"}
        self.assertFalse(any(t.text == "?" for t in self.draw(data).findall(NS + "text")))

    def test_custom_display_text_keeps_unknowns_and_does_not_change_the_notation(self):
        data = {"type": "raci", "title": "Monitor payments",
                "display": {"caption": "RESPONSIBILITIES", "activity": "Work", "legend": "? Pending"},
                "roles": [{"id": "payments", "label": "Payments lead"}, {"id": "cashier", "label": "Cashier"}],
                "activities": [{"label": "Monitor", "assignments": {}}]}
        body = self.draw(data)
        texts = [e.text for e in body.findall(NS + "text")]
        self.assertEqual(texts.count("?"), 2)
        self.assertIn("Work", texts)
        self.assertIn("? Pending", texts)
        self.assertIn("RESPONSIBILITIES", self.output.read_text())
        self.draw(dict(data, display={"script": "unexpected"}), 2)

    def test_value_chain_orders_stages_and_separates_support(self):
        data = {"type": "value-chain", "title": "Product delivery",
                "stages": [{"label": "Design", "output": "Specification"}, {"label": "Build"}],
                "support": ["Engineering tools"], "outcome": "Usable product"}
        result = self.draw(data)
        self.assertEqual(len(result.findall(NS + "polygon")), 2)
        names = [e.text for e in result.findall(NS + "text")]
        self.assertEqual(names, ["Engineering tools", "Design", "Specification", "Build", "Usable product"])
        self.draw(dict(data, stages=[]), 2)

    def test_comparison_needs_equal_criteria_and_explicit_axis(self):
        data = {"type": "comparison", "title": "Options", "criteria": ["Cost"],
                "items": [{"label": "A", "values": {"Cost": "Unknown"}},
                          {"label": "B", "values": {"Cost": "Unknown"}}]}
        self.assertFalse(self.draw(data).findall(NS + "polyline"))
        self.assertEqual(len(self.draw(dict(data, axis="Increasing cost")).findall(NS + "polyline")), 1)
        self.draw(dict(data, criteria=["Cost", "Availability"]), 2)

    def test_components_have_directed_dependencies_and_nodes_have_paths(self):
        component = view("component", node("api", 0), node("core", 1))
        dependency = self.draw(component)
        self.assertTrue(dependency.find(NS + "polyline").get("stroke-dasharray"))
        deployment = view("deployment", node("client", 0, kind="device"),
                          node("service", 1, kind="executionEnvironment", artifacts=["engine.jar"]))
        paths = self.draw(deployment)
        self.assertIsNone(paths.find(NS + "polyline").get("stroke-dasharray"))
        self.assertIn("engine.jar", {e.text for e in paths.findall(NS + "text")})
        self.draw(dict(deployment, type="component"), 2)

    def test_use_case_relationships_and_system_boundary(self):
        data = view("use-case", node("user", 0, kind="actor"), node("register", 1, kind="case"),
                    node("verify", 2, kind="case"), system="Account service")
        data["edges"].append({"from": "register", "to": "verify", "kind": "include"})
        result = self.draw(data)
        self.assertEqual(len(result.findall(NS + "ellipse")), 2)
        self.assertIn("«include»", {e.text for e in result.findall(NS + "text")})
        self.assertLess(float(result.find(NS + "circle").get("cx")), float(result.find(NS + "rect").get("x")))
        data["edges"][0]["kind"] = "extend"
        self.draw(data, 2)

    def test_invalid_source_does_not_replace_an_existing_view(self):
        self.output.write_text("preserve")
        for data in ['{"type":"unknown","type":"state"}', [], {"type": "unknown", "title": "Unknown"},
                     {"type": "class", "title": "Empty", "nodes": []},
                     {"type": "component", "title": "Invalid", "nodes": [{}], "edges": []},
                     {"type": "activity", "title": "Missing nodes"}]:
            with self.subTest(data=data):
                self.draw(data, 2)
                self.assertEqual(self.output.read_text(), "preserve")
