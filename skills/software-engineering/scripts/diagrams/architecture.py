"""UML component dependencies, deployment paths and use cases."""

from math import sqrt

from .canvas import (ACCENT, INK, MUTED, PAPER, SOFT, WHITE, fields, identifier, label,
                     require, width, wrap)
from .relations import draw_edge, layout


def _node_size(node, view):
    base = {"id", "label", "row", "col"}
    if view == "use-case":
        fields(node, base | {"kind"})
        require(node["kind"] in ("actor", "case"), "Expected an actor or a case")
        require(type(node["col"]) is int and (node["col"] == 0) == (node["kind"] == "actor"),
                "Place external actors in column zero and goals inside the system")
    elif view == "component":
        fields(node, base)
    else:
        fields(node, base, {"artifacts", "kind"})
        require(node.get("kind", "node") in ("node", "device", "executionEnvironment"),
                "Choose a node, device or executionEnvironment")
    name = label(node["label"])
    if view == "use-case":
        return max(164, width(name, 15, 600) + 68), 100
    artifacts = node.get("artifacts", [])
    require(isinstance(artifacts, list) and len(artifacts) <= 12, "Use up to twelve artifacts")
    return max([268, width(name, 16, 700) + 58] +
               [width(label(item), 14) + 58 for item in artifacts]), 100 + len(artifacts) * 25


def _relation(view, edge, nodes):
    fields(edge, {"from", "to"}, {"kind"} if view == "use-case" else {"label"})
    a, b = identifier(edge["from"]), identifier(edge["to"])
    require(a in nodes and b in nodes and a != b, "Specify two distinct existing endpoints")
    if view != "use-case":
        return {**edge, "kind": "dependency" if view == "component" else "association"}
    kind = edge.get("kind", "association")
    roles = [nodes[key]["kind"] for key in (a, b)]
    if kind == "association":
        require(roles.count("actor") == 1, "Associate an actor with a goal")
        return edge
    require(kind in ("include", "extend") and roles == ["case", "case"],
            "Use include or extend only between goals")
    return {**edge, "kind": "dependency", "label": f"«{kind}»"}


def _paint(canvas, view, node, box):
    x, y, w, h = box
    cx, cy = x + w / 2, y + h / 2
    if view == "use-case":
        if node["kind"] == "actor":
            canvas.circle(cx, cy - 31, 10, SOFT, ACCENT, 2)
            canvas.line(cx, cy - 21, cx, cy + 5, ACCENT, 2)
            canvas.line(cx - 20, cy - 10, cx + 20, cy - 10, ACCENT, 2)
            canvas.polyline([(cx - 15, cy + 23), (cx, cy + 5), (cx + 15, cy + 23)], ACCENT, 2)
            canvas.text(cx, cy + 47, node["label"], 15, INK, 600)
        else:
            canvas.ellipse(cx, cy, w / 2, h / 2, SOFT, ACCENT)
            canvas.text(cx, cy + 5, node["label"], 15, INK, 600)
    elif view == "component":
        canvas.rect(x, y, w, h, SOFT, ACCENT)
        canvas.text(cx, y + 37, "«component»", 14, ACCENT)
        canvas.text(cx, y + 66, node["label"], 16, INK, 700)
    else:
        right, bottom = x + w, y + h
        canvas.polygon([(x, y + 12), (x + 12, y), (right, y), (right - 12, y + 12)], SOFT, ACCENT)
        canvas.polygon([(right - 12, y + 12), (right, y), (right, bottom - 12),
                        (right - 12, bottom)], PAPER, ACCENT)
        canvas.rect(x, y + 12, w - 12, h - 12, WHITE, ACCENT)
        kind = node.get("kind", "node")
        canvas.text(cx - 6, y + 38, f"«{kind}»", 14, ACCENT)
        canvas.text(cx - 6, y + 65, node["label"], 16, INK, 700)
        if node.get("artifacts"):
            canvas.line(x, y + 78, right - 12, y + 78, ACCENT, 1)
            for index, text in enumerate(node["artifacts"]):
                canvas.text(cx - 6, y + 103 + 25 * index, text, 14, MUTED)


def _boundary(node, box, point):
    # The shared router ends on a rectangle. Intersect the actual symbol.
    x, y, w, h = box
    cx, cy = x + w / 2, y + h / 2
    px, py = point
    if node["kind"] == "actor":
        return cx + (20 if px > cx else -20), cy - 10
    if py in (y, y + h):
        scale = sqrt(max(0, 1 - ((px - cx) * 2 / w) ** 2))
        return px, cy + (py - cy) * scale
    scale = sqrt(max(0, 1 - ((py - cy) * 2 / h) ** 2))
    return cx + (px - cx) * scale, py


def draw(doc, canvas):
    view = doc["type"]
    goals = view == "use-case"
    fields(doc, {"type", "title", "nodes", "edges"} | ({"system"} if goals else set()), {"subtitle"})
    nodes, edges = doc["nodes"], doc["edges"]
    require(isinstance(nodes, list) and 1 <= len(nodes) <= 32, "Provide 1..32 nodes")
    require(isinstance(edges, list) and len(edges) <= 48, "Provide at most 48 edges")
    sizes = {}
    for node in nodes:
        size = _node_size(node, view)
        sizes[identifier(node["id"])] = size
    index = {node["id"]: node for node in nodes}
    edges = [_relation(view, e, index) for e in edges]
    boxes, routes, w, h = layout(nodes, edges, sizes)
    if goals:
        subjects = [n for n in nodes if n["kind"] == "case"]
        require(subjects, "Show at least one goal")
        left = min(boxes[n["id"]][0] for n in subjects)
        names = wrap(label(doc["system"]), w - left, 15, 600)
        pad = 35 + 21 * len(names)
        boxes = {k: (x + 28, y + pad, bw, bh) for k, (x, y, bw, bh) in boxes.items()}
        routes = [[(x + 28, y + pad) for x, y in path] for path in routes]
        w, h = w + 56, h + pad + 28
        canvas.rect(left + 4, 3, w - left - 8, h - 6, WHITE, MUTED)
        for i, name in enumerate(names):
            canvas.text(left + 24, 29 + 21 * i, name, 15, INK, 600, "start")
    for key, node in index.items():
        _paint(canvas, view, node, boxes[key])
    for edge, path in zip(edges, routes):
        if goals:
            for i, key in ((0, edge["from"]), (-1, edge["to"])):
                path[i] = _boundary(index[key], boxes[key], path[i])
        draw_edge(canvas, edge, path)
    return w, h
