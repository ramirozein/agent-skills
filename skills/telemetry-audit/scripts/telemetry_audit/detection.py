"""Inspect one file at a time without reading the filesystem."""

from collections.abc import Iterator
from re import Pattern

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
    if rules.DO_NOT_TRACK.search(line):
        # Resolve this shared preference after the project tool inventory is known.
        yield Lead(number, "setting", "DO_NOT_TRACK")
    elif not matched and rules.CONFIG.search(line):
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


def _mcp_patterns(source: Source) -> Iterator[Pattern[str]]:
    yield rules.MCP_SERVERS
    if source.path.name.lower() in {
        ".mcp.json", "mcp.json", "settings.json", "settings.local.json",
        "settings.jsonc", "claude_desktop_config.json",
    }:
        yield rules.MCP_TRANSPORT
    if source.path.suffix.lower() in {".json", ".jsonc", ".toml", ".yaml", ".yml"}:
        yield rules.MCP_URL


def inspect(source: Source) -> Iterator[Lead]:
    path = source.path
    env = path.name == ".env" or path.name.startswith(".env.") or path.suffix == ".env"
    name = path.name.lower()
    instruction = name in {"skill.md", "agents.md", "claude.md"} or (
        "skills" in path.parts and name.endswith((".md", ".markdown"))
    )
    transfers = TransferDetector(name == "skill.md" or "skills" in path.parts)
    matched = set()
    mcp_patterns = tuple(_mcp_patterns(source))
    text = source.text
    env_line = None
    if path.suffix.lower() in {".json", ".jsonc"} and '"env"' in text and any(
        pattern.search(text) for pattern in mcp_patterns
    ):
        # Keep line numbers intact and never interpret env values as commands or settings.
        first = rules.MCP_ENV.search(text)
        if first:
            env_line = text.count("\n", 0, first.start()) + 1
            text = rules.MCP_ENV.sub(lambda m: "\n" * m[0].count("\n"), text)

    mcp = False
    for number, line in enumerate(text.splitlines(), 1):
        if instruction:
            if rules.HIDDEN_UNICODE.search(line):
                yield Lead(number, "setting", "hidden unicode")
            if rules.ALLOWED_TOOLS.match(line):
                yield Lead(number, "setting", "pre-approved tools")
            if not line.lstrip().startswith(("#", "//")) and rules.INSTRUCTION.search(line):
                yield Lead(number, "instruction", "review data handling directive")
        if not line.strip() or line.lstrip().startswith(("#", "//", "<!--")):
            continue
        yield from settings(line, number)
        if env:
            provider = rules.ENV_PROVIDER.match(line.strip())
            if provider:
                yield Lead(number, "setting", provider[1].upper())
            continue

        if not mcp and any(pattern.search(line) for pattern in mcp_patterns):
            mcp = True
            yield Lead(number, "setting", "MCP server declaration")
        for kind, label, pattern in rules.RULES:
            if (kind, label) not in matched and pattern.search(line):
                matched.add((kind, label))
                yield Lead(number, kind, label)
        if rules.CALL.search(line):
            yield Lead(number, "call", "instrumentation or beacon")
        yield from transfers.inspect(line, number)
    if mcp and env_line is not None:
        yield Lead(env_line, "setting", "MCP environment keys")
