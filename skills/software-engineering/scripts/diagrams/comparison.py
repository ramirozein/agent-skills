"""An aligned qualitative comparison, optionally ordered along a named dimension."""

from .canvas import ACCENT, INK, LINE, MUTED, PAPER, SOFT, WHITE, fields, label, require, wrap


def draw(doc, canvas):
    fields(doc, {"type", "title", "items", "criteria"}, {"subtitle", "axis"})
    items, criteria = doc["items"], doc["criteria"]
    require(isinstance(items, list) and 2 <= len(items) <= 6, "Compare two to six options")
    require(isinstance(criteria, list) and 1 <= len(criteria) <= 12,
            "Choose one to twelve shared criteria")
    require(len(set(map(label, criteria))) == len(criteria), "Repeated criterion")
    titles, columns = [], []
    for item in items:
        fields(item, {"label", "values"})
        titles.append(label(item["label"]))
        fields(item["values"], set(criteria))
        columns.append([label(item["values"][criterion]) for criterion in criteria])
    require(len(set(titles)) == len(titles), "Repeated option")

    col = 258
    side = 186
    total = side + len(items) * col
    y = 4
    if "axis" in doc:
        axis = wrap(label(doc["axis"]), total - side - 24, 14, 600)
        for line in axis:
            canvas.text(side + 16, y + 14, line, 14, ACCENT, 600, "start")
            y += 20
        canvas.line(side + 16, y + 6, total - 16, y + 6, ACCENT, 2)
        canvas.polyline([(total - 25, y), (total - 16, y + 6), (total - 25, y + 12)], ACCENT, 2)
        y += 24

    for row in range(-1, len(criteria)):
        head = row == -1
        content = titles if head else [column[row] for column in columns]
        size, weight = (17, 700) if head else (15, 400)
        cells = [wrap(text, col - 32, size, weight) for text in content]
        key = [] if head else wrap(criteria[row], side - 28, 14, 600)
        height = max(len(lines) for lines in [key, *cells]) * 22 + 30
        fill = SOFT if head else (PAPER if row % 2 else WHITE)
        canvas.rect(0, y, total, height, fill, "none")
        for i, line in enumerate(key):
            canvas.text(12, y + 31 + i * 22, line, 14, MUTED, 600, "start")
        for j, lines in enumerate(cells):
            x = side + j * col
            for i, line in enumerate(lines):
                canvas.text(x + 16, y + 31 + i * 22, line, size, ACCENT if head else INK, weight, "start")
        y += height
        canvas.line(0, y, total, y, ACCENT if head else LINE, 1.5 if head else 0.6)
    return total, y + 4
