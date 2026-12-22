"""Local, read-only triage of optional telemetry. Python 3.10+, standard library."""

import argparse
from pathlib import Path
import sys

# Isolated mode omits the script directory. Load only the trusted sibling package.
SCRIPTS = Path(__file__).resolve().parent
_previous_bytecode = sys.dont_write_bytecode
sys.dont_write_bytecode = True
sys.path.append(str(SCRIPTS))
try:
    from telemetry_audit.detection import inspect
    from telemetry_audit.files import project_files
    from telemetry_audit.models import Report
    from telemetry_audit.reporting import as_dict, as_json, as_text
    from telemetry_audit.rules import CONTROLS
    from telemetry_audit.scanner import collect
finally:
    sys.path.pop()
    sys.dont_write_bytecode = _previous_bytecode

# Skip only loaded scanner modules, including when auditing this collection.
SCANNER_FILES = frozenset(
    [Path(__file__).resolve()] + [
        Path(module.__file__).resolve()
        for name, module in sys.modules.copy().items()
        if name == "telemetry_audit" or name.startswith("telemetry_audit.")
    ]
)


def run(root: Path, include_deps: bool = False) -> Report:
    sources = project_files(root, include_deps, exclude=SCANNER_FILES)
    return collect(sources, (inspect,), CONTROLS)


def scan(root: Path, include_deps: bool = False) -> dict:
    """Keep the original dictionary interface for Python callers."""
    return as_dict(run(root, include_deps))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", nargs="?", type=Path, default=Path.cwd())
    parser.add_argument("--include-deps", action="store_true", help="Also inspect installed dependency trees")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable leads")
    parser.add_argument("--env", nargs="+", choices=CONTROLS, help="Only print selected opt-outs as KEY=VALUE")
    args = parser.parse_args()
    if args.env:
        for tool in dict.fromkeys(args.env):
            print("=".join(CONTROLS[tool]))
        return 0
    try:
        report = run(args.root, args.include_deps)
    except (OSError, ValueError):
        print("Cannot open project. Give a readable directory without symlinks.", file=sys.stderr)
        return 2
    render = as_json if args.json else as_text
    print(render(report))
    return 2 if report.incomplete else 0


if __name__ == "__main__":
    sys.exit(main())
