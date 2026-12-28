"""Verify a finite business model or compare its predictions with local application runs."""

import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
# Keep the standard library ahead of project files, including in isolated mode.
sys.path.append(str(ROOT))
try:
    from verifier.run import verify
    from verifier.reporting import publish
finally:
    sys.path.pop()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("model", "check"),
                        help="check also executes the project's reviewed adapters/run.py")
    args = parser.parse_args()
    report = verify(ROOT, args.mode)
    try:
        publish(ROOT, report)
    except (OSError, ValueError) as error:
        print(f"Report incomplete: {error}", file=sys.stderr)
        return 1 if report["status"] == "violation" else 2
    coverage = report["coverage"]
    print(f'Model {report["model"]} · Software {report["software"]}')
    print(f'Traces: {coverage["expected"]} expected, {coverage["modeled"]} modeled, '
          f'{coverage["verified"]} matched, {coverage["violation"]} with violations.')
    for issue in report["issues"][:5]:
        print(ascii(issue), file=sys.stderr)
    print("See business-logic/reports/report.md and report.json")
    return {"verified": 0, "violation": 1, "inconclusive": 2}[report["status"]]


if __name__ == "__main__":
    sys.exit(main())
