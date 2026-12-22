"""Data exchanged by project readers, detectors and report formatters."""

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True, slots=True)
class Source:
    path: Path
    text: str


@dataclass(frozen=True, slots=True)
class Skipped:
    reason: str


@dataclass(frozen=True, slots=True)
class Lead:
    line: int
    kind: str
    label: str


@dataclass(slots=True)
class Report:
    scanned: int = 0
    skipped: dict[str, int] = field(default_factory=dict)
    findings: list[dict[str, str | int]] = field(default_factory=list)

    def skip(self, reason: str) -> None:
        self.skipped[reason] = self.skipped.get(reason, 0) + 1

    @property
    def incomplete(self) -> bool:
        return bool({"scan limit reached", "unreadable", "changed file"} & self.skipped.keys())
