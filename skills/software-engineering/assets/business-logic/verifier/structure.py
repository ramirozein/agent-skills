"""Build the finite UML model used by both snapshot checks and diagram generation."""

from collections.abc import Iterable
from dataclasses import dataclass
import re


def _identifier(value: object) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[a-z][a-z0-9_]*", value) is not None


def _scalar(value: object) -> bool:
    return type(value) is int or _identifier(value)


@dataclass(frozen=True)
class Role:
    target: str
    minimum: int
    maximum: int


@dataclass
class Model:
    subject: str
    states: set[str]
    actions: set[str]
    transitions: set[tuple[str, str, str]]
    domains: dict[str, set[str | int]]
    roles: dict[str, Role]
    instances: dict[str, set[str]]
    changes: set[tuple[str, str]]

    def shape(self, snapshot: dict) -> None:
        """Check the evidence is usable before judging whether it obeys the model."""
        if not isinstance(snapshot, dict) or snapshot.keys() != {"state", *self.domains, *self.roles}:
            raise ValueError("Snapshot must contain exactly state and every declared field and role")
        if not _identifier(snapshot["state"]):
            raise ValueError("Snapshot needs a state identifier")
        for field in self.domains:
            if not _scalar(snapshot[field]):
                raise ValueError(f"Field {field} needs an identifier or integer")
        for name in self.roles:
            links = snapshot[name]
            if not isinstance(links, list) or not all(map(_identifier, links)):
                raise ValueError(f"Role {name} needs a list of instance identifiers")

    def validate(self, snapshot: dict) -> None:
        self.shape(snapshot)
        if snapshot["state"] not in self.states:
            raise ValueError("State outside the declared state machine")
        for field, values in self.domains.items():
            if snapshot[field] not in values:
                raise ValueError(f"Field {field} outside its domain")
        for name, role in self.roles.items():
            links = snapshot[name]
            if len(set(links)) != len(links):
                raise ValueError(f"Duplicate link in role {name}")
            if not self.instances[role.target].issuperset(links):
                raise ValueError(f"Role {name} requires registered {role.target} instances")
            if not role.minimum <= len(links) <= role.maximum:
                raise ValueError(f"Role {name} requires {role.minimum}..{role.maximum} links")

    def diagrams(self) -> dict[str, str]:
        """Alias classes and states so names like 'end' remain valid PlantUML labels."""
        classes = {name: f"C{i}" for i, name in enumerate(sorted(self.instances))}
        owner = classes[self.subject]
        schema = ["@startuml", f'class "{self.subject}" as {owner} {{', "  state"]
        for field, values in sorted(self.domains.items()):
            labels = ", ".join(sorted(map(str, values)))
            schema.append(f"  {field} : [{labels}]")
        for action in sorted(self.actions):
            schema.append(f"  {action}()")
        schema.append("}")
        for action, key in sorted(self.changes):
            schema.append(f"note right of {owner} : {action} must change {key} on acceptance")
        for name, alias in classes.items():
            if name != self.subject:
                schema.append(f'class "{name}" as {alias}')
        for name, role in sorted(self.roles.items()):
            bounds = f"{role.minimum}..{role.maximum}"
            schema.append(f'{owner} --> "{bounds}" {classes[role.target]} : {name}')

        states = {name: f"S{i}" for i, name in enumerate(sorted(self.states))}
        machine = ["@startuml"]
        for name, alias in states.items():
            machine.append(f'state "{name}" as {alias}')
        for source, action, target in sorted(self.transitions):
            machine.append(f"{states[source]} --> {states[target]} : {action}")
        return {
            "classes.puml": "\n".join(schema + ["@enduml", ""]),
            "states.puml": "\n".join(machine + ["@enduml", ""]),
        }


def build(facts: Iterable[tuple]) -> Model:
    subjects, states, actions, transitions = set(), set(), set(), set()
    domains: dict[str, set[str | int]] = {}
    changes = set()
    roles: dict[str, Role] = {}
    owners: dict[str, str] = {}
    for fact in facts:
        match fact:
            case ("subject", name) if _identifier(name):
                subjects.add(name)
            case ("state", name) if _identifier(name):
                states.add(name)
            case ("action", name) if _identifier(name):
                actions.add(name)
            case ("transition", start, action, end) if all(map(_identifier, (start, action, end))):
                transitions.add((start, action, end))
            case ("domain", name, value) if _identifier(name) and _scalar(value):
                domains.setdefault(name, set()).add(value)
            case ("changes", action, key) if _identifier(action) and _identifier(key):
                changes.add((action, key))
            case ("role", name, target, low, high) if _identifier(name) and _identifier(target):
                if type(low) is not int or type(high) is not int or not 0 <= low <= high:
                    raise ValueError(f"Invalid cardinality for role {name}")
                role = Role(target, low, high)
                if roles.setdefault(name, role) != role:
                    raise ValueError(f"Conflicting declarations for role {name}")
            case ("instance", target, name) if _identifier(target) and _identifier(name):
                if owners.setdefault(name, target) != target:
                    raise ValueError(f"Multiple types declared for instance {name}")
            case _:
                raise ValueError(f"Unknown or malformed model fact {fact!r}")

    if len(subjects) != 1 or not states or not actions:
        raise ValueError("Declare one subject and at least one state and action")
    subject = subjects.pop()
    if "state" in domains or "state" in roles or domains.keys() & roles.keys():
        raise ValueError("State, field and role names must be distinct")
    for action, key in sorted(changes):
        if action not in actions or key not in {"state", *domains, *roles}:
            raise ValueError(f"Undeclared action or target in changes({action},{key})")
    for start, action, end in sorted(transitions):
        if start not in states or end not in states or action not in actions:
            raise ValueError(f"Undeclared state or action in transition({start},{action},{end})")

    # A role declares its target class even when its population is empty.
    instances = {subject: set(), **{role.target: set() for role in roles.values()}}
    for name, target in owners.items():
        if target not in instances:
            raise ValueError(f"Instance {name} refers to undeclared class {target}")
        instances[target].add(name)
    for name, role in roles.items():
        if len(instances[role.target]) < role.minimum:
            raise ValueError(f"Too few {role.target} instances to satisfy role {name}")
    return Model(subject, states, actions, transitions, domains, roles, instances, changes)
