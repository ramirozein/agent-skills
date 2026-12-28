"""Notation, routing and invalid control flow in activity, state and flowchart views."""

from pathlib import Path
import sys
import unittest
from xml.etree import ElementTree as ET

sys.path.append(str(Path(__file__).resolve().parents[1] / "skills/software-engineering/scripts"))
try:
    from diagrams.canvas import Canvas
    from diagrams.flow import draw
finally:
    sys.path.pop()


def node(key, kind, row, col=0, text=None):
    data = {"id": key, "kind": kind, "row": row, "col": col}
    if text is not None:
        data["label"] = text
    return data


def edge(a, b, text=None):
    return {"from": a, "to": b, **({"label": text} if text is not None else {})}


def render(view, nodes, edges):
    doc = {"type": view, "title": "Payment processing", "nodes": nodes, "edges": edges}
    canvas = Canvas()
    size = draw(doc, canvas)
    ET.fromstring(canvas.svg(doc, *size))
    return canvas.body


def points(element):
    return [tuple(map(float, pair.split(","))) for pair in element.get("points").split()]


class FlowTests(unittest.TestCase):
    def test_parallel_activity_and_guarded_alternatives_use_distinct_notation(self):
        nodes = [
            node("s", "start", 0, 1), node("f", "fork", 1, 1),
            node("user", "action", 2, 0, "Check customer"), node("funds", "action", 2, 2, "Check balance"),
            node("j", "join", 3, 1), node("d", "decision", 4, 1),
            node("deny", "action", 5, 0, "Reject"), node("accept", "action", 5, 2, "Settle payment"),
            node("m", "merge", 6, 1), node("e", "end", 7, 1),
        ]
        edges = [
            edge("s", "f"), edge("f", "user"), edge("f", "funds"),
            edge("user", "j"), edge("funds", "j"), edge("j", "d"),
            edge("d", "deny", "Invalid"), edge("d", "accept", "[Valid]"),
            edge("deny", "m"), edge("accept", "m"), edge("m", "e"),
        ]
        body = render("activity", nodes, edges)
        bars = [rect for rect in body.findall("rect") if rect.get("stroke") == "none"]
        self.assertEqual(len(bars), 2)
        self.assertEqual(len(body.findall("circle")), 3)
        self.assertEqual(len(body.findall("polygon")), 2)
        paths = [points(p) for p in body.findall("polyline")[::2]]
        self.assertEqual(len(paths), len(edges))
        self.assertNotEqual(paths[1][0][0], paths[2][0][0])
        for out, back in ((paths[1], paths[3]), (paths[2], paths[4])):
            self.assertEqual(out[0][0], back[-1][0])
            self.assertEqual(out[0][1], float(bars[0].get("y")) + float(bars[0].get("height")))
            self.assertEqual(back[-1][1], float(bars[1].get("y")))
        captions = {e.text: float(e.get("x")) for e in body.findall("text")}
        self.assertLess(captions["[Invalid]"], captions["[Valid]"])

    def test_state_loop_returns_to_same_state_with_distinct_ports(self):
        nodes = [node("s", "start", 0), node("p", "state", 1, 0, "Pending"),
                 node("settled", "state", 2, 0, "Settled"), node("e", "end", 3)]
        edges = [edge("s", "p"), edge("p", "p", "Retry"), edge("p", "settled", "Settle"), edge("settled", "e")]
        body = render("state", nodes, edges)
        loop = points(body.findall("polyline")[2])
        self.assertEqual(len(loop), 4)
        self.assertEqual(loop[0][0], loop[-1][0])
        self.assertNotEqual(loop[0][1], loop[-1][1])
        self.assertNotEqual(loop[0][0], loop[1][0])
        self.assertIn("Retry", {item.text for item in body.findall("text")})
        partial = render("state", nodes[1:3], edges[1:3])
        self.assertEqual(len(partial.findall("circle")), 0)
        with self.assertRaisesRegex(ValueError, "Initial transition"):
            render("state", nodes, [edge("s", "p", "Authorize"), *edges[1:]])

    def test_flowchart_feedback_uses_free_port_and_plain_guard_labels(self):
        nodes = [
            node("s", "start", 0), node("input", "io", 1, 0, "Payment request"),
            node("d", "decision", 2, 0, "Still pending?"), node("retry", "process", 2, 1, "Poll status"),
            node("e", "end", 3),
        ]
        edges = [edge("s", "input"), edge("input", "d"), edge("d", "retry", "Yes"),
                 edge("d", "e", "No"), edge("retry", "d")]
        body = render("flowchart", nodes, edges)
        self.assertEqual(len(body.findall("circle")), 0)
        self.assertTrue({"Yes", "No"} <= {item.text for item in body.findall("text")})
        shapes = [points(item) for item in body.findall("polygon")]
        self.assertEqual(len([p for p in shapes if len(p) == 3]), len(edges))
        data, decision = [p for p in shapes if len(p) == 4]
        self.assertEqual(data[0][1], data[1][1])
        self.assertNotEqual(data[0][0], data[-1][0])
        paths = [points(item) for item in body.findall("polyline")]
        used_ports = {paths[1][-1], paths[2][0], paths[3][0], paths[4][-1]}
        self.assertEqual(used_ports, set(decision))

    def test_invalid_guards_and_unresolved_or_unreachable_nodes_are_rejected(self):
        nodes = [node("s", "start", 0), node("d", "decision", 1),
                 node("yes", "end", 2), node("no", "end", 2, 1)]
        edges = [edge("s", "d"), edge("d", "yes", "Approved")]
        for last in [edge("d", "no"), edge("d", "no", "[]"), edge("d", "no", "[Invalid"),
                     edge("d", "no", "[Approved]"), edge("d", "missing", "Invalid")]:
            with self.subTest(edge=last), self.assertRaises(ValueError):
                render("activity", nodes, [*edges, last])
        valid = [*edges, edge("d", "no", "Rejected")]
        for other in [node("unseen", "state", 3), node("bad", "action", 3),
                      node("s", "action", 3, 1, "Duplicate ID"), node("copy", "start", 0),
                      node("bad", "action", -1, 0, "Invalid grid")]:
            with self.subTest(node=other), self.assertRaises(ValueError):
                render("activity", [*nodes, other], valid)
        with self.assertRaisesRegex(ValueError, "reachable"):
            render("activity", [*nodes, node("lost", "action", 3, 0, "Lost")], [*valid, edge("lost", "yes")])

    def test_reject_invalid_synchronization_shapes_and_interleaved_bars(self):
        for kind in ("fork", "join", "decision", "merge"):
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                render("activity", [node("s", "start", 0), node("d", kind, 1), node("e", "end", 2)],
                       [edge("s", "d"), edge("d", "e", "OK")])
        for other in [node("b", "end", 1, 1), node("b", "end", 3), node("b", "end", 0, 1)]:
            with self.subTest(node=other), self.assertRaises(ValueError):
                render("activity", [node("s", "start", 0), node("f", "fork", 1), node("a", "end", 2), other],
                       [edge("s", "f"), edge("f", "a"), edge("f", "b")])
