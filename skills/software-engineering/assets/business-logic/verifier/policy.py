"""Derive expectations from the specification alone, before collecting any observations."""

import json

from . import logic
from .spec import OUTPUTS, require, requirement


class EvidenceBudget:
    """Bound cumulative evidence even when many outputs share a long proof."""

    def __init__(self):
        self.remaining = 16 * 1024 * 1024

    def spend(self, size):
        self.remaining -= size
        require(self.remaining >= 0, "Prediction evidence limit reached")


def snapshot_facts(spec, entity, snapshot):
    yield from spec.schema
    yield ("entity", entity)
    yield ("current", snapshot["state"])
    for key in spec.model.domains:
        yield ("field", key, snapshot[key])
    for name in spec.model.roles:
        yield ("count", name, len(snapshot[name]))
        for other in snapshot[name]:
            yield ("link", name, other)


def evidence(outputs, closure, budget):
    proofs = {}
    for fact in outputs:
        lines = logic.explain(fact, closure)
        budget.spend(sum(map(len, lines)))
        proofs.setdefault(fact[1], []).extend(lines)
    return proofs


def check_invariants(spec, facts, step, phase, budget):
    if not spec.invariants:
        return
    closure = spec.rules.infer(facts)
    outputs = [f for f in closure if f[0] == "invariant"]
    step[phase] = evidence(outputs, closure, budget)
    for policy in spec.invariants:
        results = {fact[2] for fact in outputs if fact[1] == policy}
        require(results == {"ok"}, f"{phase}: {policy} needs exactly ok, got {sorted(results, key=repr)}")


def next_snapshot(model, before, action, decision, outputs):
    effects = set()
    changes = {}
    for name, policy, *args in outputs:
        if name == "decision":
            continue
        require(decision == "allow", f"{policy} changes a denied operation")
        key, value = args
        if name == "effect":
            require(key == "state" or key in model.domains, f"{policy} changes an unknown field")
            require(changes.setdefault(key, value) == value, f"Conflicting effects on {key}")
        else:
            require(key in model.roles, f"{policy} changes an unknown role")
            effects.add((name, key, value))

    after = {**before, **changes}
    if decision == "allow":
        targets = {dst for src, op, dst in model.transitions
                   if src == before["state"] and op == action}
        if "state" not in changes:
            require(len(targets) == 1, "Allowed action needs a unique target or an explicit state effect")
            after["state"] = next(iter(targets))
        require(after["state"] in targets, "State effect contradicts the UML transition")
    for name, key, value in sorted(effects, key=repr):
        links = set(after[key])
        if name == "attach":
            require(value not in before[key], f"Cannot attach an existing {key} link")
            links.add(value)
        else:
            require(value in before[key], f"Cannot detach a missing {key} link")
            links.remove(value)
        require(all(isinstance(link, str) for link in links), "Role targets must be identifiers")
        after[key] = sorted(links)
    model.validate(after)
    for operation, key in sorted(model.changes):
        if decision == "allow" and operation == action:
            require(after[key] != before[key], f"{action} must change {key} on acceptance")
    return after


def predict(spec, case, budget):
    budget.spend(len(json.dumps(case["initial"])))
    spec.model.validate(case["initial"])
    before = case["initial"] = case["initial"].copy()
    for role in spec.model.roles:
        before[role] = sorted(before[role])
    history = []
    reached = {("invariant", name, None) for name in spec.invariants}
    for index, action in enumerate(case["actions"], 1):
        budget.spend(len(json.dumps(before)))
        step = {"action": action, "before": before}
        case["steps"].append(step)
        facts = list(snapshot_facts(spec, case["entity"], before))
        if index == 1:
            check_invariants(spec, facts, step, "initial_proof", budget)
        closure = spec.rules.infer([*facts, ("attempt", action), ("step", index), *history])
        outputs = [f for f in closure if f[0] in OUTPUTS and f[0] != "invariant"]
        step["proof"] = evidence(outputs, closure, budget)
        reached.update(map(requirement, outputs))
        decisions = {f[2] for f in outputs if f[0] == "decision"}
        require(decisions, "No decision proved for this attempt")
        require(decisions == {"allow"} or decisions == {"deny"}, "Conflicting or invalid decisions")
        decision = next(iter(decisions))
        step["decision"] = decision
        after = next_snapshot(spec.model, before, action, decision, outputs)
        if decision == "allow":
            edge = ("transition", before["state"], action, after["state"])
            step["transition"] = logic.format_fact(edge)
        budget.spend(len(json.dumps(after)))
        step["after"] = after
        check_invariants(spec, snapshot_facts(spec, case["entity"], after), step, "final_proof", budget)
        history.append(("prior", index, action, decision))
        before = after
    return reached
