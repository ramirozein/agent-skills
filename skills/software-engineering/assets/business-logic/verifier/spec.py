"""Read the independent policy inventory and enumerate the declared finite scope."""

import json
import re
from dataclasses import dataclass
from itertools import product
from math import prod
from pathlib import Path

from . import logic, structure

MAX_DEPTH = 16
MAX_CASES = 2000
MAX_STEPS = 10000
MAX_FILE = 1024 * 1024
IDENTIFIER = re.compile(r"[a-z][a-z0-9_]{0,127}")
SCHEMA = {"subject": 1, "state": 1, "action": 1, "transition": 3,
          "domain": 2, "role": 4, "instance": 2, "changes": 2}
INPUTS = {**SCHEMA, "entity": 1, "current": 1, "field": 2, "link": 2,
          "count": 2, "attempt": 1, "step": 1, "prior": 3}
OUTPUTS = {"decision": 2, "effect": 3, "attach": 3, "detach": 3, "invariant": 2}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(root: Path, filename: str) -> str:
    path = root / filename
    require(not path.is_symlink() and path.is_file(), f"Missing regular file: {filename}")
    with path.open("rb") as stream:
        data = stream.read(MAX_FILE + 1)
    require(len(data) <= MAX_FILE, f"{filename} exceeds 1 MiB")
    return data.decode("utf-8")


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "Duplicate JSON key in scenarios.json")
        result[key] = value
    return result


def reject_number(_value):
    raise ValueError("Only integer numbers are supported in scenarios.json")


def identifier(value):
    return isinstance(value, str) and bool(IDENTIFIER.fullmatch(value))


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def requirement(fact):
    """Track each kind of output and each field or association it promises to change."""
    name, policy, *args = fact
    return name, policy, args[0] if name in {"effect", "attach", "detach"} else None


def variable(term):
    return isinstance(term, str) and logic.VARIABLE.fullmatch(term) is not None


def validate_reference(fact, model, policies, location):
    """Reject misspelled constants even in branches that are never reached."""
    def member(value, choices):
        if not variable(value) and value not in choices:
            raise ValueError(f"{location}: invalid {value!r} in {logic.format_fact(fact)}")

    name = fact[0]
    if name in OUTPUTS:
        require(len(fact) == OUTPUTS[name] + 1, f"{location}: wrong arity for {name}")
        member(fact[1], policies)
    match fact:
        case ("entity", entity):
            member(entity, model.instances[model.subject])
        case ("current" | "state", state):
            member(state, model.states)
        case ("action" | "attempt", action):
            member(action, model.actions)
        case ("changes", action, key):
            member(action, model.actions)
            member(key, {"state", *model.domains, *model.roles})
        case ("transition", start, action, end):
            member(start, model.states)
            member(action, model.actions)
            member(end, model.states)
        case ("step", n) | ("prior", n, _, _):
            require(variable(n) or type(n) is int and n >= 1, f"{location}: invalid step index")
            if name == "prior":
                member(fact[2], model.actions)
                member(fact[3], {"allow", "deny"})
        case ("decision", _, value):
            member(value, {"allow", "deny"})
        case ("invariant", _, value):
            member(value, {"ok", "broken"})
        case ("effect", _, "state", value):
            member(value, model.states)
        case ("field" | "domain", key, value) | ("effect", _, key, value):
            member(key, model.domains)
            if not variable(key):
                member(value, model.domains[key])
        case ("link", key, value) | ("attach" | "detach", _, key, value):
            member(key, model.roles)
            if not variable(key):
                member(value, model.instances[model.roles[key].target])
        case ("count", key, n):
            member(key, model.roles)
            require(variable(n) or type(n) is int and n >= 0, f"{location}: invalid link count")
        case ("role", key, target, _, _):
            member(key, model.roles)
            member(target, model.instances)
        case ("subject", subject):
            member(subject, {model.subject})
        case ("instance", kind, entity):
            member(kind, model.instances)
            if not variable(kind):
                member(entity, model.instances[kind])


def validate_invariant_dependencies(clauses):
    """Snapshot checks run without an attempted operation or its history."""
    definitions = {}
    for clause in clauses:
        definitions.setdefault(clause.head[0], []).append(clause)
    forbidden = {"attempt", "step", "prior", "decision", "effect", "attach", "detach"}
    pending = ["invariant"]
    while pending:
        for clause in definitions.pop(pending.pop(), ()):
            for condition in clause.body:
                name = condition[0]
                require(name not in forbidden, f"{clause.location}: invariant depends on {name}")
                if name in definitions:
                    pending.append(name)


def validate_catalog(config, clauses, model):
    require(isinstance(config, dict) and set(config) == {"policies", "pending", "processes"},
            "scenarios.json requires policies, pending and processes")
    policies = config["policies"]
    require(isinstance(policies, dict) and policies and
            all(identifier(k) and nonempty(v) for k, v in policies.items()),
            "Provide a nonempty policy inventory with IDs and statements")
    require(isinstance(config["pending"], list) and all(nonempty(v) for v in config["pending"]),
            "pending must be a list of unresolved questions")
    invariants = set()
    action_rules = set()
    requirements = set()
    for clause in clauses:
        for fact in (clause.head, *clause.body):
            validate_reference(fact, model, policies, clause.location)
        name, *args = clause.head
        if name not in OUTPUTS:
            continue
        require(args[0] in policies, f"{clause.location}: expected a literal policy ID")
        output = requirement(clause.head)
        require(not variable(output[2]), f"{clause.location}: expected a literal effect target")
        requirements.add(output)
        (invariants if name == "invariant" else action_rules).add(args[0])
    require(not invariants.intersection(action_rules), "Give invariant and action rules separate IDs")
    validate_invariant_dependencies(clauses)
    return sorted(invariants), requirements


@dataclass
class Process:
    name: str
    entity: str
    initial: dict
    actions: list
    depth: int

    @classmethod
    def create(cls, data, model):
        required = {"name", "entity", "initial", "actions", "depth"}
        require(isinstance(data, dict) and set(data) == required,
                "Each process needs name, entity, initial, actions and depth")
        item = cls(**data)
        require(identifier(item.name) and identifier(item.entity), "Invalid process name or entity")
        require(item.entity in model.instances[model.subject], "Declare the process entity with instance/2")
        require(type(item.depth) is int and 1 <= item.depth <= MAX_DEPTH,
                f"Depth must be in 1..{MAX_DEPTH}")
        require(isinstance(item.actions, list) and item.actions and
                all(identifier(a) and a in model.actions for a in item.actions) and
                len(set(item.actions)) == len(item.actions), "Invalid or duplicate process actions")
        require(isinstance(item.initial, dict) and
                set(item.initial) == {"state", *model.domains, *model.roles},
                "Initial choices must cover state, every field and every role")
        for key, values in item.initial.items():
            if values == "*" and key not in model.roles:
                domain = model.states if key == "state" else model.domains[key]
                item.initial[key] = sorted(domain, key=repr)
            else:
                require(isinstance(values, list) and values, "Each initial dimension needs alternatives")
        return item

    def size(self):
        seeds = prod(len(v) for v in self.initial.values())
        return seeds * sum(len(self.actions) ** n for n in range(1, self.depth + 1))

    def cases(self):
        for values in product(*self.initial.values()):
            initial = dict(zip(self.initial, values))
            for depth in range(1, self.depth + 1):
                for actions in product(self.actions, repeat=depth):
                    yield {"entity": self.entity, "initial": initial, "actions": list(actions)}


@dataclass
class Specification:
    model: structure.Model
    schema: list
    rules: logic.Program
    policies: dict
    invariants: list
    pending: list
    processes: list
    requirements: set[tuple]

    @classmethod
    def load(cls, root):
        facts = logic.parse(read(root, "model.pl"), "model.pl")
        require(all(not f.body for f in facts), "model.pl accepts only ground declarations")
        schema = [f.head for f in facts]
        model = structure.build(schema)
        clauses = logic.parse(read(root, "rules.pl"), "rules.pl")
        config = json.loads(read(root, "scenarios.json"), object_pairs_hook=unique_keys,
                            parse_constant=reject_number, parse_float=reject_number)
        rules = logic.program(clauses, INPUTS)
        invariants, requirements = validate_catalog(config, clauses, model)
        require(isinstance(config["processes"], list) and config["processes"],
                "At least one process is required")
        processes = [Process.create(data, model) for data in config["processes"]]
        require(len({p.name for p in processes}) == len(processes), "Duplicate process names")
        missing = set(model.actions).difference(*(p.actions for p in processes))
        require(not missing, f"Actions outside every process: {sorted(missing)}")
        return cls(model, schema, rules, config["policies"], invariants, config["pending"], processes,
                   requirements)
