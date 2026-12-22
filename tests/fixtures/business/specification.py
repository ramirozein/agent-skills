"""Generate test inputs for the Python evaluator in a temporary project."""

import json


MODEL = """\
subject(order).
instance(order, order1).
state(open).
state(cancelled).
state(shipped).
action(pay).
action(cancel).
action(ship).
transition(open, pay, open).
transition(open, cancel, cancelled).
transition(open, ship, shipped).
changes(pay, payment).
domain(payment, unpaid).
domain(payment, paid).
role(buyer, customer, 1, 1).
instance(customer, alice).
"""

RULES = """\
% Denial and permission have separate grounds. Silence never permits shipment.
decision(br001, deny) :- attempt(ship), field(payment, unpaid).
decision(br002, allow) :- current(open), attempt(ship), field(payment, paid).

decision(br003, allow) :- current(open), attempt(pay), field(payment, unpaid).
effect(br003, payment, paid) :- decision(br003, allow).
decision(br004, deny) :- attempt(pay), field(payment, paid).
decision(br005, allow) :- current(open), attempt(cancel).

terminal(cancelled).
terminal(shipped).
decision(br006, deny) :- current(State), terminal(State).

invariant(br007, ok) :- current(open).
invariant(br007, ok) :- current(cancelled).
invariant(br007, ok) :- current(shipped), field(payment, paid).
invariant(br007, broken) :- current(shipped), field(payment, unpaid).
"""

SCENARIOS = {
    "policies": {
        "br001": "Deny shipping an unpaid order.",
        "br002": "Ship an open paid order on request.",
        "br003": "Accept payment for an unpaid open order and record it as paid.",
        "br004": "Reject duplicate payments.",
        "br005": "Cancel an open order on request.",
        "br006": "Reject every action on a cancelled or shipped order.",
        "br007": "Every shipped order must be paid.",
    },
    "pending": [],
    # Two initial snapshots and three possible attempts through depth three.
    "processes": [{
        "name": "order_lifecycle",
        "entity": "order1",
        "initial": {"state": ["open"], "payment": "*", "buyer": [["alice"]]},
        "actions": ["pay", "cancel", "ship"],
        "depth": 3,
    }],
}


def write_specification(root):
    (root / "model.pl").write_text(MODEL, encoding="utf-8")
    (root / "rules.pl").write_text(RULES, encoding="utf-8")
    (root / "scenarios.json").write_text(json.dumps(SCENARIOS, indent=2) + "\n", encoding="utf-8")
