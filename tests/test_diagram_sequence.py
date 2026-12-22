"""Message geometry, temporal constraints and fragment scope in sequence diagrams."""

from pathlib import Path
import sys
import unittest
from xml.etree import ElementTree as ET

sys.path.append(str(Path(__file__).resolve().parents[1] / "skills/software-engineering/scripts"))
try:
    from diagrams.canvas import Canvas
    from diagrams.sequence import draw
finally:
    sys.path.pop()


PEOPLE = [{"id": "a", "kind": "actor", "label": "Visitor"}, {"id": "b", "label": "Reception"}]
CALL = {"from": "a", "to": "b", "label": "Reserve room"}
REPLY = {"from": "b", "to": "a", "kind": "return", "label": "Confirmed"}
ALT = {"fragment": "alt", "guard": "Available"}
OTHER = {"else": "Full"}
END = {"end": True}


def render(events, people=PEOPLE):
    doc = {"type": "sequence", "title": "Room booking", "participants": people, "events": events}
    canvas = Canvas()
    size = draw(doc, canvas)
    ET.fromstring(canvas.svg(doc, *size))
    return canvas.body


def points(shape):
    return [tuple(map(float, pair.split(","))) for pair in shape.get("points").split()]


class SequenceTests(unittest.TestCase):
    def test_time_direction_lifelines_and_message_heads(self):
        result = render([CALL, REPLY, dict(CALL, kind="async")])
        lifelines = [line for line in result.findall("line") if line.get("stroke-dasharray")]
        self.assertEqual(len(lifelines), 2)
        self.assertTrue(all(line.get("x1") == line.get("x2") for line in lifelines))
        left, right = [float(line.get("x1")) for line in lifelines]
        messages = [p for p in result.findall("polyline") if len(points(p)) == 2]
        self.assertEqual([[x for x, _ in points(p)] for p in messages],
                         [[left, right], [right, left], [left, right]])
        times = [points(p)[0][1] for p in messages]
        self.assertLess(times[0], times[1])
        self.assertLess(times[1], times[2])
        self.assertEqual([bool(p.get("stroke-dasharray")) for p in messages], [False, True, False])
        tips = {(right, times[0]), (left, times[1]), (right, times[2])}
        filled = {points(p)[1] for p in result.findall("polygon") if len(points(p)) == 3}
        hollow = {points(p)[1] for p in result.findall("polyline") if len(points(p)) == 3}
        self.assertEqual(filled, {(right, times[0])})
        self.assertEqual(tips - filled, tips & hollow)

    def test_nested_fragments_notes_replies_and_self_calls(self):
        result = render([CALL, ALT, {"fragment": "loop", "guard": "More rooms"},
                         dict(CALL, **{"from": "b"}), END, REPLY, OTHER,
                         {"note": "<script>&", "over": ["a", "b"]}, dict(REPLY, label="Try again"), END])
        self.assertEqual(len([r for r in result.findall("rect") if r.get("fill") == "none"]), 2)
        self.assertFalse(result.findall(".//script"))
        labels = [node.text for node in result.findall("text")]
        self.assertIn("<script>&", labels)
        self.assertLess(labels.index("[Available]"), labels.index("[Full]"))
        loop, = [points(p) for p in result.findall("polyline") if len(points(p)) == 4]
        self.assertEqual(loop[0][0], loop[-1][0])
        self.assertLess(loop[0][1], loop[-1][1])

    def test_unavailable_calls_cannot_be_answered(self):
        for events in [[REPLY], [CALL, REPLY, REPLY], [dict(CALL, kind="async"), REPLY],
                       [ALT, CALL, OTHER, REPLY, END], [CALL, ALT, REPLY, OTHER, CALL, END, REPLY],
                       [{"fragment": "opt", "guard": "Available"}, CALL, END, REPLY]]:
            with self.subTest(events=events), self.assertRaisesRegex(ValueError, "Return"):
                render(events)
        render([ALT, CALL, OTHER, CALL, END, REPLY])

    def test_invalid_orders_unknown_fields_and_unresolved_participants(self):
        for events in [[], [END], [CALL, OTHER], [ALT, CALL], [ALT, CALL, END], [ALT, CALL, OTHER, END],
                       [dict(ALT, fragment="opt"), CALL, OTHER, CALL, END], [dict(CALL, to="absent")],
                       [dict(CALL, kind="bad")], [dict(CALL, auth="bad")], [CALL, {"note": "x", "over": []}],
                       [CALL, {"note": "x", "over": ["absent"]}], [ALT, CALL, OTHER, CALL, {"end": 1}]]:
            with self.subTest(events=events), self.assertRaises(ValueError):
                render(events)
        with self.assertRaises(ValueError):
            render([CALL], PEOPLE + [PEOPLE[0]])
