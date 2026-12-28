"""Compare reviewed local Python predictions with independent application observations."""

import argparse
from collections import Counter
from copy import deepcopy
import json
import math
from pathlib import Path
import runpy
import sys
from tempfile import NamedTemporaryFile

ROOT = Path(__file__).absolute().parent


class Gap(Exception):
    """A missing or ambiguous part of the evidence."""


def require(condition, message):
    if not condition:
        raise Gap(message)


def name(value):
    return type(value) is str and value.isprintable() and value.strip()


def scalar(value):
    return type(value) in (str, int, bool) or type(value) is float and math.isfinite(value)


def same(a, b):
    return type(a) is type(b) and a == b


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "Duplicate JSON key")
    return result


def validate_inputs(value):
    if isinstance(value, dict):
        for item in value.values():
            validate_inputs(item)
    elif isinstance(value, list):
        for item in value:
            validate_inputs(item)
    else:
        require(scalar(value), "Missing or nonfinite input")


def local(relative):
    path = ROOT / relative
    require(not path.parent.is_symlink() and not path.is_symlink() and path.is_file(),
            f"Expected a regular local {relative} without symlinks")
    return path


def load_config():
    config = json.loads(local("scenarios.json").read_text(encoding="utf-8"), object_pairs_hook=unique)
    require(isinstance(config, dict) and config.keys() == {"policies", "pending", "cases"},
            "Specify policies, pending and cases")
    policies = config["policies"]
    require(isinstance(policies, dict) and policies and all(name(k) and name(v) for k, v in policies.items()),
            "Supply policy IDs and statements")
    require(isinstance(config["pending"], list) and all(map(name, config["pending"])),
            "Supply a list of pending questions")
    require(isinstance(config["cases"], list) and config["cases"], "At least one case is required")
    return config


def callback(relative, function):
    # These are project-authored programs. Review them before running this verifier.
    path = local(relative)
    try:
        action = runpy.run_path(str(path)).get(function)
    except (Exception, SystemExit) as exc:
        raise Gap(f"Could not load {relative} ({type(exc).__name__})") from None
    require(callable(action), f"Missing {function}(inputs) in {relative}")

    def invoke(inputs):
        try:
            return action(deepcopy(inputs))
        except (Exception, SystemExit) as exc:
            raise Gap(f"{function} failed ({type(exc).__name__})") from None

    return invoke


def predictions(case, counts, policies, predict):
    require(isinstance(case, dict) and case.keys() == {"id", "inputs", "policies"}, "Invalid case fields")
    require(name(case["id"]) and counts[case["id"]] == 1, "Missing or duplicate case ID")
    ids = case["policies"]
    require(isinstance(ids, list) and ids and all(name(k) and k in policies for k in ids)
            and len(ids) == len(set(ids)), "Expected distinct declared policies")
    require(isinstance(case["inputs"], dict), "Expected an input object")
    validate_inputs(case["inputs"])
    expected = predict(case["inputs"])
    require(type(expected) is dict and expected.keys() == set(ids), "Prediction must cover exactly the case policies")
    combined = {}
    for values in expected.values():
        require(type(values) is dict and values, "Each policy needs observable expectations")
        for key, value in values.items():
            require(name(key) and scalar(value), "Invalid expected observable")
            require(same(combined.setdefault(key, value), value), f"Conflicting expectations for {key}")
    # Freeze the predictions before any more callbacks can mutate their own results.
    return {"id": case["id"], "inputs": case["inputs"], "expected": deepcopy(expected), "status": "modeled"}


def compare(case, observe, report):
    actual = observe(case["inputs"])
    require(type(actual) is dict, "Expected an observation object")
    keys = {key for values in case["expected"].values() for key in values}
    observed = case["observed"] = {k: actual[k] for k in sorted(keys) if k in actual and scalar(actual[k])}
    missing = sorted(keys - observed.keys())
    extras = len(actual.keys() - keys)
    if missing:
        report["issues"].append(f'{case["id"]}: missing or invalid measurements for {", ".join(missing)}')
    if extras:
        report["issues"].append(f'{case["id"]}: {extras} unexpected measurements')
    violations = case["violations"] = {}
    for policy, expected in case["expected"].items():
        wrong = [k for k, v in expected.items() if k in observed and not same(v, observed[k])]
        if wrong:
            violations[policy] = wrong
            report["policies"][policy]["violations"].append(case["id"])
        elif expected.keys() <= observed.keys():
            report["policies"][policy]["matched"].append(case["id"])
    case["status"] = "violation" if violations else "inconclusive" if missing or extras else "verified"


def verify(report):
    config = load_config()
    report["expected_cases"] = len(config["cases"])
    policies = report["policies"]
    for key, statement in config["policies"].items():
        policies[key] = {"statement": statement, "modeled": [], "matched": [], "violations": []}
    issues = report["issues"]
    issues.extend(f"Unresolved: {item}" for item in config["pending"])
    predict = callback("validations.py", "predict")
    counts = Counter(c["id"] for c in config["cases"] if isinstance(c, dict) and name(c.get("id")))
    for index, source in enumerate(config["cases"], 1):
        try:
            case = predictions(source, counts, policies, predict)
        except Gap as exc:
            key = source.get("id") if isinstance(source, dict) else None
            issues.append(f"Case {index} ({key if name(key) else 'unnamed'}): {exc}")
            continue
        report["cases"].append(case)
        for policy in case["expected"]:
            policies[policy]["modeled"].append(case["id"])
    issues.extend(f"{k}: no modeled cases" for k, v in policies.items() if not v["modeled"])
    if not issues:
        report["model"] = "verified"
    if report["mode"] == "check" and report["cases"]:
        report["software"] = "inconclusive"
        observe = callback("adapters/run.py", "observe")
        for case in report["cases"]:
            try:
                compare(case, observe, report)
            except Gap as exc:
                case["status"] = "inconclusive"
                issues.append(f'{case["id"]}: {exc}')
        if any(case["status"] == "violation" for case in report["cases"]):
            report["software"] = "violation"
        elif not issues:
            report["software"] = "verified"


def markdown(report):
    cases = report["cases"]
    matched = sum(case["status"] == "verified" for case in cases)
    failures = [case for case in cases if case["status"] == "violation"]
    lines = [f'# Python verification — {report["status"]}', "",
             f'Model **{report["model"]}** · Software **{report["software"]}**', "",
             f'{len(cases)} of {report["expected_cases"]} cases modeled. '
             f'{matched} matched the application. {len(failures)} showed a violation.', "",
             "Coverage is limited to the enumerated cases. See [the JSON record](report.json) for details.", "",
             "## Policies", ""]
    for key, policy in report["policies"].items():
        lines.extend([f'    {key} — {policy["statement"]}',
                      f'    {len(policy["modeled"])} modeled, {len(policy["matched"])} matched, '
                      f'{len(policy["violations"])} with violations', ""])
    if report["issues"]:
        lines.extend(["## Gaps and conflicts", ""])
        lines.extend("    " + issue for issue in report["issues"])
    if failures:
        lines.extend(["", "## Counterexamples", ""])
        for case in failures:
            lines.append(f'    {case["id"]} — inputs {json.dumps(case["inputs"])}')
            for policy, keys in case["violations"].items():
                for key in keys:
                    expected = json.dumps(case["expected"][policy][key])
                    observed = json.dumps(case["observed"][key])
                    lines.append(f"    {policy} — {key} expected {expected}, observed {observed}")
            lines.append("")
    return "\n".join(lines)


def publish(report):
    folder = ROOT / "reports"
    require(not folder.is_symlink(), "Refusing a linked report directory")
    folder.mkdir(exist_ok=True)
    for filename, content in [("report.json", json.dumps(report, indent=2, allow_nan=False)),
                              ("report.md", markdown(report))]:
        path = folder / filename
        require(not path.is_symlink(), "Refusing a linked report file")
        stream = NamedTemporaryFile("w", dir=folder, encoding="utf-8", delete=False)
        temp = Path(stream.name)
        try:
            with stream:
                stream.write(content + "\n")
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("model", "check"))
    mode = parser.parse_args().mode
    if ROOT.is_symlink() or Path(__file__).is_symlink():
        print("Run from a regular workspace without symlinks.", file=sys.stderr)
        return 2
    sys.dont_write_bytecode = True
    report = {"mode": mode, "model": "inconclusive", "software": "not_run", "expected_cases": 0,
              "issues": [], "policies": {}, "cases": []}
    try:
        verify(report)
    except Gap as exc:
        report["issues"].append(str(exc))
    except (OSError, ValueError, RecursionError):
        report["issues"].append("Invalid or unreadable scenarios")
    status = report["model"] if mode == "model" else report["software"]
    report["status"] = "inconclusive" if status == "not_run" else status
    try:
        publish(report)
    except (OSError, Gap, ValueError, RecursionError):
        print("Could not publish a complete report.", file=sys.stderr)
        return 1 if status == "violation" else 2
    print(f'Model {report["model"]} · Software {report["software"]} · See business-logic/reports/')
    return {"verified": 0, "violation": 1, "inconclusive": 2}[report["status"]]


if __name__ == "__main__":
    sys.exit(main())
