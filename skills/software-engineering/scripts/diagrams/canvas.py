"""Shared typography, geometry and passive SVG output for local diagrams."""

import math
import re
import unicodedata
from xml.etree import ElementTree as ET

INK = "#192F43"
MUTED = "#445D71"
LINE = "#839AAB"
ACCENT = "#006D68"
SOFT = "#E1F4EF"
PAPER = "#F3F7FA"
WHITE = "#FFFFFF"
WARM = "#FFF3DA"
WARN = "#92450D"
RED = "#A22A3F"
BLUSH = "#FDECEF"

TYPES = {
    "sequence": "UML  /  SEQUENCE", "class": "UML  /  CLASS", "activity": "UML  /  ACTIVITY",
    "state": "UML  /  STATE MACHINE", "erd": "ENTITY RELATIONSHIP", "flowchart": "FLOWCHART",
    "comparison": "COMPARISON", "component": "UML  /  COMPONENT", "deployment": "UML  /  DEPLOYMENT",
    "use-case": "UML  /  USE CASE",
    "value-chain": "VALUE CHAIN", "raci": "RESPONSIBILITY MATRIX  /  RACI",
    "cloud": "CLOUD ARCHITECTURE",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fields(obj, required, optional=frozenset()):
    require(isinstance(obj, dict), "Expected an object")
    missing = set(required) - obj.keys()
    extra = obj.keys() - set(required) - set(optional)
    require(not missing, f"Missing keys: {sorted(missing)}")
    require(not extra, f"Unexpected keys: {sorted(extra)}")


def label(value):
    require(isinstance(value, str) and 0 < len(value) <= 240 and value.strip() and value.isprintable(),
            "Use a nonempty printable label of at most 240 characters")
    return value


def identifier(value):
    require(isinstance(value, str) and re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_-]{0,63}", value),
            "Expected a short identifier starting with a letter")
    return value


def _em(char):
    if unicodedata.combining(char):
        return 0
    if unicodedata.east_asian_width(char) in ("W", "F"):
        return 1.12
    if char in " ilI.,:;!'|`":
        return 0.36
    if char in "WM@%wm&":
        return 1.02
    if char.isupper():
        return 0.79
    if char.isascii():
        return 0.64
    return 0.9


def width(label, size=15, weight=400):
    """Conservative estimates keep the renderer independent of installed fonts."""
    return math.ceil(sum(map(_em, label)) * size * (1.06 if weight >= 600 else 1))


def wrap(label, max_width, size=15, weight=400):
    lines = []
    current = ""
    for word in label.split():
        candidate = f"{current} {word}" if current else word
        if current and width(candidate, size, weight) > max_width:
            lines.append(current)
            current = ""
        if width(word, size, weight) > max_width:
            for char in word:
                if current and width(current + char, size, weight) > max_width:
                    lines.append(current)
                    current = ""
                current += char
        else:
            current = f"{current} {word}" if current else word
    return lines + [current]


def _value(value):
    return str(round(value, 2)) if isinstance(value, float) else str(value)


def _add(parent, tag, **attributes):
    return ET.SubElement(parent, tag, {k.replace("_", "-"): _value(v)
                                       for k, v in attributes.items() if v is not None})


class Canvas:
    """Only fixed SVG primitives are emitted. Source strings become XML text nodes."""

    def __init__(self, display=None):
        self.display = display or {}
        self.body = ET.Element("g")

    def rect(self, x, y, w, h, fill=WHITE, stroke=LINE, r=0, sw=1.5, dash=None):
        _add(self.body, "rect", x=x, y=y, width=w, height=h, fill=fill, stroke=stroke, rx=r,
             stroke_width=sw, stroke_dasharray=dash)

    def circle(self, x, y, r, fill=WHITE, stroke=INK, sw=1.5):
        _add(self.body, "circle", cx=x, cy=y, r=r, fill=fill, stroke=stroke, stroke_width=sw)

    def ellipse(self, x, y, rx, ry, fill=WHITE, stroke=INK, sw=1.5):
        _add(self.body, "ellipse", cx=x, cy=y, rx=rx, ry=ry, fill=fill, stroke=stroke, stroke_width=sw)

    def line(self, x1, y1, x2, y2, stroke=INK, sw=1.5, dash=None):
        _add(self.body, "line", x1=x1, y1=y1, x2=x2, y2=y2, stroke=stroke, stroke_width=sw,
             stroke_dasharray=dash)

    def polyline(self, points, stroke=INK, sw=1.5, dash=None):
        _add(self.body, "polyline", points=self._points(points), fill="none", stroke=stroke,
             stroke_width=sw, stroke_dasharray=dash)

    def polygon(self, points, fill=WHITE, stroke=INK, sw=1.5):
        _add(self.body, "polygon", points=self._points(points), fill=fill, stroke=stroke, stroke_width=sw)

    @staticmethod
    def _points(points):
        return " ".join(f"{_value(x)},{_value(y)}" for x, y in points)

    def text(self, x, y, label, size=15, fill=INK, weight=400, anchor="middle"):
        _add(self.body, "text", x=x, y=y, font_size=size, fill=fill,
             font_weight=weight, text_anchor=anchor).text = str(label)

    def svg(self, doc, w, h):
        require(0 < w <= 16000 and 0 < h <= 16000, "Split this view into smaller diagrams")
        margin = 36
        w = max(w, 450)
        title = wrap(doc["title"], w, 26, 700)
        sub = wrap(doc["subtitle"], w, 15) if "subtitle" in doc else []
        y = 69 + 33 * (len(title) - 1)
        top = y + (9 + 22 * len(sub) if sub else 0) + 37
        total = w + 2 * margin
        height = h + top + margin
        root = ET.Element("svg", xmlns="http://www.w3.org/2000/svg",
                          viewBox=f"0 0 {total} {height}", width=str(total), height=str(height),
                          role="img", **{"aria-labelledby": "title description",
                                         "font-family": "Arial, Liberation Sans, DejaVu Sans, sans-serif"})
        _add(root, "title", id="title").text = doc["title"]
        caption = self.display.get("caption", TYPES[doc["type"]])
        _add(root, "desc", id="description").text = doc.get("subtitle", caption)
        _add(root, "rect", width=total, height=height, fill=WHITE)
        header = Canvas()
        header.line(margin, 30, margin + 24, 30, ACCENT, 3)
        header.text(margin + 35, 34, caption, 12, ACCENT, 700, "start")
        for i, line in enumerate(title):
            header.text(margin, 69 + 33 * i, line, 26, INK, 700, "start")
        for i, line in enumerate(sub):
            header.text(margin, y + 29 + 22 * i, line, 15, MUTED, 400, "start")
        root.append(header.body)
        self.body.set("transform", f"translate({margin} {top})")
        root.append(self.body)
        ET.indent(root)
        return ET.tostring(root, encoding="unicode") + "\n"
