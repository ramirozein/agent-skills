"""Cloud nesting, provider boundaries and hybrid links in architecture diagrams."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET

SKILL = Path(__file__).resolve().parents[1] / "skills/software-engineering"
sys.path.append(str(SKILL / "scripts"))
try:
    from diagrams import cloud
    from diagrams.canvas import Canvas
finally:
    sys.path.pop()

NS = "{http://www.w3.org/2000/svg}"


def group(key, kind, *children, **properties):
    return {"id": key, "label": key.replace("-", " ").title(), "kind": kind,
            "children": list(children), **properties}


def resource(key, kind, **properties):
    return {"id": key, "label": key.replace("-", " ").title(), "kind": kind, **properties}


def render(nodes, edges, title="Cloud view"):
    doc = {"type": "cloud", "title": title, "nodes": nodes, "edges": edges}
    canvas = Canvas()
    size = cloud.draw(doc, canvas)
    ET.fromstring(canvas.svg(doc, *size))
    return canvas.body, doc


def texts(body):
    return [element.text for element in body.findall("text")]


AWS = [
    group("users", "external", resource("browser", "client")),
    group("aws", "provider",
          group("use1", "region",
                group("vpc", "network",
                      resource("alb", "gateway", service="Elastic Load Balancing"),
                      group("private", "subnet",
                            resource("api", "service", service="Amazon ECS"),
                            resource("db", "store", service="Amazon RDS")))),
          provider="aws"),
]
AWS_EDGES = [
    {"from": "browser", "to": "alb", "kind": "public", "label": "HTTPS"},
    {"from": "alb", "to": "api", "label": "HTTP"},
    {"from": "api", "to": "db", "label": "SQL"},
]


class CloudDiagramTests(unittest.TestCase):
    def test_aws_nests_region_network_and_subnet_resources(self):
        body, _ = render(AWS, AWS_EDGES, "Checkout on AWS")
        names = texts(body)
        self.assertTrue({"AWS · Aws", "Region · Use1", "Network · Vpc",
                         "Subnet · Private", "Amazon ECS", "Amazon RDS", "HTTPS"} <= set(names))
        dashed = [rect.get("stroke-dasharray") for rect in body.findall("rect")]
        self.assertGreaterEqual(dashed.count("7 5"), 2)
        self.assertEqual(len(body.findall("polyline")), 6)

    def test_azure_and_google_cloud_use_their_own_boundaries(self):
        azure, _ = render([
            group("az", "provider",
                  group("sub", "subscription",
                        group("web", "resource-group",
                              resource("portal", "service", service="App Service", row=0, col=0),
                              resource("data", "store", service="Azure SQL", row=0, col=1))),
                  provider="azure")
        ], [{"from": "portal", "to": "data", "label": "SQL"}])
        self.assertTrue({"Azure · Az", "Subscription · Sub", "Resource group · Web",
                         "App Service", "Azure SQL"} <= set(texts(azure)))

        gcp, _ = render([
            group("gcp", "provider",
                  group("insights", "project",
                        resource("warehouse", "store", service="BigQuery")),
                  provider="gcp")
        ], [])
        self.assertTrue({"Google Cloud · Gcp", "Project · Insights", "BigQuery"} <= set(texts(gcp)))

    def test_hybrid_and_multicloud_keep_private_links_distinct(self):
        body, _ = render([
            group("dc", "onprem", resource("erp", "service")),
            group("az", "provider",
                  group("sub", "subscription",
                        group("inventory", "resource-group",
                              resource("app", "service", service="App Service"))),
                  provider="azure"),
            group("gcp", "provider",
                  group("insights", "project", resource("warehouse", "store", service="BigQuery")),
                  provider="gcp"),
        ], [
            {"from": "erp", "to": "app", "kind": "private", "label": "ExpressRoute"},
            {"from": "app", "to": "warehouse", "label": "Events"},
        ], "Hybrid inventory")
        names = texts(body)
        self.assertTrue({"On-premises · Dc", "Azure · Az", "Google Cloud · Gcp",
                         "ExpressRoute", "Events"} <= set(names))
        dashes = [line.get("stroke-dasharray") for line in body.findall("polyline")]
        self.assertIn("6 5", dashes)
        self.assertIn(None, dashes)
        frames = {element.text: element for element in body.findall("text") if " · " in (element.text or "")}
        self.assertLess(float(frames["On-premises · Dc"].get("x")),
                        float(frames["Azure · Az"].get("x")))
        self.assertLess(float(frames["Azure · Az"].get("x")),
                        float(frames["Google Cloud · Gcp"].get("x")))

    def test_invalid_provider_nesting_and_links_are_rejected(self):
        aws = [group("aws", "provider", resource("api", "service"), provider="aws")]
        invalid = [
            ([group("aws", "provider", group("web", "resource-group", resource("api", "service")),
                    provider="aws")], []),
            ([group("aws", "provider", group("private", "subnet", resource("api", "service")),
                    provider="aws")], []),
            ([group("az", "provider",
                    group("gcp", "provider", resource("db", "store"), provider="gcp"),
                    provider="azure")], []),
            (aws, [{"from": "api", "to": "aws"}]),
            (aws, [{"from": "api", "to": "missing"}]),
            ([group("aws", "provider", resource("api", "service", provider="gcp"), provider="aws")], []),
            ([resource("api", "service")], []),
            ([group("dc", "onprem", resource("erp", "service"))], []),
        ]
        for nodes, edges in invalid:
            with self.subTest(nodes=nodes, edges=edges), self.assertRaises(ValueError):
                render(nodes, edges)

        mixed = [group("aws", "provider",
                       resource("api", "service", row=0, col=0),
                       resource("db", "store"),
                       provider="aws")]
        with self.assertRaises(ValueError):
            render(mixed, [])

    def test_command_writes_passive_svg_beside_the_source(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        skill = base / "skill"
        shutil.copytree(SKILL, skill, ignore=shutil.ignore_patterns("__pycache__"))
        source = base / "hybrid.json"
        payload = '<script>alert("cloud")</script>'
        source.write_text(json.dumps({
            "type": "cloud", "title": payload, "nodes": AWS, "edges": AWS_EDGES,
        }), encoding="utf-8")
        result = subprocess.run(
            [sys.executable, "-I", "-S", skill / "scripts/draw.py", source],
            cwd=base, timeout=10, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        svg = source.with_suffix(".svg").read_bytes()
        self.assertNotIn(b"<script>", svg)
        self.assertIn(b"CLOUD ARCHITECTURE", svg)
        self.assertIn("Amazon ECS".encode(), svg)
