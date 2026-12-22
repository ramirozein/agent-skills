"""UML interactions with ordered messages and guarded combined fragments."""

from collections import Counter
from dataclasses import dataclass

from .canvas import (ACCENT, INK, LINE, MUTED, SOFT, WARM, WARN, WHITE,
                     fields, identifier, label, require, width, wrap)

FRAGMENTS = ("alt", "opt", "loop")


@dataclass
class _Frame:
    kind: str
    start: int
    incoming: Counter
    common: Counter | None = None


def _validate(doc):
    fields(doc, {"type", "title", "participants", "events"}, {"subtitle"})
    people, events = doc["participants"], doc["events"]
    require(isinstance(people, list) and 1 <= len(people) <= 12, "Expected 1–12 participants")
    require(isinstance(events, list) and 1 <= len(events) <= 128, "Expected 1–128 events")
    ids = []
    for person in people:
        fields(person, {"id", "label"}, {"kind"})
        name = identifier(person["id"])
        require(name not in ids, "Duplicate participant ID")
        ids.append(name)
        label(person["label"])
        require(person.get("kind", "participant") in ("actor", "participant"), "Invalid participant kind")

    frames = []
    pending = Counter()
    messages = 0
    for event in events:
        require(isinstance(event, dict), "Expected a sequence event")
        if "fragment" in event:
            fields(event, {"fragment", "guard"})
            require(event["fragment"] in FRAGMENTS and len(frames) < 6, "Invalid or too deeply nested fragment")
            label(event["guard"])
            frames.append(_Frame(event["fragment"], messages, pending.copy()))
        elif "else" in event or "end" in event:
            require(frames and messages > frames[-1].start, "Missing fragment or empty operand")
            frame = frames[-1]
            if "else" in event:
                fields(event, {"else"})
                label(event["else"])
                require(frame.kind == "alt", "Only alt supports else")
                frame.common = pending if frame.common is None else frame.common & pending
                frame.start = messages
                pending = frame.incoming.copy()
            else:
                fields(event, {"end"})
                require(event["end"] is True, "Close a fragment with end set to true")
                require(frame.kind != "alt" or frame.common is not None, "Use opt for a single branch")
                # A later reply needs a pending call on every path, including a skipped loop.
                pending &= frame.incoming if frame.common is None else frame.common
                frames.pop()
        elif "note" in event:
            fields(event, {"note", "over"})
            label(event["note"])
            over = event["over"]
            require(isinstance(over, list) and 1 <= len(over) <= 2 and
                    all(identifier(key) in ids for key in over) and len(set(over)) == len(over),
                    "Note needs one or two distinct, known participant IDs")
        else:
            fields(event, {"from", "to", "label"}, {"kind"})
            label(event["label"])
            sender, receiver = identifier(event["from"]), identifier(event["to"])
            require(sender in ids and receiver in ids, "Unknown message participant")
            kind = event.get("kind", "sync")
            require(kind in ("sync", "async", "return"), "Invalid message kind")
            if kind == "sync":
                pending[sender, receiver] += 1
            elif kind == "return":
                require(pending[receiver, sender] > 0, "Return needs a prior synchronous call")
                pending[receiver, sender] -= 1
            messages += 1
    require(messages and not frames, "Expected messages and balanced fragments")


def _headers(canvas, people, centers, pitch):
    headings = [wrap(p["label"], pitch - 64, 15, 600) for p in people]
    actors = [p.get("kind") == "actor" for p in people]
    bottom = max((59 if actor else 30) + 20 * len(lines) for actor, lines in zip(actors, headings))
    height = max(26 + 20 * len(lines) for lines in headings)
    for x, actor, lines in zip(centers.values(), actors, headings):
        if actor:
            top = bottom - 20 * len(lines) - 55
            canvas.circle(x, top + 8, 7, SOFT, ACCENT, 2)
            canvas.line(x, top + 15, x, top + 32, ACCENT, 2)
            canvas.line(x - 15, top + 22, x + 15, top + 22, ACCENT, 2)
            canvas.polyline([(x - 12, top + 45), (x, top + 32), (x + 12, top + 45)], ACCENT, 2)
            first = top + 66
        else:
            canvas.rect(x - pitch // 2 + 20, bottom - height, pitch - 40, height, SOFT, ACCENT, r=3)
            first = bottom - height // 2 + 5 - 10 * (len(lines) - 1)
        for i, text in enumerate(lines):
            canvas.text(x, first + i * 20, text, weight=600)
    return bottom


def _message(canvas, event, centers, pitch, y, margin):
    x, target = centers[event["from"]], centers[event["to"]]
    kind = event.get("kind", "sync")
    color = MUTED if kind == "return" else ACCENT
    dash = "6 5" if kind == "return" else None
    if x == target:
        side = -1 if x == max(centers.values()) and len(centers) > 1 else 1
        span = pitch if len(centers) > 1 else pitch // 2 - margin
        mid = x + side * span // 2
    else:
        span, mid = abs(target - x), (target + x) // 2
    lines = wrap(event["label"], min(span - 32, 480))
    for i, text in enumerate(lines):
        baseline = y + 17 + 20 * i
        if canvas:
            w = width(text) + 12
            canvas.rect(mid - w / 2, baseline - 16, w, 20, WHITE, "none")
            canvas.text(mid, baseline, text, fill=MUTED if kind == "return" else INK)
    y += 26 + 20 * (len(lines) - 1)
    points = [(x, y)]
    if x == target:
        turn = x + side * 46
        y += 24
        points.extend([(turn, y - 24), (turn, y)])
    if canvas:
        base = target + (10 if points[-1][0] > target else -10)
        canvas.polyline(points + [(target, y)], color, 1.8, dash)
        head = [(base, y - 5), (target, y), (base, y + 5)]
        if kind == "sync":
            canvas.polygon(head, color, color)
        else:
            canvas.polyline(head, color, 1.8)
    return y + 18


def _events(canvas, events, centers, pitch, total, y):
    frames = []
    for event in events:
        margin = 4 + 11 * len(frames)
        if "from" in event:
            y = _message(canvas, event, centers, pitch, y, margin)
        elif "note" in event:
            xs = [centers[key] for key in event["over"]]
            mid = (max(xs) + min(xs)) // 2
            w = min(600, max(xs) - min(xs) + pitch - 2 * margin - 24)
            lines = wrap(event["note"], w - 42, 14)
            h = 22 + 19 * len(lines)
            if canvas:
                a, b = mid - w // 2, mid + w // 2
                canvas.polygon([(a, y), (b - 13, y), (b, y + 13), (b, y + h), (a, y + h)], WARM, WARN)
                canvas.polyline([(b - 13, y), (b - 13, y + 13), (b, y + 13)], WARN)
                for i, text in enumerate(lines):
                    canvas.text(mid, y + 25 + i * 19, text, 14)
            y += h + 14
        elif "end" in event:
            x, top = frames.pop()
            if canvas:
                canvas.rect(x, top, total - 2 * x, y - top, "none", MUTED)
            y += 15
        else:
            if "fragment" in event:
                x = margin
                frames.append((x, y))
                if canvas:
                    canvas.polygon([(x, y), (x + 64, y), (x + 64, y + 15),
                                    (x + 52, y + 27), (x, y + 27)], SOFT, MUTED)
                    canvas.text(x + 30, y + 19, event["fragment"], 14, ACCENT, 600)
            else:
                x, _ = frames[-1]
                if canvas:
                    canvas.line(x, y, total - x, y, MUTED, dash="6 5")
            guard = "[" + event.get("guard", event.get("else")) + "]"
            lines = wrap(guard, total - 2 * x - 96, 14, 600)
            if canvas:
                for i, text in enumerate(lines):
                    top = y + 5 + i * 19
                    canvas.rect(x + 74, top, width(text, 14, 600) + 10, 19, WHITE, "none")
                    canvas.text(x + 79, top + 14, text, 14, MUTED, 600, "start")
            y += 18 + len(lines) * 19
    return y


def draw(doc, canvas):
    _validate(doc)
    people = doc["participants"]
    pitch = 450 if len(people) == 1 else 244
    total = len(people) * pitch
    centers = {p["id"]: i * pitch + pitch // 2 for i, p in enumerate(people)}
    top = _headers(canvas, people, centers, pitch)
    # Measure first so the lifelines remain behind messages, notes and guards.
    args = doc["events"], centers, pitch, total, top + 18
    bottom = _events(None, *args)
    for x in centers.values():
        canvas.line(x, top, x, bottom, LINE, dash="6 5")
    _events(canvas, *args)
    return total, bottom + 4
