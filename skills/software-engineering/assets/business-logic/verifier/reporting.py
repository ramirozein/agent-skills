"""Publish a machine-readable record and a reviewable summary within the workspace."""

import json
from pathlib import Path
from tempfile import NamedTemporaryFile


def write_artifact(folder: Path, filename: str, content: str):
    if folder.is_symlink() or (folder / filename).is_symlink():
        raise ValueError("Refusing a linked output path")
    folder.mkdir(exist_ok=True)
    stream = NamedTemporaryFile("w", encoding="utf-8", dir=folder, delete=False)
    temp = Path(stream.name)
    try:
        with stream:
            stream.write(content)
        temp.replace(folder / filename)
    finally:
        temp.unlink(missing_ok=True)


def counterexample(case):
    index = case["failed_step"]
    step = case["steps"][index - 1]
    actual = step["observed"]
    prefix = " → ".join(case["actions"][:index])
    lines = [
        f'### {case["id"]} — {case["process"]}, step {index}', "",
        f'Attempt `{prefix}` for `{case["entity"]}` from `{json.dumps(case["initial"])}`.', "",
        *["- " + failure for failure in step["violations"]], "",
        f'Before `{json.dumps(step["before"])}`', "",
        "| Observation | Expected | Actual |", "| --- | --- | --- |",
        f'| Decision | `{step["decision"]}` | `{actual.get("decision", "missing")}` |',
    ]
    for key, value in step["after"].items():
        observed = json.dumps(actual["after"][key]) if "after" in actual else "missing"
        lines.append(f'| {key} | `{json.dumps(value)}` | `{observed}` |')
    lines.extend(["", "Derivation of the expected outcome", ""])
    if "transition" in step:
        lines.append("    model.pl — " + step["transition"])
    for proof in step["proof"].values():
        lines.extend("    " + fact for fact in proof)
    return lines + [""]


def markdown(report):
    coverage = report["coverage"]
    lines = [
        f'# Business verification — {report["status"]}', "",
        f'Model **{report["model"]}** · Software **{report["software"]}**', "",
        f'{coverage["modeled"]} of {coverage["expected"]} traces fully modeled. '
        f'{coverage["verified"]} traces matched the application. '
        f'{coverage["violation"]} traces showed a violation. '
        f'{coverage["inconclusive"]} application traces were inconclusive.', "",
        "Results cover only the listed initial choices and sequence bounds. "
        "See [the JSON record](report.json) for every case, derivation and usable observation.", "",
        f'Reproduce from the project root with `python3 -I -S business-logic/verify.py {report["mode"]}`.', "",
        "## Scope", "",
    ]
    for name, scope in report["scope"].items():
        lines.append(f'- `{name}` — {scope["expected"]} traces through {scope["depth"]} attempts '
                     f'for `{scope["entity"]}` with `{", ".join(scope["actions"])}`')
    lines.extend(["", "## Policies", "", "| ID | Modeled steps | Matched steps | Failing traces involving this policy |",
                  "| --- | ---: | ---: | ---: |"])
    for key, policy in report["policies"].items():
        lines.append(f'| {key} | {policy["modeled_steps"]} | {policy["matched_steps"]} | '
                     f'{len(policy["counterexample_cases"])} |')
    if report["issues"]:
        lines.extend(["", "## Gaps and model conflicts", ""])
        for issue in report["issues"]:
            lines.append("    " + json.dumps(issue))
    failures = [case for case in report["cases"] if case["status"] == "violation"]
    if failures:
        lines.extend(["", "## Counterexamples", ""])
        for case in sorted(failures, key=lambda c: c["failed_step"]):
            lines.extend(counterexample(case))
    return "\n".join(lines) + "\n"


def publish(root, report):
    folder = root / "reports"
    write_artifact(folder, "report.json", json.dumps(report, indent=2, allow_nan=False) + "\n")
    write_artifact(folder, "report.md", markdown(report))
