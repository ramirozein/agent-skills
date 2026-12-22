"""Exercise UML and Crow's Foot semantics through the generated SVG geometry."""

from pathlib import Path
import sys
import unittest
from xml.etree import ElementTree as ET

sys.path.append(str(Path(__file__).resolve().parents[1] / "skills/software-engineering/scripts"))
try:
    from diagrams import relations
    from diagrams.canvas import Canvas, WHITE
finally:
    sys.path.pop()


def node(key, row=0, col=0):
    return {"id": key, "label": key.title(), "row": row, "col": col}


FIELDS = [{"name": "id", "type": "Integer", "key": "PK"}]
CLASSES = [node("account"), node("payment", col=1)]
TABLES = [dict(CLASSES[0], fields=FIELDS), dict(CLASSES[1], fields=[
    *FIELDS, {"name": "account_id", "type": "Integer", "key": "FK"}])]
EDGE = {"from": "account", "to": "payment"}


def points(shape):
    return [tuple(map(float, pair.split(","))) for pair in shape.get("points").split()]


def render(nodes, edges, view="class"):
    doc = {"type": view, "title": "Payments", "nodes": nodes, "edges": edges}
    output = Canvas()
    size = relations.draw(doc, output)
    ET.fromstring(output.svg(doc, *size))
    return output.body


class RelationshipTests(unittest.TestCase):
    def test_compartments_and_explicit_relationship_text(self):
        details = dict(CLASSES[0], stereotype="interface", attributes=["- id: Integer"],
                       methods=["+ payments(): Set<Payment>"])
        edge = dict(EDGE, fromMultiplicity="1", toMultiplicity="0..*", label="receives")
        body = render([details, CLASSES[1]], [edge])
        text = [element.text for element in body.findall("text")]
        self.assertEqual(text[:4], ["«interface»", "Account", "- id: Integer", "+ payments(): Set<Payment>"])
        self.assertCountEqual(text[4:], ["Payment", "1", "0..*", "receives"])
        self.assertEqual(len(body.findall("polyline")), 1)
        self.assertEqual(len(body.findall("polygon")), 0)

    def test_uml_arrows_and_diamonds_at_the_right_end(self):
        for kind in ("aggregation", "composition", "generalization", "realization", "directed", "dependency"):
            with self.subTest(kind=kind):
                body = render(CLASSES, [dict(EDGE, kind=kind)])
                line = body.find("polyline")
                start, end = points(line)
                self.assertLess(start[0], end[0])
                self.assertEqual(bool(line.get("stroke-dasharray")), kind in ("realization", "dependency"))
                if kind in ("aggregation", "composition"):
                    diamond, = body.findall("polygon")
                    self.assertEqual(len(points(diamond)), 4)
                    self.assertIn(start, points(diamond))
                    self.assertEqual(diamond.get("fill") == WHITE, kind == "aggregation")
                elif kind in ("generalization", "realization"):
                    tip, = body.findall("polygon")
                    self.assertEqual(len(points(tip)), 3)
                    self.assertEqual(tip.get("fill"), WHITE)
                    self.assertIn(end, points(tip))
                else:
                    self.assertEqual(points(body.findall("polyline")[1])[1], end)

    def test_crow_foot_markers_are_at_the_declared_endpoint(self):
        for right in ("1", "0..1", "1..*", "0..*"):
            with self.subTest(right=right):
                edge = dict(EDGE, fromMultiplicity="1", toMultiplicity=right)
                body = render(TABLES, [edge], "erd")
                text = [x.text for x in body.findall("text")]
                self.assertEqual(text.count("PK"), 2)
                self.assertEqual(text.count("FK"), 1)
                self.assertNotIn(right, text)
                start, end = points(body.find("polyline"))
                optional, many = right.startswith("0"), right.endswith("*")
                self.assertEqual(len(body.findall("circle")), int(optional))
                self.assertEqual(len(body.findall("polyline")), 1 + int(many))
                if optional:
                    self.assertGreater(float(body.find("circle").get("cx")), (start[0] + end[0]) / 2)
                if many:
                    left, center, right_tip = points(body.findall("polyline")[1])
                    self.assertEqual(left[0], end[0])
                    self.assertEqual(right_tip[0], end[0])
                    self.assertLess(center[0], end[0])
                bars = [bar for bar in body.findall("line") if bar.get("x1") == bar.get("x2")]
                self.assertEqual(len(bars), 4 - optional - many)

    def test_parallel_roles_self_links_and_empty_views(self):
        self.assertEqual(len(render(CLASSES, []).findall("polyline")), 0)
        edges = [dict(EDGE, label="author"), dict(EDGE, label="reviewer"), dict(EDGE, to="account", label="parent")]
        body = render(CLASSES, edges)
        endpoints = []
        for line in body.findall("polyline"):
            route = points(line)
            endpoints.extend((route[0], route[-1]))
        self.assertEqual(len(set(endpoints)), 6)
        self.assertTrue({"author", "reviewer", "parent"} <= {x.text for x in body.findall("text")})

    def test_long_route_clears_intermediate_nodes_and_reserves_label_space(self):
        nodes = [node(key, row=i) for i, key in enumerate(("account", "details", "payment"))]
        edge = dict(EDGE, label="uses payment method")
        boxes, routes, _, _ = relations.layout(nodes, [edge], {n["id"]: (208, 112) for n in nodes})
        x, y, w, h = boxes["details"]
        self.assertTrue(any(u < x or u > x + w for u, _ in routes[0]))
        for (ax, ay), (bx, by) in zip(routes[0], routes[0][1:]):
            self.assertTrue(ax == bx or ay == by)
            self.assertTrue(max(ax, bx) <= x or min(ax, bx) >= x + w
                            or max(ay, by) <= y or min(ay, by) >= y + h)
        body = render(nodes, [edge])
        self.assertEqual(sum(item.text == edge["label"] for item in body.findall("text")), 1)

    def test_inheritance_is_acyclic_and_multiple_inheritance_is_supported(self):
        nodes = CLASSES + [node("other", row=1)]
        first = dict(EDGE, kind="generalization")
        render(nodes, [first, dict(first, to="other")])
        cycle = [first, {"from": "payment", "to": "other", "kind": "generalization"},
                 {"from": "other", "to": "account", "kind": "generalization"}]
        with self.assertRaisesRegex(ValueError, "cycle"):
            render(nodes, cycle)

    def test_incomplete_ambiguous_and_mistyped_relationships_are_rejected(self):
        invalid_edges = [
            [EDGE, EDGE], [EDGE, {"from": "payment", "to": "account"}], [dict(EDGE, label="")],
            [dict(EDGE, to="missing")], [dict(EDGE, kind="unknown")], [dict(EDGE, to=["payment"])],
            [dict(EDGE, kind="generalization", to="account")], [dict(EDGE, kind="dependency", toMultiplicity="1")],
            [dict(EDGE, fromMultiplicity="1..0")], [dict(EDGE, toMultiplicity=1)],
            [dict(EDGE, kind="composition", fromMultiplicity="*")], [dict(EDGE, fromMultiplicity="N")],
        ]
        for edges in invalid_edges:
            with self.subTest(edges=edges), self.assertRaises(ValueError):
                render(CLASSES, edges)
        for edge in [EDGE, dict(EDGE, fromMultiplicity="1"), dict(EDGE, fromMultiplicity="*", toMultiplicity="1")]:
            with self.subTest(edge=edge), self.assertRaises(ValueError):
                render(TABLES, [edge], "erd")

    def test_incomplete_ambiguous_and_mistyped_nodes_are_rejected(self):
        for nodes in ([], [node("a"), node("b")], [node("a"), node("a", col=1)],
                      [node("a", row=True)], [node("a", col=32)], [dict(node("a"), attributes="name")],
                      [dict(node("a"), methods=[None])], [dict(node("a"), fields=FIELDS)]):
            with self.subTest(nodes=nodes), self.assertRaises(ValueError):
                render(nodes, [])
        for columns in ([], FIELDS * 2, [{"name": "id"}], [{"name": "id", "type": "Int", "key": "invalid"}]):
            with self.subTest(columns=columns), self.assertRaises(ValueError):
                render([dict(node("a"), fields=columns)], [], "erd")
