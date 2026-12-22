"""Combine sources and interchangeable detectors into a bounded report."""

from collections.abc import Callable, Iterable, Iterator, Mapping

from .models import Lead, Report, Skipped, Source
from .paths import context

Detector = Callable[[Source], Iterable[Lead]]
MAX_RESULTS = 3000


def _unique_leads(source: Source, detectors: tuple[Detector, ...]) -> Iterator[Lead]:
    """Keep the first occurrence per category and label within each file."""
    seen = set()
    for detect in detectors:
        for lead in detect(source):
            key = (lead.kind, lead.label)
            if key not in seen:
                seen.add(key)
                yield lead


def _resolve_do_not_track(report: Report, max_results: int) -> Report:
    """Use only observed tool leads, regardless of file order. Never rescan sources."""
    if not any(hit["label"] == "DO_NOT_TRACK" for hit in report.findings):
        return report
    tools = {hit["label"] for hit in report.findings if hit["kind"] == "tool"}
    supported = [tool for tool in ("turbo", "skills") if tool in tools]
    resolved = []
    seen = set()
    for hit in report.findings:
        if hit["label"] != "DO_NOT_TRACK":
            candidates = [hit]
        elif supported:
            candidates = [
                dict(hit, kind="opt-out literal", label=tool, opt_out="DO_NOT_TRACK=1")
                for tool in supported
            ]
        else:
            candidates = [dict(hit, label="collection preference")]
        for item in candidates:
            key = (item["path"], item["kind"], item["label"])
            if key in seen:
                continue
            seen.add(key)
            resolved.append(item)
            if len(resolved) >= max_results:
                report.skipped.setdefault("scan limit reached", 1)
                report.findings = resolved
                return report
    report.findings = resolved
    return report


def collect(
    sources: Iterable[Source | Skipped],
    detectors: tuple[Detector, ...],
    controls: Mapping[str, tuple[str, str]],
    *,
    max_results: int = MAX_RESULTS,
) -> Report:
    if max_results < 1:
        raise ValueError("max_results must be positive")
    report = Report()
    for source in sources:
        if isinstance(source, Skipped):
            report.skip(source.reason)
            continue
        report.scanned += 1
        location = source.path.as_posix()
        category = context(source.path)
        for lead in _unique_leads(source, detectors):
            finding: dict[str, str | int] = {
                "path": location,
                "line": lead.line,
                "context": category,
                "kind": lead.kind,
                "label": lead.label,
            }
            if lead.label in controls:
                finding["opt_out"] = "=".join(controls[lead.label])
            report.findings.append(finding)
            if len(report.findings) >= max_results:
                report.skip("scan limit reached")
                return _resolve_do_not_track(report, max_results)
    return _resolve_do_not_track(report, max_results)
