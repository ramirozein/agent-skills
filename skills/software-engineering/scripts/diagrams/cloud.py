"""Cloud and hybrid architecture diagrams for AWS, Azure and Google Cloud."""

from collections import defaultdict
from itertools import pairwise

from .canvas import (ACCENT, INK, MUTED, PAPER, SOFT, WHITE, fields, identifier,
                     label, require, width, wrap)

PROVIDERS = {"aws": "AWS", "azure": "Azure", "gcp": "Google Cloud"}
GROUPS = {
    "onprem", "external", "provider", "account", "subscription", "resource-group",
    "project", "region", "zone", "network", "subnet",
}
LEAVES = {"client", "service", "store", "gateway"}
SCOPED = {"account": "aws", "subscription": "azure", "resource-group": "azure", "project": "gcp"}
CAPTIONS = {
    "onprem": "On-premises", "external": "External", "account": "Account",
    "subscription": "Subscription", "resource-group": "Resource group", "project": "Project",
    "region": "Region", "zone": "Zone", "network": "Network", "subnet": "Subnet",
    "client": "Client", "service": "Service", "store": "Store", "gateway": "Gateway",
}
EDGE_KINDS = {"traffic", "public", "private"}
PAD, HEADER, GAP, WRAP = 18, 28, 56, 3


def _caption(node):
    if node["kind"] == "provider":
        return PROVIDERS[node["provider"]]
    return CAPTIONS[node["kind"]]


def _leaf_size(node):
    lines = wrap(node["label"], 168, 15, 600)
    extra = wrap(node["service"], 168, 12) if "service" in node else []
    text = max([width(line, 15, 600) for line in lines] +
               [width(line, 12) for line in extra] + [width(_caption(node), 11, 700)])
    return max(156, text + 28), 22 + 18 * len(lines) + (16 * len(extra) if extra else 0) + 16, lines, extra


def _group_header(node):
    title = f'{_caption(node)} · {node["label"]}'
    return max(188, width(title, 13, 700) + 28), wrap(title, 420, 13, 700)


def _place_flow(children, sizes, wrap_row=True):
    rows, row, x, y, row_h, max_w = [], [], 0, 0, 0, 0
    for child in children:
        w, h = sizes[child["id"]][:2]
        if wrap_row and row and (len(row) >= WRAP or x + w > 760):
            rows.append((row, row_h, x - GAP))
            max_w = max(max_w, x - GAP)
            y += row_h + GAP
            row, x, row_h = [], 0, 0
        row.append((child, x, y, w, h))
        x += w + GAP
        row_h = max(row_h, h)
    if row:
        rows.append((row, row_h, x - GAP))
        max_w = max(max_w, x - GAP)
    placed = []
    for items, _, span in rows:
        shift = (max_w - span) / 2
        placed.extend((child, x + shift, y, w, h) for child, x, y, w, h in items)
        y += max(h for *_, h in items) + GAP
    return placed, max_w, y - GAP


def _place_grid(children, sizes):
    cols, rows = defaultdict(int), defaultdict(int)
    for child in children:
        cols[child["col"]] = max(cols[child["col"]], sizes[child["id"]][0])
        rows[child["row"]] = max(rows[child["row"]], sizes[child["id"]][1])
    xs, x = {}, 0
    for col in sorted(cols):
        xs[col] = x
        x += cols[col] + GAP
    ys, y = {}, 0
    for row in sorted(rows):
        ys[row] = y
        y += rows[row] + GAP
    placed = []
    for child in children:
        w, h = sizes[child["id"]][:2]
        placed.append((child, xs[child["col"]] + (cols[child["col"]] - w) / 2,
                       ys[child["row"]] + (rows[child["row"]] - h) / 2, w, h))
    return placed, x - GAP, y - GAP


def _measure(node, wrap_row=True):
    if node["kind"] in LEAVES:
        return _leaf_size(node)
    children = node["children"]
    sizes = {child["id"]: _measure(child) for child in children}
    placed, inner_w, inner_h = (_place_grid(children, sizes) if "row" in children[0]
                                else _place_flow(children, sizes, wrap_row))
    header_w, header = _group_header(node)
    w = max(header_w, inner_w + 2 * PAD)
    h = HEADER + 18 * (len(header) - 1) + inner_h + 2 * PAD
    return w, h, header, placed, sizes


def _layout(node, x, y, measured, boxes, groups):
    w, h = measured[node["id"]][:2]
    if node["kind"] in LEAVES:
        boxes[node["id"]] = (x, y, w, h)
        return
    groups.append((node, (x, y, w, h), measured[node["id"]][2]))
    _, _, header, placed, sizes = measured[node["id"]]
    top = y + HEADER + 18 * (len(header) - 1) + PAD
    inner_w = w - 2 * PAD
    for child, cx, cy, cw, ch in placed:
        _layout(child, x + PAD + cx + (inner_w - _span(placed)) / 2, top + cy, sizes, boxes, groups)


def _span(placed):
    return max(x + w for _, x, _, w, _ in placed) - min(x for _, x, *_ in placed)


def _center(box):
    x, y, w, h = box
    return x + w / 2, y + h / 2


def _port(box, toward):
    x, y, w, h = box
    cx, cy = _center(box)
    tx, ty = toward
    if abs(tx - cx) * h >= abs(ty - cy) * w:
        return (x + w if tx >= cx else x, cy), (1 if tx >= cx else -1, 0)
    return (cx, y + h if ty >= cy else y), (0, 1 if ty >= cy else -1)


def _shift(point, direction, distance):
    return point[0] + direction[0] * distance, point[1] + direction[1] * distance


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


def _hits(path, obstacles, skip):
    boxes = obstacles.values() if isinstance(obstacles, dict) else obstacles
    keys = obstacles if isinstance(obstacles, dict) else range(len(obstacles))
    for (x, y), (u, v) in pairwise(path):
        left, right = min(x, u), max(x, u)
        top, bottom = min(y, v), max(y, v)
        for key, box in zip(keys, boxes):
            if key in skip:
                continue
            bx, by, bw, bh = box
            if left < bx + bw - 1 and right > bx + 1 and top < by + bh - 1 and bottom > by + 1:
                return True
    return False


def _candidates(start, start_dir, end, end_dir, obstacles):
    a, b = _shift(start, start_dir, 18), _shift(end, end_dir, 18)
    yield _compact([start, a, (b[0], a[1]), b, end])
    yield _compact([start, a, (a[0], b[1]), b, end])
    mid_x, mid_y = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
    yield _compact([start, a, (mid_x, a[1]), (mid_x, b[1]), b, end])
    yield _compact([start, a, (a[0], mid_y), (b[0], mid_y), b, end])
    xs = [box[0] - 24 for box in obstacles.values()] + [box[0] + box[2] + 24 for box in obstacles.values()]
    ys = [box[1] - 24 for box in obstacles.values()] + [box[1] + box[3] + 24 for box in obstacles.values()]
    for x in xs:
        yield _compact([start, a, (x, a[1]), (x, b[1]), b, end])
    for y in ys:
        yield _compact([start, a, (a[0], y), (b[0], y), b, end])


def _owners(nodes, parents=None, found=None):
    found = found if found is not None else {}
    parents = parents or ()
    for node in nodes:
        if node["kind"] in LEAVES:
            found[node["id"]] = parents
        else:
            _owners(node["children"], parents + (node["id"],), found)
    return found


def _route(edge, boxes, frames, owners):
    source, target = boxes[edge["from"]], boxes[edge["to"]]
    start, start_dir = _port(source, _center(target))
    end, end_dir = _port(target, _center(source))
    skip = {edge["from"], edge["to"]}
    shared = set(owners[edge["from"]]) | set(owners[edge["to"]])
    foreign = [box for node, box, _ in frames if node["id"] not in shared]
    best, best_cost = None, float("inf")
    fallback, fallback_cost = None, float("inf")
    for path in _candidates(start, start_dir, end, end_dir, boxes):
        if len(path) < 2 or _hits(path, boxes, skip):
            continue
        cost = sum(abs(u - x) + abs(v - y) for (x, y), (u, v) in pairwise(path)) + 24 * len(path)
        if _hits(path, foreign, set()):
            if cost < fallback_cost:
                fallback, fallback_cost = path, cost
            continue
        if cost < best_cost:
            best, best_cost = path, cost
    best = best or fallback
    require(best, f'No clear route between {edge["from"]} and {edge["to"]}. Move a resource or shorten its label.')
    return best


def _label_at(path, text):
    (x, y), (u, v) = max(pairwise(path), key=lambda pair: abs(pair[0][0] - pair[1][0]) + abs(pair[0][1] - pair[1][1]))
    return (x + u) / 2, (y + v) / 2, text


def _paint_group(canvas, node, box, header):
    x, y, w, h = box
    kind = node["kind"]
    fill = SOFT if kind == "provider" else PAPER if kind in {"onprem", "external"} else WHITE
    stroke = ACCENT if kind == "provider" else INK if kind == "onprem" else MUTED
    dash = "7 5" if kind in {"network", "subnet"} else None
    canvas.rect(x, y, w, h, fill, stroke, 0, 2 if kind == "provider" else 1.5, dash)
    for i, line in enumerate(header):
        canvas.text(x + 12, y + 20 + 18 * i, line, 13, stroke, 700, "start")


def _paint_leaf(canvas, node, box, lines, extra):
    x, y, w, h = box
    canvas.rect(x, y, w, h, WHITE, ACCENT, 4)
    canvas.text(x + w / 2, y + 16, _caption(node), 11, ACCENT, 700)
    top = y + 34
    for i, line in enumerate(lines):
        canvas.text(x + w / 2, top + 18 * i, line, 15, INK, 600)
    if extra:
        base = top + 18 * len(lines) + 2
        for i, line in enumerate(extra):
            canvas.text(x + w / 2, base + 16 * i, line, 12, MUTED)


def _paint_edge(canvas, edge, path):
    dash = "6 5" if edge.get("kind", "traffic") == "private" else None
    canvas.polyline(path, MUTED, 1.7, dash)
    (u, v), (x, y) = path[-2:]
    dx, dy = (x > u) - (x < u), (y > v) - (y < v)
    canvas.polyline([(x - 9 * dx - 5 * dy, y - 9 * dy + 5 * dx), (x, y),
                     (x - 9 * dx + 5 * dy, y - 9 * dy - 5 * dx)], MUTED, 1.7)
    if "label" in edge:
        lx, ly, text = _label_at(path, edge["label"])
        tw = width(text, 13) + 8
        canvas.rect(lx - tw / 2, ly - 10, tw, 20, WHITE, "none")
        canvas.text(lx, ly + 4.5, text, 13, MUTED)


def _collect(nodes, parent, provider, depth, seen, leaves, groups):
    require(isinstance(nodes, list) and nodes, "Provide at least one child in each group")
    require(depth <= 7, "Nest groups at most seven levels deep")
    positioned = [("row" in node or "col" in node) for node in nodes]
    require(all(positioned) or not any(positioned), "Place every sibling with row and col, or none of them")
    cells = set()
    for node in nodes:
        require(isinstance(node, dict), "Expected a node object")
        kind = node.get("kind")
        require(kind in GROUPS | LEAVES, "Choose a cloud group or resource kind")
        key = identifier(node.get("id"))
        require(key not in seen, "Duplicate node ID")
        seen.add(key)
        label(node.get("label"))
        if kind in GROUPS:
            optional = {"children", "row", "col"} | ({"provider"} if kind == "provider" else set())
            fields(node, {"id", "label", "kind"}, optional)
            require("children" in node, f"Give group {key} its children")
            if kind == "provider":
                require(node.get("provider") in PROVIDERS, "Choose provider aws, azure or gcp")
                require(provider is None, "A provider group cannot nest inside another provider")
                child_provider = node["provider"]
            else:
                child_provider = provider
            if kind in SCOPED:
                require(provider == SCOPED[kind], f"Place {kind} inside {PROVIDERS[SCOPED[kind]]}")
            if kind in {"onprem", "external"}:
                require(provider is None, f"Keep {kind} outside a cloud provider")
            if kind == "subnet":
                require(parent == "network", "Place a subnet inside a network")
            if kind == "network":
                require(parent != "subnet", "A network cannot sit inside a subnet")
            if kind == "zone":
                require(parent in {None, "provider", "account", "subscription", "resource-group",
                                   "project", "region", "network"},
                        "Place a zone inside a region or network")
            _collect(node["children"], kind, child_provider, depth + 1, seen, leaves, groups)
            groups.append(node)
        else:
            fields(node, {"id", "label", "kind"}, {"service", "provider", "row", "col"})
            if "service" in node:
                label(node["service"])
            if "provider" in node:
                require(node["provider"] in PROVIDERS and node["provider"] == provider,
                        "Match the resource provider to its enclosing cloud")
            leaves[key] = node
        if positioned[0]:
            require(type(node.get("row")) is int and type(node.get("col")) is int
                    and 0 <= node["row"] <= 15 and 0 <= node["col"] <= 15,
                    "Use row and col from 0 to 15")
            cell = node["row"], node["col"]
            require(cell not in cells, "Duplicate grid position")
            cells.add(cell)
        require(len(seen) <= 48, "Use at most 48 groups and resources")


def _edges(edges, leaves):
    require(isinstance(edges, list) and len(edges) <= 48, "Provide at most 48 edges")
    seen = set()
    cleaned = []
    for edge in edges:
        fields(edge, {"from", "to"}, {"label", "kind"})
        a, b = identifier(edge["from"]), identifier(edge["to"])
        require(a in leaves and b in leaves and a != b, "Connect two distinct resources")
        kind = edge.get("kind", "traffic")
        require(kind in EDGE_KINDS, "Choose traffic, public or private")
        if "label" in edge:
            label(edge["label"])
        key = a, b, edge.get("label", ""), kind
        require(key not in seen, "Duplicate relationship. Give parallel paths distinct labels")
        seen.add(key)
        cleaned.append({**edge, "kind": kind})
    return cleaned


def draw(doc, canvas):
    fields(doc, {"type", "title", "nodes", "edges"}, {"subtitle"})
    leaves, groups, seen = {}, [], set()
    _collect(doc["nodes"], None, None, 1, seen, leaves, groups)
    require(any(node["kind"] == "provider" for node in groups), "Include at least one AWS, Azure or Google Cloud provider")
    require(leaves, "Show at least one resource")
    edges = _edges(doc["edges"], leaves)

    root = {"id": "_root", "label": "Architecture", "kind": "external", "children": doc["nodes"]}
    boxes, frames = {}, []
    _layout(root, 0, 0, {"_root": _measure(root, wrap_row=False)}, boxes, frames)
    owners = _owners(doc["nodes"])
    frames = [frame for frame in frames if frame[0]["id"] != "_root"]
    min_x = min([box[0] for box in boxes.values()] + [box[0] for _, box, _ in frames])
    min_y = min([box[1] for box in boxes.values()] + [box[1] for _, box, _ in frames])
    boxes = {key: (x - min_x, y - min_y, w, h) for key, (x, y, w, h) in boxes.items()}
    frames = [(node, (x - min_x, y - min_y, w, h), header) for node, (x, y, w, h), header in frames]

    for node, box, header in frames:
        _paint_group(canvas, node, box, header)
    measured_leaves = {key: _leaf_size(node) for key, node in leaves.items()}
    for key, node in leaves.items():
        _paint_leaf(canvas, node, boxes[key], measured_leaves[key][2], measured_leaves[key][3])
    for edge in edges:
        _paint_edge(canvas, edge, _route(edge, boxes, frames, owners))

    occupied = list(boxes.values()) + [box for _, box, _ in frames]
    width_ = max(x + w for x, y, w, h in occupied) + 4
    height = max(y + h for x, y, w, h in occupied) + 4
    return width_, height
