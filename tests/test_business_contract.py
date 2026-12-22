"""Check that the policy inventory and model declarations constrain every output."""

import json
from pathlib import Path
import sys
import tempfile
import unittest

RUNTIME = Path(__file__).resolve().parents[1] / "skills/software-engineering/assets/business-logic"
sys.path.append(str(RUNTIME))
try:
    from verifier.spec import Specification, requirement
finally:
    sys.path.pop()


class ContractTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "model.pl").write_text("""
            subject(order). instance(order, order1).
            state(open). action(pay). transition(open, pay, open).
            domain(payment, paid). domain(payment, unpaid). domain(amount, 10).
            role(buyer, customer, 0, 1). instance(customer, alice).
        """, encoding="utf-8")
        config = {
            "policies": {"pay": "Accept payment.", "valid": "Check the order."},
            "pending": [],
            "processes": [{
                "name": "orders", "entity": "order1", "actions": ["pay"], "depth": 1,
                "initial": {"state": ["open"], "payment": ["unpaid"], "amount": [10], "buyer": [[]]},
            }],
        }
        (self.root / "scenarios.json").write_text(json.dumps(config), encoding="utf-8")

    def load(self, rules):
        (self.root / "rules.pl").write_text(rules, encoding="utf-8")
        return Specification.load(self.root)

    def test_inventory_tracks_each_output_target_even_when_no_case_activates_it(self):
        spec = self.load("""
            decision(pay, allow) :- attempt(pay).
            effect(pay, payment, paid) :- field(payment, paid).
            effect(pay, amount, A) :- field(amount, A).
            attach(pay, buyer, X) :- instance(customer, X).
            detach(pay, buyer, X) :- link(buyer, X).
            invariant(valid, ok) :- current(open).
            invariant(valid, broken) :- field(amount, A), A < 0.
        """)
        self.assertEqual(spec.requirements, {
            ("decision", "pay", None), ("effect", "pay", "payment"), ("effect", "pay", "amount"),
            ("attach", "pay", "buyer"), ("detach", "pay", "buyer"), ("invariant", "valid", None),
        })
        self.assertEqual(requirement(("effect", "pay", "amount", 10)), ("effect", "pay", "amount"))
        self.assertEqual(requirement(("invariant", "valid", "ok")), ("invariant", "valid", None))

    def test_unreachable_typos_do_not_hide_behind_a_live_decision(self):
        for condition in [
            "current(closed)", "attempt(payy)", "field(paymnt, unpaid)", "field(payment, paidd)",
            "domain(amount, 99)", "entity(alice)", "link(buyer, order1)", "link(unknown, alice)",
            "count(missing, 1)", "count(buyer, -1)", "prior(1, buy, allow)", "prior(1, pay, maybe)",
            "step(0)", "transition(open, unknown, open)", "instance(customer, order1)",
        ]:
            with self.subTest(condition=condition), self.assertRaisesRegex(ValueError, "rules.pl:2"):
                self.load(f"decision(pay, allow).\neffect(pay, payment, paid) :- {condition}.")

    def test_invalid_outputs_and_dynamic_targets_are_rejected(self):
        for rule in [
            "decision(pay, invalid).", "decision(pay).", "decision(missing, allow).",
            "invariant(valid, false).", "effect(pay, amount, paid).", "effect(pay, state, missing).",
            "effect(pay, missing, paid).", "attach(pay, buyer, order1).", "detach(pay, fake, alice).",
            "decision(P, allow) :- attempt(P).", "effect(pay, K, V) :- field(K, V).",
            "attach(pay, K, alice) :- count(K, N).", "detach(pay, K, X) :- link(K, X).",
        ]:
            with self.subTest(rule=rule), self.assertRaisesRegex(ValueError, "rules.pl:1"):
                self.load(rule)

    def test_invariant_cannot_depend_on_action_context_through_recursive_helpers(self):
        for condition in ["attempt(pay)", "step(1)", "prior(1, pay, deny)", "decision(pay, deny)"]:
            for helper in [False, True]:
                rules = "decision(pay, deny). invariant(valid, ok)."
                if helper:
                    rules += f"bad(a) :- bad(b). bad(b) :- bad(a). bad(b) :- {condition}."
                    dependency = "bad(a)"
                else:
                    dependency = condition
                with self.subTest(condition=condition, helper=helper), self.assertRaisesRegex(
                        ValueError, "invariant depends"):
                    self.load(rules + f"invariant(valid, broken) :- {dependency}.")

    def test_dynamic_inputs_and_snapshot_helpers_remain_supported(self):
        spec = self.load("""
            linked(T) :- link(Role, T), count(Role, N), N > 0.
            linked(T) :- linked(T).
            invariant(valid, ok) :- field(Key, V), domain(Key, V), linked(alice).
            decision(pay, D) :- prior(I, A, D), step(N), I < N, attempt(A).
            effect(pay, state, S) :- current(S).
        """)
        self.assertEqual(spec.invariants, ["valid"])
