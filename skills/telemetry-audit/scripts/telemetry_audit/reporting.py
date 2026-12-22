"""Render audit results without including source text."""

import json

from .models import Report


def as_dict(report: Report) -> dict:
    return {"scanned": report.scanned, "skipped": report.skipped, "findings": report.findings}


def as_json(report: Report) -> str:
    return json.dumps(as_dict(report), indent=2)


def as_text(report: Report) -> str:
    lines = [f"Static leads only. Files scanned: {report.scanned}. Skipped: {report.skipped}"]
    for hit in report.findings:
        location = f'{json.dumps(hit["path"])}:{hit["line"]}'
        hint = f" | {hit['opt_out']}" if "opt_out" in hit else ""
        lines.append(f"{location} [{hit['context']}] {hit['kind']} | {hit['label']}{hint}")
    if not report.findings:
        lines.append("No matching signals in inspected files. Runtime behavior is unknown.")
    return "\n".join(lines)
