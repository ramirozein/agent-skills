"""UML class and Crow's Foot entity relationship diagrams on a shared routing grid."""

from collections import defaultdict
from graphlib import CycleError, TopologicalSorter
from itertools import pairwise
import re

from .canvas import ACCENT, INK, LINE, MUTED, PAPER, SOFT, WHITE, fields, identifier, label, require, width


ASSOCIATIONS = ("association", "directed", "aggregation", "composition")
INHERITANCE = ("generalization", "realization")
CROW = ("1", "0..1", "0..*", "1..*")


def _size(node, erd):
    fields(node, {"id", "label", "row", "col"}, {"fields"} if erd else {"attributes", "methods", "stereotype"})
    sizes = [208, width(label(node["label"]), 17, 700) + 44]
    if erd:
        columns = node.get("fields")
        require(isinstance(columns, list) and 1 <= len(columns) <= 24, "Provide 1..24 fields per entity")
        names = set()
        for column in columns:
            fields(column, {"name", "type"}, {"key"})
            if "key" in column:
                require(column["key"] in ("PK", "FK", "PK/FK"), "Expected PK, FK or PK/FK")
            name = label(column["name"])
            require(name not in names, "Duplicate entity field")
            names.add(name)
            sizes.append(width(name, 14) + width(label(column["type"]), 13) + 112)
        return max(sizes), 68 + 32 * len(columns)

    height = 44
    if "stereotype" in node:
        sizes.append(width(label(node["stereotype"]), 13) + 68)
        height += 20
    for section in ("attributes", "methods"):
        members = node.get(section, [])
        require(isinstance(members, list) and len(members) <= 24, f"Expected up to 24 {section}")
        sizes.extend(width(label(item), 14) + 36 for item in members)
        height += 18 + 25 * len(members)
    return max(sizes), max(height, 96)


def _draw_node(canvas, node, box, erd):
    x, y, w, h = box
    canvas.rect(x, y, w, h, fill=WHITE, stroke=MUTED)
    if erd:
        canvas.rect(x, y, w, 46, fill=INK, stroke=INK)
        canvas.text(x + 16, y + 29, node["label"], 17, WHITE, 700, "start")
        for index, column in enumerate(node["fields"]):
            center = y + 73 + 32 * index
            if index:
                canvas.line(x + 14, center - 16, x + w - 14, center - 16, PAPER, 1.5)
            if "key" in column:
                primary = "PK" in column["key"]
                canvas.rect(x + 12, center - 10, 45, 20, SOFT if primary else PAPER, "none", 4)
                canvas.text(x + 34.5, center + 4, column["key"], 11, ACCENT if primary else MUTED, 700)
            canvas.text(x + 68, center + 5, column["name"], 14, INK, 400, "start")
            canvas.text(x + w - 15, center + 5, column["type"], 13, MUTED, 400, "end")
        return
    header = 64 if "stereotype" in node else 44
    canvas.rect(x + 1, y + 1, w - 2, header - 1, SOFT, "none")
    if "stereotype" in node:
        canvas.text(x + w / 2, y + 21, f'«{node["stereotype"]}»', 13, ACCENT)
    canvas.text(x + w / 2, y + header - 16, node["label"], 17, INK, 700)
    top = y + header
    for section in ("attributes", "methods"):
        canvas.line(x, top, x + w, top, LINE, 1)
        for member in node.get(section, []):
            canvas.text(x + 16, top + 26, member, 14, INK, 400, "start")
            top += 25
        top += 18


def _validate_edge(edge, erd):
    ends = {"fromMultiplicity", "toMultiplicity"}
    fields(edge, {"from", "to"} | (ends if erd else set()),
           {"label"} if erd else ends | {"label", "kind"})
    identifier(edge["from"])
    identifier(edge["to"])
    if "label" in edge:
        label(edge["label"])
    if erd:
        require(all(edge[k] in CROW for k in ends), "Expected 1, 0..1, 1..* or 0..* at each entity")
        return
    kind = edge.get("kind", "association")
    require(kind in ASSOCIATIONS + INHERITANCE + ("dependency",), "Unknown class relationship")
    if kind in INHERITANCE:
        require(edge["from"] != edge["to"], "A class cannot inherit from itself")
    for key in ends & edge.keys():
        require(kind in ASSOCIATIONS, "Only association ends can have multiplicities")
        value = label(edge[key])
        require(re.fullmatch(r"\*|[0-9]+(?:\.\.(?:[0-9]+|\*))?", value), "Invalid UML multiplicity")
        bounds = value.split("..")
        require(bounds[-1] == "*" or int(bounds[0]) <= int(bounds[-1]), "Reversed UML multiplicity")
        if key == "fromMultiplicity" and kind == "composition":
            require(bounds[-1] != "*" and int(bounds[-1]) <= 1, "A part has at most one composite owner")


def _relationships(edges, erd):
    """A pair may participate in several roles. Keep each role identifiable."""
    seen = set()
    hierarchy = TopologicalSorter()
    for edge in edges:
        _validate_edge(edge, erd)
        kind = edge.get("kind", "association")
        ends = edge["from"], edge["to"]
        if kind == "generalization":
            hierarchy.add(*ends)
        if kind == "association":
            ends = tuple(sorted(ends))
        key = kind, ends, edge.get("label", "").strip()
        require(key not in seen, "Duplicate relationship. Give parallel roles distinct labels")
        seen.add(key)
    try:
        hierarchy.prepare()
    except CycleError as exc:
        raise ValueError("A generalization hierarchy cannot contain a cycle") from exc


def _draw_end(canvas, start, other, style):
    x, y = start
    dx = (other[0] > x) - (other[0] < x)
    dy = (other[1] > y) - (other[1] < y)

    def point(along, across=0):
        return x + dx * along - dy * across, y + dy * along + dx * across

    if style in CROW:
        if style.endswith("*"):
            canvas.polyline([point(0, -8), point(15), point(0, 8)])
        else:
            canvas.line(*point(8, -8), *point(8, 8))
        if style.startswith("0"):
            canvas.circle(*point(24), 5.5)
        else:
            canvas.line(*point(21, -8), *point(21, 8))
    elif style in ("aggregation", "composition"):
        fill = INK if style == "composition" else WHITE
        canvas.polygon([start, point(11, 7), point(22), point(11, -7)], fill)
    elif style in INHERITANCE:
        canvas.polygon([start, point(16, -9), point(16, 9)])
    elif style in ("dependency", "directed"):
        canvas.polyline([point(12, -6), start, point(12, 6)])


def _annotations(edge, points):
    for key, start, other in (("fromMultiplicity", points[0], points[1]),
                              ("toMultiplicity", points[-1], points[-2])):
        if key in edge and edge.get("kind"):
            text = edge[key]
            half = width(text, 13) / 2
            x, y = start
            if other[0] == x:
                yield x + 10 + half, y + (17 if other[1] > y else -17), text
            else:
                yield x + (10 + half) * (1 if other[0] > x else -1), y - 17, text
    if "label" in edge:
        text = edge["label"]
        # Prefer horizontal segments with space for the name and both terminal markers.
        def room(pair):
            (x, y), (u, v) = pair
            return abs(x-u) - width(text, 13) + 16 if y == v else abs(y-v) - 24
        (x, y), (u, v) = max(pairwise(points), key=room)
        yield (x + u) / 2, (y + v) / 2, text


def draw_edge(canvas, edge, points, erd=False):
    kind = edge.get("kind", "association")
    dash = "6 5" if kind in ("dependency", "realization") else None
    canvas.polyline(points, dash=dash)
    if erd:
        _draw_end(canvas, points[0], points[1], edge["fromMultiplicity"])
        _draw_end(canvas, points[-1], points[-2], edge["toMultiplicity"])
    elif kind in ("composition", "aggregation"):
        _draw_end(canvas, points[0], points[1], kind)
    else:
        _draw_end(canvas, points[-1], points[-2], kind)
    for x, y, name in _annotations(edge if erd else {**edge, "kind": kind}, points):
        w = width(name, 13) + 8
        canvas.rect(x - w / 2, y - 10, w, 20, WHITE, "none")
        canvas.text(x, y + 4.5, name, 13, MUTED)


def _centers(nodes, sizes, axis, gap):
    index = 0 if axis == "col" else 1
    cells = defaultdict(int)
    for node in nodes:
        position = node[axis]
        require(type(position) is int and 0 <= position < 32, f"Expected {axis} in 0..31")
        cells[position] = max(cells[position], sizes[node["id"]][index])
    result = {}
    offset = 0
    for position, size in sorted(cells.items()):
        result[position] = offset + size / 2
        offset += size + gap
    return result


def _ports(box, taken, clearance):
    x, y, w, h = box
    for dx, dy in [(1, 0), (0, 1), (-1, 0), (0, -1)]:
        for shift in (0, 32, -32, 64, -64, 96, -96):
            if abs(shift) + 12 > (h if dx else w) / 2:
                continue
            port = (x + w * (dx + 1) / 2 + shift * abs(dy), y + h * (dy + 1) / 2 + shift * abs(dx))
            if port not in taken:
                # Preserve room for both crow's-foot markers even at high-degree nodes.
                distance = (clearance if dx else 44) + shift / 8
                yield port, (port[0] + dx * distance, port[1] + dy * distance)
                break


def _compact(points):
    result = []
    for point in points:
        if result and point == result[-1]:
            continue
        if len(result) >= 2:
            (x, y), (u, v) = result[-2:]
            if x == u == point[0] or y == v == point[1]:
                if (u - x) * (point[0] - u) + (v - y) * (point[1] - v) < 0:
                    return []
                result.pop()
        result.append(point)
    return result


def _routes(source, destination, taken, clearance):
    """Try the two elbows between stubs, then detours along the adjacent gutters."""
    left, top, w, h = source
    for first, a in _ports(source, taken, clearance):
        for last, b in _ports(destination, taken, clearance):
            if first == last:
                continue
            yield _compact([first, a, (a[0], b[1]), b, last])
            yield _compact([first, a, (b[0], a[1]), b, last])
            if a[1] == first[1] and b[1] == last[1]:
                for y in (top - 48, top + h + 48):
                    yield _compact([first, a, (a[0], y), (b[0], y), b, last])
            if a[0] == first[0] and b[0] == last[0]:
                for x in (left - 48, left + w + 48):
                    yield _compact([first, a, (x, a[1]), (x, b[1]), b, last])


def _overlap(a, b, margin=0):
    x, y, w, h = a
    u, v, width_b, height_b = b
    return x < u + width_b + margin and u < x + w + margin and y < v + height_b + margin and v < y + h + margin


def _segments(points):
    return [(min(x, u), min(y, v), abs(x - u), abs(y - v)) for (x, y), (u, v) in pairwise(points)]


def _labels(edge, points):
    for x, y, text in _annotations(edge, points):
        w = width(text, 13) + 8
        yield x - w / 2, y - 10, w, 20


def _choose(edge, boxes, taken, lines, names):
    source, destination = boxes[edge["from"]], boxes[edge["to"]]
    best, best_cost = None, float("inf")
    clearance = 44 + width(edge.get("label", ""), 13) / 2
    for points in _routes(source, destination, taken, clearance):
        if len(points) < 2:
            continue
        segments = _segments(points)
        cost = sum(w + h for _, _, w, h in segments) + 52 * len(segments)
        if cost >= best_cost:
            continue
        if any(_overlap(part, box) for part in segments for box in boxes.values()):
            continue
        labels = list(_labels(edge, points))
        if any(_overlap(text, box, 2) for text in labels for box in boxes.values()):
            continue
        if any(_overlap(name, other) for i, name in enumerate(labels) for other in labels[:i]):
            continue
        for part in segments:
            for other in lines:
                if _overlap(part, other, 7):
                    cost += 4200 if bool(part[2]) == bool(other[2]) else 120
        if any(_overlap(text, other, 3) for text in labels for other in lines + names):
            continue
        if any(_overlap(part, text, 3) for part in segments for text in names):
            continue
        if cost < best_cost:
            best, best_cost = points, cost
    require(best, f'No clear route between {edge["from"]} and {edge["to"]}. Move a node or shorten its label.')
    return best


def layout(nodes, edges, sizes):
    """Return positioned boxes, routes in input order, and the occupied canvas size."""
    require(isinstance(nodes, list) and 1 <= len(nodes) <= 32, "Expected 1..32 nodes")
    require(isinstance(edges, list) and len(edges) <= 48, "Expected at most 48 edges")
    by_id = {identifier(n["id"]): n for n in nodes}
    require(len(by_id) == len(nodes), "Duplicate node ID")
    for edge in edges:
        for endpoint in ("from", "to"):
            require(identifier(edge[endpoint]) in by_id, "Unknown relationship endpoint")
    gap = 116 + max((width(label(e["label"]), 13) for e in edges if "label" in e), default=0)
    xs = _centers(nodes, sizes, "col", gap)
    ys = _centers(nodes, sizes, "row", 120)
    require(len({(n["row"], n["col"]) for n in nodes}) == len(nodes), "Duplicate grid position")
    boxes = {}
    for key, node in by_id.items():
        w, h = sizes[key]
        boxes[key] = xs[node["col"]] - w / 2, ys[node["row"]] - h / 2, w, h

    def distance(i):
        a, b = (by_id[edges[i][key]] for key in ("from", "to"))
        return abs(a["col"] - b["col"]) + abs(a["row"] - b["row"])

    routes = [None] * len(edges)
    taken, lines, names = set(), [], []
    for i in sorted(range(len(edges)), key=distance):
        points = _choose(edges[i], boxes, taken, lines, names)
        routes[i] = points
        taken.update((points[0], points[-1]))
        lines.extend(_segments(points))
        names.extend(_labels(edges[i], points))

    occupied = list(boxes.values()) + lines + names
    x0 = min(b[0] for b in occupied) - 4
    y0 = min(b[1] for b in occupied) - 4
    w = max(x + w for x, y, w, h in occupied) - x0 + 4
    h = max(y + h for x, y, w, h in occupied) - y0 + 4
    boxes = {key: (x-x0, y-y0, bw, bh) for key, (x, y, bw, bh) in boxes.items()}
    routes = [[(x-x0, y-y0) for x, y in route] for route in routes]
    return boxes, routes, w, h


def draw(doc, canvas):
    fields(doc, {"type", "title", "nodes"}, {"edges", "subtitle"})
    require(doc["type"] in ("class", "erd"), "Expected a class or entity relationship diagram")
    erd = doc["type"] == "erd"
    nodes, edges = doc["nodes"], doc.get("edges", [])
    require(isinstance(nodes, list) and 1 <= len(nodes) <= 32, "Expected 1..32 nodes")
    require(isinstance(edges, list) and len(edges) <= 48, "Expected at most 48 edges")
    sizes = {}
    for node in nodes:
        size = _size(node, erd)
        sizes[identifier(node["id"])] = size
    _relationships(edges, erd)
    if not erd:
        edges = [{"kind": "association", **edge} for edge in edges]
    boxes, routes, w, h = layout(nodes, edges, sizes)
    for node in nodes:
        _draw_node(canvas, node, boxes[node["id"]], erd)
    for edge, points in zip(edges, routes):
        draw_edge(canvas, edge, points, erd)
    return w, h
