"""Show confirmed responsibilities and value-producing activities without guessing owners."""

from .canvas import ACCENT, INK, LINE, MUTED, PAPER, SOFT, WARM, WARN, WHITE, fields, identifier, label, require, wrap


def _lines(canvas, x, center, lines, weight=400, color=INK, size=15):
    for i, text in enumerate(lines):
        canvas.text(x, center + 5 + (i - (len(lines) - 1) / 2) * 20, text, size, color, weight)


def _raci(doc, canvas):
    fields(doc, {"type", "title", "roles", "activities"}, {"subtitle"})
    roles, tasks = doc["roles"], doc["activities"]
    require(isinstance(roles, list) and 1 <= len(roles) <= 20, "Use 1..20 roles")
    require(isinstance(tasks, list) and 1 <= len(tasks) <= 80, "Use 1..80 activities")
    headers = {}
    for role in roles:
        fields(role, {"id", "label"})
        key = identifier(role["id"])
        require(key not in headers, "Repeated role ID")
        headers[key] = wrap(label(role["label"]), 138, 14, 600)
    col, side = 160, 264
    total, y = side + len(roles) * col, 2
    height = max(map(len, headers.values())) * 20 + 28
    canvas.rect(0, y, total, height, INK, "none")
    _lines(canvas, side / 2, y + height / 2, [canvas.display.get("activity", "Activity")], 600, WHITE, 14)
    for i, lines in enumerate(headers.values()):
        _lines(canvas, side + col * (i + .5), y + height / 2, lines, 600, WHITE, 14)
    y += height
    seen = set()
    for index, task in enumerate(tasks):
        fields(task, {"label", "assignments"})
        name, entries = label(task["label"]), task["assignments"]
        require(name not in seen, "Repeated activity label")
        seen.add(name)
        fields(entries, set(), set(headers))
        codes = [entries.get(key, "?") for key in headers]
        require(all(c in ("R", "A", "C", "I", "AR", "-", "?") for c in codes),
                "Use R, A, C, I, AR, - or ?")
        require(sum("A" in code for code in codes) <= 1, "Resolve multiple accountable roles")
        require("?" in codes or (any("A" in c for c in codes) and any("R" in c for c in codes)),
                "A complete RACI row needs an accountable and a responsible role")
        lines = wrap(name, side - 36, 15, 600)
        height = max(62, len(lines) * 20 + 24)
        canvas.rect(0, y, total, height, PAPER if index % 2 else WHITE, "none")
        _lines(canvas, side / 2, y + height / 2, lines, 600)
        for i, code in enumerate(codes):
            color, fill = (WARN, WARM) if code == "?" else (ACCENT, SOFT) if code in ("A", "R", "AR") else (MUTED, WHITE)
            x, center = side + col * (i + .5), y + height / 2
            if code != "-":
                canvas.rect(x - 21, center - 15, 42, 30, fill, "none", 6)
            _lines(canvas, x, center, [code], 700, color)
        y += height
        canvas.line(0, y, total, y, LINE, .7)
    key = "R Responsible  ·  A Accountable  ·  C Consulted  ·  I Informed  ·  ? Unknown  ·  - No assignment"
    legend = wrap(canvas.display.get("legend", key), total - 24, 13)
    for i, text in enumerate(legend):
        canvas.text(10, y + 28 + 20 * i, text, 13, MUTED, 400, "start")
    return total, y + 20 * len(legend) + 18


def _chain(doc, canvas):
    fields(doc, {"type", "title", "stages", "outcome"}, {"subtitle", "support"})
    stages, support = doc["stages"], doc.get("support", [])
    require(isinstance(stages, list) and 1 <= len(stages) <= 10, "Use 1..10 primary activities")
    require(isinstance(support, list) and len(support) <= 8, "Use up to eight supporting activities")
    step = 232 if len(stages) > 1 else 450
    total, y = len(stages) * step + 22, 3
    for item in support:
        lines = wrap(label(item), total - 48)
        height = 20 * len(lines) + 24
        canvas.rect(1, y, total - 2, height, PAPER, LINE, 4, 1)
        _lines(canvas, total / 2, y + height / 2, lines, 400, MUTED)
        y += height + 8
    y += 12 if support else 0
    body = []
    for stage in stages:
        fields(stage, {"label"}, {"output"})
        title = wrap(label(stage["label"]), step - 64, 16, 700)
        output = wrap(label(stage["output"]), step - 64, 14) if "output" in stage else []
        body.append((title, output))
    height = 64 + 20 * max(len(a) + len(b) for a, b in body)
    for i, (title, output) in enumerate(body):
        x = 2 + i * step
        canvas.polygon([(x, y), (x + step - 10, y), (x + step + 10, y + height / 2),
                        (x + step - 10, y + height), (x, y + height), (x + 20, y + height / 2)], SOFT, ACCENT)
        center = x + step / 2 + 4
        _lines(canvas, center, y + height / 2 - (10 * len(output) + 6 if output else 0), title, 700, ACCENT, 16)
        _lines(canvas, center, y + height / 2 + 10 * len(title) + 6, output, 400, INK, 14)
    y += height + 18
    lines = wrap(label(doc["outcome"]), total - 48, 16, 600)
    height = 20 * len(lines) + 30
    canvas.rect(1, y, total - 2, height, INK, "none", 4)
    _lines(canvas, total / 2, y + height / 2, lines, 600, WHITE, 16)
    return total, y + height + 3


def draw(doc, canvas):
    return _raci(doc, canvas) if doc["type"] == "raci" else _chain(doc, canvas)
