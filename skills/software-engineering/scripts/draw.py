"""Render a reviewed JSON diagram source to a self-contained SVG."""

import argparse
import json
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile

sys.dont_write_bytecode = True
sys.path.append(str(Path(__file__).resolve().parent))
try:
    from diagrams import architecture, business, cloud, comparison, flow, relations, sequence
    from diagrams.canvas import Canvas, fields, label, require, width
finally:
    sys.path.pop()

RENDERERS = {
    "activity": flow, "state": flow, "flowchart": flow, "sequence": sequence,
    "class": relations, "erd": relations, "comparison": comparison,
    "component": architecture, "deployment": architecture, "use-case": architecture,
    "value-chain": business, "raci": business, "cloud": cloud,
}


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "Duplicate JSON key")
    return obj


def render(doc):
    require(isinstance(doc, dict), "Expected one diagram object")
    kind = label(doc.get("type"))
    require(kind in RENDERERS, "Expected a diagram type from " + ", ".join(RENDERERS))
    label(doc.get("title"))
    if "subtitle" in doc:
        label(doc["subtitle"])
    doc = doc.copy()
    display = doc.pop("display", {})
    fields(display, set(), {"caption", "activity", "legend"} if kind == "raci" else {"caption"})
    for key, text in display.items():
        label(text)
        if key == "caption":
            require(width(text, 12, 700) < 410, "Shorten the notation caption")
        if key == "activity":
            require(width(text, 14, 600) < 240, "Shorten the activity column heading")
    canvas = Canvas(display)
    size = RENDERERS[kind].draw(doc, canvas)
    return canvas.svg(doc, *size)


def draw(source, target, replace=False):
    require(source.is_file() and not source.is_symlink() and source.suffix == ".json",
            "Choose a regular .json source file")
    require(target.suffix == ".svg" and not target.is_symlink(), "Choose a local .svg destination")
    with source.open("rb") as stream:
        data = stream.read(1024 * 1024 + 1)
    require(len(data) <= 1024 * 1024, "Diagram source exceeds 1 MiB")
    svg = render(json.loads(data.decode("utf-8"), object_pairs_hook=unique))
    if not replace:
        with target.open("x", encoding="utf-8") as stream:
            stream.write(svg)
        return

    # Keep the previous view intact if validation or writing fails.
    stream = NamedTemporaryFile("w", encoding="utf-8", dir=target.parent, delete=False)
    temp = Path(stream.name)
    try:
        with stream:
            stream.write(svg)
        temp.replace(target)
    finally:
        temp.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("-o", "--output", type=Path, help="Default is the source name with .svg")
    parser.add_argument("--replace", action="store_true", help="Regenerate a previously reviewed SVG")
    args = parser.parse_args()
    target = args.output or args.source.with_suffix(".svg")
    try:
        draw(args.source, target, args.replace)
    except (ValueError, OSError, RecursionError) as error:
        parser.error(str(error))
    print(target)


if __name__ == "__main__":
    main()
