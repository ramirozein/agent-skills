"""Draw explicitly placed workflow nodes and route links through the grid gutters."""

from collections import defaultdict
from dataclasses import dataclass
from math import ceil

from .canvas import ACCENT, INK, MUTED, SOFT, WARM, WARN, WHITE, fields, identifier, label, require, width, wrap

KINDS = {
    "activity": {"start", "end", "action", "decision", "fork", "join", "merge"},
    "state": {"start", "end", "state", "choice"},
    "flowchart": {"start", "end", "process", "decision", "io"},
}
BRANCH = {"decision", "choice"}
BARS = {"fork", "join"}
DIAMONDS = BRANCH | {"merge"}


def _validate(doc):
    fields(doc, {"type", "title", "nodes", "edges"}, {"subtitle"})
    view = doc["type"]
    require(isinstance(doc["nodes"], list) and 1 <= len(doc["nodes"]) <= 80, "Provide 1 to 80 nodes")
    require(isinstance(doc["edges"], list) and len(doc["edges"]) <= 160, "Provide up to 160 edges")
    nodes, cells = {}, set()
    for node in doc["nodes"]:
        fields(node, {"id", "kind", "row", "col"}, {"label"})
        key, kind = identifier(node["id"]), identifier(node["kind"])
        require(kind in KINDS[view], f"Invalid {view} node kind {kind}")
        cell = (node["row"], node["col"])
        require(all(type(v) is int and 0 <= v <= 63 for v in cell), "Use grid coordinates from 0 to 63")
        require(key not in nodes and cell not in cells, f"Duplicate ID or occupied cell at {key}")
        cells.add(cell)
        if kind in {"state", "action", "process", "io"} or (view == "flowchart" and kind == "decision"):
            require("label" in node, f"Missing label on {key}")
        if "label" in node:
            require(view == "flowchart" or kind in {"action", "state", *BRANCH}, f"Unexpected label on {key}")
            label(node["label"])
        nodes[key] = node

    incoming, outgoing = defaultdict(list), defaultdict(list)
    edges = []
    for edge in doc["edges"]:
        fields(edge, {"from", "to"}, {"label"})
        a, b = identifier(edge["from"]), identifier(edge["to"])
        require(a in nodes and b in nodes, f"Unknown endpoint in {a} to {b}")
        text = label(edge["label"]).strip() if "label" in edge else ""
        if nodes[a]["kind"] in BRANCH:
            require(text, f"Each branch from {a} requires a guard")
            if view != "flowchart":
                require(text.startswith("[") == text.endswith("]"), f"Unbalanced guard on {a}")
                if text.startswith("[") and text.endswith("]"):
                    text = text[1:-1].strip()
                require(text, f"Empty guard on {a}")
                text = f"[{text}]"
            require(all(guard != text for _, guard in outgoing[a]), f"Duplicate guard on {a}")
        if nodes[a]["kind"] == "start" and view == "state":
            require(not text or text.startswith("/"), "Initial transition cannot have a trigger or guard")
        require((b, text) not in outgoing[a], f"Duplicate edge from {a} to {b}")
        outgoing[a].append((b, text))
        incoming[b].append(a)
        edges.append((a, b, text))

    starts = [key for key, node in nodes.items() if node["kind"] == "start"]
    require(starts or view == "state", "Provide a start node")
    require(view == "activity" or len(starts) <= 1, "Use a single start node")
    for key, node in nodes.items():
        kind = node["kind"]
        n, m = len(incoming[key]), len(outgoing[key])
        if kind == "start":
            require(n == 0 and m == 1, f"Start {key} needs one outgoing edge and no incoming edges")
        elif kind == "end":
            require(n and not m, f"End {key} needs incoming edges only")
        elif kind in {"merge", "join"}:
            require(n >= 2 and m == 1, f"{kind} {key} needs multiple inputs and one output")
        elif view == "flowchart" and kind == "decision":
            require(n >= 1 and m >= 2, f"Decision {key} needs an input and multiple outputs")
        elif kind in BRANCH | {"fork"}:
            require(n == 1 and m >= 2, f"{kind} {key} needs one input and multiple outputs")
        elif kind != "state":
            require(m == 1, f"Use one output on {key}, with a decision or fork for branching")
        if kind in BARS:
            row = node["row"]
            require(sum(r == row for r, _ in cells) == 1, f"Give bar {key} its own row")
            before = [nodes[i] for i in incoming[key]]
            after = [nodes[i] for i, _ in outgoing[key]]
            for side in (before, after):
                require(len({x["col"] for x in side}) == len(side), f"Use distinct branch columns at {key}")
            require(all(x["row"] < row for x in before) and all(x["row"] > row for x in after),
                    f"Direct the flow downward through {key}")
    if starts:
        seen = set()
        while starts:
            key = starts.pop()
            if key not in seen:
                seen.add(key)
                starts.extend(i for i, _ in outgoing[key])
        require(len(seen) == len(nodes), "All nodes must be reachable from a start")
    return nodes, edges


@dataclass(frozen=True)
class Box:
    x: float
    y: float
    w: float
    h: float

    def overlaps(self, other, gap=0):
        return (2 * abs(self.x - other.x) < self.w + other.w + 2 * gap and
                2 * abs(self.y - other.y) < self.h + other.h + 2 * gap)


def _measure(node, view):
    kind = node["kind"]
    if kind in BARS:
        return 72, 7, []
    if kind in {"start", "end"} and view != "flowchart":
        d = 18 if kind == "start" else 26
        return d, d, []
    if kind in DIAMONDS and "label" not in node:
        return 34, 34, []
    lines = wrap(node.get("label", kind.title()), 122 if kind in DIAMONDS else 178, 15, 600)
    w = max(width(line, 15, 600) for line in lines)
    h = 19 * len(lines)
    if kind in DIAMONDS:
        return max(118, 2 * w + 18), max(70, 2 * h + 18), lines
    return max(110, w + (68 if kind == "io" else 40)), h + 27, lines


def _axis(nodes, sizes, axis, gap):
    centers, tracks = {}, []
    pos = 0
    for i in range(max(node[axis] for node in nodes.values()) + 1):
        span = max((sizes[key] for key, node in nodes.items() if node[axis] == i), default=16)
        tracks.append(pos - gap / 2)
        centers[i] = pos + span / 2
        pos += span + gap
    tracks.append(pos - gap / 2)
    return centers, tracks


def _layout(nodes, edges, view):
    sizes = {key: _measure(n, view) for key, n in nodes.items()}
    xs, lanes = _axis(nodes, {k: s[0] for k, s in sizes.items()}, "col", 96)
    ys, gutters = _axis(nodes, {k: s[1] for k, s in sizes.items()}, "row", 64)
    boxes, lines = {}, {}
    for key, node in nodes.items():
        x, y = xs[node["col"]], ys[node["row"]]
        w, h, lines[key] = sizes[key]
        if node["kind"] in BARS:
            span = [x] + [xs[nodes[k]["col"]] for a, b, _ in edges if key in (a, b) for k in (a, b)]
            x, w = (min(span) + max(span)) / 2, max(span) - min(span) + 72
        boxes[key] = Box(x, y, w, h)
    return boxes, lines, lanes, gutters


def _paths(source, target, x_tracks, y_tracks, loop):
    """Try direct paths first and use gutters for detours and return edges."""
    x, y = source.x, source.y
    u, v = target.x, target.y
    if loop:
        for offset in x_tracks:
            yield [(x, y + 10), (offset, y + 10), (offset, y - 10), (x, y - 10)]
        return
    if x == u or y == v:
        yield [(x, y), (u, v)]
    else:
        yield [(x, y), (u, y), (u, v)]
        yield [(x, y), (x, v), (u, v)]
    if y != v:
        for offset in x_tracks:
            yield [(x, y), (offset, y), (offset, v), (u, v)]
    if x != u:
        for offset in y_tracks:
            yield [(x, y), (x, offset), (u, offset), (u, v)]
    # On a feedback loop the near side and both adjacent ports may be occupied.
    # Round the target through a gutter so the edge can enter at the far port.
    if y == v:
        far = min((t for t in x_tracks if (t - u) * (x - u) < 0), key=lambda t: abs(t - u), default=None)
        if far is not None:
            for track in y_tracks:
                yield [(x, y), (x, track), (far, track), (far, v), (u, v)]
    elif x == u:
        far = min((t for t in y_tracks if (t - v) * (y - v) < 0), key=lambda t: abs(t - v), default=None)
        if far is not None:
            for track in x_tracks:
                yield [(x, y), (track, y), (track, far), (u, far), (u, v)]


def _port(point, neighbor, box, kind):
    """Trim the connector to the shape and leave room for the arrowhead."""
    x, y = point
    u, v = neighbor
    if x == u:
        distance = box.h / 2
        if abs(v - y) >= distance + 14:
            return x, y + (distance if v > y else -distance)
    elif kind not in BARS:
        distance = box.w / 2 - (9 if kind == "io" else 0)
        if abs(u - x) >= distance + 14:
            return x + (distance if u > x else -distance), y


def _segments(path):
    return [Box((x + u) / 2, (y + v) / 2, abs(u - x), abs(v - y))
            for (x, y), (u, v) in zip(path, path[1:])]


def _label_positions(segments, w, h):
    for s in segments:
        if s.w:
            for side in (-1, 1):
                yield Box(s.x, s.y + side * (h / 2 + 6), w, h)
        else:
            for side in (1, -1):
                yield Box(s.x + side * (w / 2 + 9), s.y, w, h)


def _route(edge, nodes, boxes, lanes, gutters, obstacles, used):
    a, b, text = edge
    start, end = boxes[a], boxes[b]
    # Each branch gets its own port along a synchronization bar.
    if nodes[a]["kind"] in BARS:
        start = Box(end.x, start.y, 0, start.h)
    if nodes[b]["kind"] in BARS:
        end = Box(start.x, end.y, 0, end.h)
    lines = wrap(text, 152, 13, 600) if text else []
    w = max((width(line, 13, 600) for line in lines), default=0)
    best_score = float("inf")
    best = None
    for path in _paths(start, end, lanes, gutters, a == b):
        first = _port(path[0], path[1], start, nodes[a]["kind"])
        last = _port(path[-1], path[-2], end, nodes[b]["kind"])
        if not first or not last:
            continue
        path[0], path[-1] = first, last
        segments = _segments(path)
        score = sum(s.w + s.h for s in segments) + len(segments) * 38
        # Keep alternative guards on the side of their own branch.
        if nodes[a]["kind"] in BRANCH and start.x != end.x and not segments[0].w:
            score += 100
        if score >= best_score:
            continue
        if any(s.overlaps(o, 9) for i, s in enumerate(segments) for key, o in obstacles.items()
               if not (key == a and i == 0 or key == b and i == len(segments) - 1)):
            continue
        crossings = [(s, t) for s in segments for t in used if s.overlaps(t, 4)]
        if any(bool(s.w) == bool(t.w) for s, t in crossings):
            continue
        score += 180 * len(crossings)
        if score >= best_score:
            continue
        placement = None
        if lines:
            placement = next((p for p in _label_positions(segments, w, 17 * len(lines))
                              if not any(p.overlaps(o, 5) for o in (*obstacles.values(), *used, *segments))), None)
            if not placement:
                continue
        best_score, best = score, (path, placement, lines)
    require(best, f"No clear route for {a} to {b}. Separate branches or adjust grid positions.")
    return best


def _paint_node(canvas, kind, box, lines):
    x, y, w, h = box.x, box.y, box.w, box.h
    left, top = x - w / 2, y - h / 2
    color = INK
    if kind in BARS:
        canvas.rect(left, top, w, h, INK, "none", 2)
    elif kind in {"start", "end"} and not lines:
        if kind == "end":
            canvas.circle(x, y, 13, WHITE, INK, 2)
        canvas.circle(x, y, 8 if kind == "end" else 9, INK, "none")
    elif kind in {"start", "end"}:
        canvas.rect(left, top, w, h, ACCENT if kind == "start" else INK, "none", h / 2)
        color = WHITE
    elif kind in DIAMONDS:
        canvas.polygon([(x, top), (left + w, y), (x, top + h), (left, y)], WARM, WARN)
    elif kind == "io":
        canvas.polygon([(left + 18, top), (left + w, top), (left + w - 18, top + h), (left, top + h)],
                       SOFT, ACCENT)
    else:
        canvas.rect(left, top, w, h, SOFT if kind == "state" else WHITE, ACCENT,
                    0 if kind == "process" else 13)
    for i, line in enumerate(lines):
        canvas.text(x, y + 5 + (i - (len(lines) - 1) / 2) * 19, line, 15, color, 600)


def _arrow(canvas, path, filled):
    canvas.polyline(path, MUTED, 1.7)
    (u, v), (x, y) = path[-2:]
    dx, dy = (x > u) - (x < u), (y > v) - (y < v)
    head = [(x - 9 * dx - 5 * dy, y - 9 * dy + 5 * dx), (x, y),
            (x - 9 * dx + 5 * dy, y - 9 * dy - 5 * dx)]
    if filled:
        canvas.polygon(head, MUTED, MUTED)
    else:
        canvas.polyline(head, MUTED, 1.7)


def draw(doc, canvas):
    nodes, edges = _validate(doc)
    boxes, lines, lanes, gutters = _layout(nodes, edges, doc["type"])
    obstacles = dict(boxes)
    used, routes = [], []
    for edge in edges:
        path, area, captions = _route(edge, nodes, boxes, lanes, gutters, obstacles, used)
        if area:
            obstacles[len(routes)] = area
        routes.append((path, area, captions))
        used.extend(_segments(path))
    bounds = [*obstacles.values(), *used]
    left = min(b.x - b.w / 2 for b in bounds)
    right = max(b.x + b.w / 2 for b in bounds)
    top = min(b.y - b.h / 2 for b in bounds)
    bottom = max(b.y + b.h / 2 for b in bounds)
    w, h = max(450, ceil(right - left) + 8), ceil(bottom - top) + 8
    dx, dy = (w - right - left) / 2, 4 - top
    for path, area, captions in routes:
        _arrow(canvas, [(x + dx, y + dy) for x, y in path], doc["type"] == "flowchart")
        for i, line in enumerate(captions):
            canvas.text(area.x + dx, area.y + dy + 5 + (i - (len(captions) - 1) / 2) * 17,
                        line, 13, ACCENT, 600)
    for key, b in boxes.items():
        _paint_node(canvas, nodes[key]["kind"], Box(b.x + dx, b.y + dy, b.w, b.h), lines[key])
    return w, h
