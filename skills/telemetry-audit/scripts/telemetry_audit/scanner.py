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
                return report
    return report
