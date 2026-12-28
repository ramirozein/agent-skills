"""Check the model used for both UML diagrams and business observations."""

from pathlib import Path
import sys
import unittest

TEMPLATE = Path(__file__).resolve().parents[1] / "skills/software-engineering/assets/business-logic"
sys.path.append(str(TEMPLATE))
try:
    from verifier.structure import build
finally:
    sys.path.pop()


MINIMAL = [("subject", "order"), ("state", "pending"), ("action", "ship")]
ORDER = MINIMAL + [
    ("state", "shipped"),
    ("transition", "pending", "ship", "shipped"),
    ("domain", "payment", "paid"),
    ("domain", "payment", "unpaid"),
    ("domain", "items", 1),
    ("role", "buyer", "customer", 1, 1),
    ("instance", "customer", "alice"),
    ("instance", "customer", "bob"),
    ("role", "carrier", "supplier", 0, 2),
]
SNAPSHOT = {"state": "pending", "payment": "paid", "items": 1, "buyer": ["alice"], "carrier": []}


class ModelTests(unittest.TestCase):
    def test_no_implicit_self_transition_or_required_population(self):
        model = build(MINIMAL)
        model.validate({"state": "pending"})
        self.assertEqual(model.transitions, set())
        model = build(ORDER)
        model.validate(SNAPSHOT)
        self.assertEqual(model.instances["supplier"], set())

    def test_invalid_declarations_and_dangling_references(self):
        for missing in range(len(MINIMAL)):
            with self.subTest(missing=missing), self.assertRaises(ValueError):
                build(MINIMAL[:missing] + MINIMAL[missing + 1:])
        for fact in [
            ("subject", "account"), ("action",), ("other", "paid"),
            ("state", "bad\n@enduml"), ("domain", "items", True),
            ("domain", "buyer", "alice"), ("domain", "state", "paid"),
            ("role", "state", "customer", 0, 1), ("role", "buyer", "customer", 0, 2),
            ("role", "owner", "customer", 3, 3), ("role", "owner", "customer", 2, 1),
            ("role", "owner", "customer", -1, 0), ("role", "owner", "customer", True, 2),
            ("instance", "supplier", "alice"), ("instance", "unknown", "carol"),
            ("transition", "lost", "ship", "shipped"), ("transition", "pending", "ship", "lost"),
            ("transition", "pending", "lose", "shipped"),
        ]:
            with self.subTest(fact=fact), self.assertRaises(ValueError):
                build(ORDER + [fact])

    def test_missing_or_malformed_data_is_unusable(self):
        model = build(ORDER)
        for snapshot in [
            None, {}, {"state": "pending"}, SNAPSHOT | {"extra": "yes"},
            SNAPSHOT | {"state": 1}, SNAPSHOT | {"items": True},
            SNAPSHOT | {"payment": None}, SNAPSHOT | {"buyer": "alice"},
            SNAPSHOT | {"carrier": [None]},
        ]:
            with self.subTest(snapshot=snapshot), self.assertRaises(ValueError):
                model.shape(snapshot)

    def test_well_formed_counterexamples_fail_model_checks(self):
        model = build(ORDER + [("instance", "supplier", "fleet")])
        for change in [
            {"state": "lost"}, {"payment": "invalid"}, {"items": 0},
            {"buyer": []}, {"buyer": ["alice", "bob"]}, {"buyer": ["fleet"]},
            {"carrier": ["unknown"]}, {"carrier": ["fleet", "fleet"]},
        ]:
            with self.subTest(change=change):
                snapshot = SNAPSHOT | change
                model.shape(snapshot)
                with self.assertRaises(ValueError):
                    model.validate(snapshot)

    def test_diagrams_encode_declarations_independent_of_input_order(self):
        facts = ORDER + [("transition", "shipped", "ship", "shipped")]
        diagrams = build(facts).diagrams()
        self.assertEqual(diagrams, build(reversed(facts)).diagrams())
        self.assertIn("payment : [paid, unpaid]", diagrams["classes.puml"])
        self.assertIn('C1 --> "1..1" C0 : buyer', diagrams["classes.puml"])
        self.assertIn('C1 --> "0..2" C2 : carrier', diagrams["classes.puml"])
        self.assertIn('state "pending" as S0', diagrams["states.puml"])
        edges = [line for line in diagrams["states.puml"].splitlines() if "-->" in line]
        self.assertEqual(edges, ["S0 --> S1 : ship", "S1 --> S1 : ship"])
