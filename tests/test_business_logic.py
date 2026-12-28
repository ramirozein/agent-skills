"""Executable semantics and failure boundaries of the portable Horn evaluator."""

from pathlib import Path
import sys
import unittest
from unittest.mock import patch

RUNTIME = Path(__file__).resolve().parents[1] / "skills/software-engineering/assets/business-logic"
sys.path.append(str(RUNTIME))
try:
    from verifier import logic
finally:
    sys.path.pop()


def compile_rules(text, **inputs):
    return logic.program(logic.parse(text, "rules.pl"), inputs)


class LogicTests(unittest.TestCase):
    def test_positive_evidence_is_required_in_each_case(self):
        rules = compile_rules(
            "% Payment is a necessary condition.\n"
            "forbidden(O, ship) :-\n"
            "  order(O), % Same order only.\n"
            "  payment(O, unpaid).\n"
            "order(first).",
            payment=2,
        )
        forbidden = ("forbidden", "first", "ship")
        closure = rules.infer([("payment", "first", "unpaid")])
        self.assertEqual(logic.explain(forbidden, closure), [
            "rules.pl:5: order(first).",
            "input: payment(first, unpaid).",
            "rules.pl:2: forbidden(first, ship) :- order(first), payment(first, unpaid).",
        ])
        for facts in [[], [("payment", "first", "paid")], [("payment", "second", "unpaid")]]:
            with self.subTest(facts=facts):
                self.assertNotIn(forbidden, rules.infer(facts))
        with self.assertRaises(ValueError):
            logic.explain(forbidden, rules.infer([]))

    def test_recursion_with_cycles_and_out_of_order_definitions(self):
        rules = compile_rules("""
            path(A,C) :- path(A,B), edge(B,C).
            cycle(A) :- path(A,A).
            path(A,B) :- edge(A,B).
            edge(a,b). edge(b,c). edge(c,b).
            circular(X) :- circular(X).
        """)
        closure = rules.infer([])
        self.assertEqual({f for f in closure if f[0] == "path"},
                         {("path", x, y) for x in "abc" for y in "bc"})
        self.assertEqual({f for f in closure if f[0] == "cycle"}, {("cycle", "b"), ("cycle", "c")})
        self.assertFalse(any(f[0] == "circular" for f in closure))
        self.assertEqual(len(logic.explain(("cycle", "b"), closure)), 5)

    def test_numeric_boundaries_equality_and_explicit_exception(self):
        rules = compile_rules(r"""
            negative(N) :- amount(N), N < 0.
            small(N) :- amount(N), N =< 100, N > -1.
            large(N) :- amount(N), N >= 101.
            waived(N) :- amount(N), N = 100, role(R), R \= standard.
        """, amount=1, role=1)
        facts = [("amount", n) for n in (-1, 0, 99, 100, 101)]
        closure = rules.infer([*facts, ("role", "vip")])
        self.assertEqual(set(closure) - set(facts), {
            ("role", "vip"), ("negative", -1), ("small", 0),
            ("small", 99), ("small", 100), ("large", 101), ("waived", 100),
        })
        self.assertNotIn(("waived", 100), rules.infer([*facts, ("role", "standard")]))
        self.assertNotIn(("waived", 100), rules.infer(facts))
        self.assertIn("100 =< 100", logic.explain(("small", 100), closure)[-1])
        with self.assertRaisesRegex(ValueError, "ordering"):
            rules.infer([("amount", "unknown")])

    def test_multiple_derivations_preserve_conflicts_and_a_stable_witness(self):
        rules = compile_rules("""
            decision(block) :- ban(Reason), ban(Reason).
            decision(allow) :- approved(yes).
        """, ban=1, approved=1)
        facts = [("ban", "past_due"), ("ban", "dispute"), ("approved", "yes")]
        closure = rules.infer(facts)
        self.assertIn(("decision", "allow"), closure)
        self.assertIn(("decision", "block"), closure)
        self.assertEqual(closure, rules.infer(reversed(facts)))
        self.assertEqual(len(logic.explain(("decision", "block"), closure)), 2)

    def test_invalid_or_unsafe_text_fails_closed(self):
        for text in [
            ":- initialization(main).", "p(a). :- halt.", "p(a). trailing",
            "p(X) :- order(X), \\+ paid(X).", "p(X) :- order(X), !.",
            "p(X) :- X = a.", "p(X) :- X > 0, amount(X).", "p(X) :- order(Y).",
            "p(X).", "p(_).", "p(f(a)).", "p('a').", "p(1.25).", "p(+1).",
            "P(a).", "p(aB).", "p().", "p(a)", "p(a) :- .", "p(a) :- order(a); order(b).",
            "p(a) :- a > b.", "p(a) :- order(a), 1 <= 2.", "p(a). \x00",
            "p(a) :- missing(a).", "p(a) :- order(a,b).", "p(a). p(a,b).",
            "order(a).", "order(a) :- order(a).",
        ]:
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, "rules.pl:1"):
                compile_rules(text, order=1)

    def test_inputs_cannot_inject_unknown_predicates_clauses_or_variables(self):
        rules = compile_rules("available(X) :- item(X).", item=1)
        for fact in [("available", "book"), ("item",), ("item", True), ("item", "X"),
                     ("item", "a). available(a"), ("item", 1.5), ("item", "1")]:
            with self.subTest(fact=fact), self.assertRaises(ValueError):
                rules.infer([fact])

    def test_resource_exhaustion_never_returns_partial_results(self):
        for text in [
            "p(" + "9" * (logic.MAX_TOKEN + 1) + ").",
            "p(" + ",".join(["a"] * (logic.MAX_ARITY + 1)) + ").",
            "p(a) :- " + ",".join(["p(a)"] * (logic.MAX_BODY + 1)) + ".",
            "%" * (logic.MAX_SOURCE_BYTES + 1),
        ]:
            with self.assertRaises(ValueError):
                compile_rules(text)
        rules = compile_rules("b(X) :- a(X). c(X) :- b(X).", a=1)
        inputs = [("a", 1)]
        for limit in ("MAX_WORK", "MAX_FACTS"):
            with self.subTest(limit=limit), patch.object(logic, limit, 2), self.assertRaises(ValueError):
                rules.infer(inputs)
        closure = rules.infer(inputs)
        with patch.object(logic, "MAX_PROOF", 2), self.assertRaises(ValueError):
            logic.explain(("c", 1), closure)

    def test_long_proof_raises_a_controlled_limit_error(self):
        count = logic.MAX_PROOF + 1
        rules = compile_rules("p0(item)." + "".join(
            f"p{i}(X) :- p{i - 1}(X)." for i in range(1, count)
        ))
        closure = rules.infer([])
        self.assertEqual(len(closure), count)
        with self.assertRaisesRegex(ValueError, "proof length"):
            logic.explain((f"p{count - 1}", "item"), closure)
