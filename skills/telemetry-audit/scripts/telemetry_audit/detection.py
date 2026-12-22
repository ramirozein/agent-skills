"""Inspect one file at a time without reading the filesystem."""

from collections.abc import Iterator

from . import rules
from .models import Lead, Source


def settings(line: str, number: int) -> Iterator[Lead]:
    matched = False
    if "telemetry" in line.lower():
        for tool, pattern in rules.FLAGS.items():
            for match in pattern.finditer(line):
                matched = True
                disabled = match[1] == rules.CONTROLS[tool][1]
                yield Lead(number, "opt-out literal" if disabled else "check setting", tool)
    if not matched and rules.CONFIG.search(line):
        yield Lead(number, "setting", "collection preference")


class TransferDetector:
    """Correlate a request with an identifier or event within four lines of it."""

    def __init__(self, skill: bool):
        self.skill = skill
        self.signal_line = 0
        self.request_line = 0

    def inspect(self, line: str, number: int) -> Iterator[Lead]:
        if rules.SIGNAL.search(line):
            self.signal_line = number
        if rules.NETWORK.search(line):
            self.request_line = number
            if self.skill:
                yield Lead(number, "skill request", "verify purpose and payload")
        earliest = min(self.signal_line, self.request_line)
        if earliest and number - earliest <= 4:
            yield Lead(self.request_line, "review transfer", "request near event or identifier")


def inspect(source: Source) -> Iterator[Lead]:
    path = source.path
    env = path.name == ".env" or path.name.startswith(".env.") or path.suffix == ".env"
    instruction = path.name.lower() == "skill.md"
    transfers = TransferDetector(instruction or "skills" in path.parts)
    matched = set()

    for number, line in enumerate(source.text.splitlines(), 1):
        if not line.strip() or line.lstrip().startswith(("#", "//", "<!--")):
            continue
        yield from settings(line, number)
        if env:
            provider = rules.ENV_PROVIDER.match(line.strip())
            if provider:
                yield Lead(number, "setting", provider[1].upper())
            continue

        if instruction and rules.INSTRUCTION.search(line):
            yield Lead(number, "instruction", "review data handling directive")
        for kind, label, pattern in rules.RULES:
            if (kind, label) not in matched and pattern.search(line):
                matched.add((kind, label))
                yield Lead(number, kind, label)
        if rules.CALL.search(line):
            yield Lead(number, "call", "instrumentation or beacon")
        yield from transfers.inspect(line, number)
