"""Build the complete case inventory independently of the application, then compare evidence."""

from . import adapter, policy
from .reporting import write_artifact
from .spec import MAX_CASES, MAX_STEPS, Specification, require


def participating(step):
    return set(step["proof"]) | set(step.get("initial_proof", {})) | set(step.get("final_proof", {}))


def explore(spec, report, uncovered):
    coverage = report["coverage"]
    budget = policy.EvidenceBudget()
    coverage["expected"] = sum(process.size() for process in spec.processes)
    for process in spec.processes:
        report["scope"][process.name] = {
            "entity": process.entity, "initial": process.initial, "actions": process.actions,
            "depth": process.depth, "expected": process.size(),
        }
    for question in spec.pending:
        report["issues"].append(f"Unresolved: {question}")
    for process in spec.processes:
        for inputs in process.cases():
            size = len(inputs["actions"])
            if len(report["cases"]) >= MAX_CASES or coverage["attempted_steps"] + size > MAX_STEPS:
                report["issues"].append("Exploration limit reached. Remaining cases were not verified.")
                return
            case = {"id": f'c{len(report["cases"]) + 1}', "process": process.name, **inputs,
                    "steps": [], "status": "inconclusive"}
            report["cases"].append(case)
            try:
                uncovered.difference_update(policy.predict(spec, case, budget))
            except ValueError as error:
                where = f'Model step {len(case["steps"])}' if case["steps"] else "Initial snapshot"
                case["issue"] = f"{where}: {error}"
                report["issues"].append(f'{case["id"]}: {case["issue"]}')
                if budget.remaining < 0:
                    return
                continue
            finally:
                coverage["attempted_steps"] += len(case["steps"])

            case["status"] = "modeled"
            coverage["modeled"] += 1
            for step in case["steps"]:
                for key in participating(step):
                    report["policies"][key]["modeled_steps"] += 1


def normalize(model, snapshot):
    model.shape(snapshot)
    return {**snapshot, **{name: sorted(snapshot[name]) for name in model.roles}}


def compare_step(model, step, observation):
    """Only compare a result after the intended operation and precondition are established."""
    require(isinstance(observation, dict) and observation.get("action") == step["action"],
            "Missing or unexpected action")
    before = normalize(model, observation.get("before"))
    require(before == step["before"], "Initial state or trace continuity was not established")
    actual = step["observed"] = {"action": step["action"], "before": before}
    failures = step["violations"] = []
    decision = observation.get("decision")
    if decision in ("allow", "deny"):
        actual["decision"] = decision
        if decision != step["decision"]:
            failures.append("Wrong decision")
    after = normalize(model, observation.get("after"))
    actual["after"] = after
    try:
        model.validate(after)
    except ValueError as error:
        failures.append(str(error))
    if after != step["after"]:
        changed = sorted(key for key in after if after[key] != step["after"][key])
        failures.append("Unexpected result for " + ", ".join(changed))
    require("decision" in actual, "Missing or ambiguous decision")
    require(observation.keys() == actual.keys(), "Unexpected observation fields")


def compare_case(spec, case, observations, report):
    case["status"] = "inconclusive"
    if not observations:
        case["issue"] = "Missing evidence"
        return
    observed = observations["steps"]
    extra = len(observed) > len(case["steps"])
    if extra:
        report["issues"].append(f'{case["id"]}: unexpected extra operations')
    for index, step in enumerate(case["steps"]):
        try:
            require(index < len(observed), "Missing step")
            compare_step(spec.model, step, observed[index])
        except ValueError as error:
            case["issue"] = f"Step {index + 1}: {error}"
        if step.get("violations"):
            case["status"] = "violation"
            case["failed_step"] = index + 1
            for key in participating(step):
                report["policies"][key]["counterexample_cases"].append(case["id"])
            # Later expectations assume this step succeeded. They no longer have a reliable basis.
            return
        if "issue" in case:
            return
        for key in participating(step):
            report["policies"][key]["matched_steps"] += 1
        report["coverage"]["matched_steps"] += 1
    if not extra:
        case["status"] = "verified"


def check(root, spec, report):
    planned = [case for case in report["cases"] if case["status"] == "modeled"]
    inputs = [{key: case[key] for key in ("id", "entity", "initial", "actions")} for case in planned]
    run, responses, issues = adapter.collect(root, inputs)
    report["run"] = run
    report["issues"].extend(issues)
    for case in planned:
        compare_case(spec, case, responses.get(case["id"]), report)
        if "issue" in case:
            report["issues"].append(f'{case["id"]}: {case["issue"]}')
        report["coverage"][case["status"]] += 1


def verify(root, mode):
    coverage = dict(expected=0, modeled=0, attempted_steps=0, verified=0,
                    violation=0, inconclusive=0, matched_steps=0)
    report = {"mode": mode, "model": "inconclusive", "software": "not_run", "scope": {},
              "coverage": coverage, "policies": {}, "issues": [], "cases": []}
    try:
        spec = Specification.load(root)
        for filename, content in spec.model.diagrams().items():
            write_artifact(root / "diagrams", filename, content)
        for key, text in spec.policies.items():
            report["policies"][key] = {"statement": text, "modeled_steps": 0,
                                       "matched_steps": 0, "counterexample_cases": []}
        uncovered = spec.requirements.copy()
        explore(spec, report, uncovered)
        accepted = {step["action"] for case in report["cases"] if case["status"] == "modeled"
                    for step in case["steps"] if step["decision"] == "allow"}
        for action, target in sorted(spec.model.changes):
            if action not in accepted:
                report["issues"].append(f"No accepted {action} exercised the required change to {target}")
        for output, key, target in sorted(uncovered):
            label = f"{output} for {target}" if target else output
            report["issues"].append(f"{key}: no fully modeled case triggered {label}")
        for key, counts in report["policies"].items():
            if not counts["modeled_steps"]:
                report["issues"].append(f"{key}: no reachable, fully modeled case")
        if not report["issues"] and coverage["modeled"] == coverage["expected"] > 0:
            report["model"] = "verified"
        if mode == "check":
            report["software"] = "inconclusive"
            check(root, spec, report)
            if not report["issues"] and coverage["verified"] == coverage["expected"] > 0:
                report["software"] = "verified"
    except (ValueError, OSError, RecursionError) as error:
        report["issues"].append(str(error))
    if coverage["violation"]:
        report["software"] = "violation"
    report["status"] = report["model" if mode == "model" else "software"]
    if report["status"] == "not_run":
        report["status"] = "inconclusive"
    return report
