"""Positive, function-free Horn clauses over atoms and integers."""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
import operator
import re

Value = str | int
Fact = tuple[Value, ...]  # The predicate is first. Patterns may also contain variables.
Bindings = dict[str, Value]

MAX_SOURCE_BYTES = 1_048_576
MAX_TOKEN = 128
MAX_ARITY = 32
MAX_BODY = 64
MAX_FACTS = 10_000
MAX_WORK = 250_000
MAX_PROOF = 1_000

ATOM = re.compile(r"[a-z][a-z0-9_]*")
VARIABLE = re.compile(r"[A-Z][a-zA-Z0-9_]*")
INTEGER = re.compile(r"-?[0-9]+")
TOKEN = re.compile(r"[ \t\r]+|%.*|:-|\\=|=<|>=|-?[0-9]+|[a-zA-Z][a-zA-Z0-9_]*|.")
COMPARISONS = {"=": operator.eq, r"\=": operator.ne, "<": operator.lt,
               "=<": operator.le, ">": operator.gt, ">=": operator.ge}


@dataclass(frozen=True)
class Clause:
    head: Fact
    body: tuple[Fact, ...]
    source: str
    line: int

    @property
    def location(self) -> str:
        return f"{self.source}:{self.line}"


def _tokens(text, source):
    line = 1
    for line, content in enumerate(text.split("\n"), 1):
        for match in TOKEN.finditer(content):
            token = match.group()
            if token[0] in " \t\r%":
                continue
            if len(token) > MAX_TOKEN:
                raise ValueError(f"{source}:{line}: token too long")
            yield token, line
    yield "", line


def _atom(value) -> bool:
    return isinstance(value, str) and len(value) <= MAX_TOKEN and ATOM.fullmatch(value) is not None


def _variable(value) -> bool:
    return isinstance(value, str) and VARIABLE.fullmatch(value) is not None


class _Parser:
    def __init__(self, text, source):
        self.source = source
        self.tokens = _tokens(text, source)
        self.token, self.line = next(self.tokens)

    def take(self):
        token = self.token
        self.token, self.line = next(self.tokens)
        return token

    def expect(self, token):
        if self.token != token:
            raise ValueError(f"{self.source}:{self.line}: expected {token!r}")
        self.take()

    def term(self):
        if INTEGER.fullmatch(self.token):
            return int(self.take())
        if ATOM.fullmatch(self.token) or VARIABLE.fullmatch(self.token):
            return self.take()
        raise ValueError(f"{self.source}:{self.line}: expected atom, integer or variable")

    def literal(self, name):
        self.expect("(")
        args = [self.term()]
        while self.token == ",":
            if len(args) >= MAX_ARITY:
                raise ValueError(f"{self.source}:{self.line}: predicate arity limit exceeded")
            self.take()
            args.append(self.term())
        self.expect(")")
        return (name, *args)

    def condition(self):
        left = self.term()
        if self.token == "(" and _atom(left):
            return self.literal(left)
        if self.token not in COMPARISONS:
            raise ValueError(f"{self.source}:{self.line}: expected literal or comparison")
        op = self.take()
        right = self.term()
        if op not in ("=", r"\=") and (_atom(left) or _atom(right)):
            raise ValueError(f"{self.source}:{self.line}: ordering requires integers")
        return op, left, right

    def clause(self):
        line = self.line
        if not ATOM.fullmatch(self.token):
            raise ValueError(f"{self.source}:{line}: expected predicate name")
        head = self.literal(self.take())
        body = []
        bound = set()
        if self.token == ":-":
            self.take()
            while True:
                if len(body) >= MAX_BODY:
                    raise ValueError(f"{self.source}:{line}: rule length limit exceeded")
                condition = self.condition()
                variables = {arg for arg in condition[1:] if _variable(arg)}
                if condition[0] in COMPARISONS:
                    if not variables <= bound:
                        raise ValueError(f"{self.source}:{line}: unbound comparison variable")
                else:
                    bound.update(variables)
                body.append(condition)
                if self.token != ",":
                    break
                self.take()
        self.expect(".")
        if any(_variable(arg) and arg not in bound for arg in head[1:]):
            raise ValueError(f"{self.source}:{line}: unbound head variable")
        return Clause(head, tuple(body), self.source, line)


def parse(text: str, source: str) -> list[Clause]:
    if len(text.encode("utf-8")) > MAX_SOURCE_BYTES:
        raise ValueError(f"{source}: source size limit exceeded")
    parser = _Parser(text, source)
    clauses = []
    while parser.token:
        if len(clauses) >= MAX_FACTS:
            raise ValueError(f"{source}: clause count limit exceeded")
        clauses.append(parser.clause())
    return clauses


def format_fact(fact: Fact) -> str:
    if fact[0] in COMPARISONS:
        return f"{fact[1]} {fact[0]} {fact[2]}"
    return f"{fact[0]}({', '.join(map(str, fact[1:]))})"


@dataclass(frozen=True)
class Proof:
    location: str
    premises: tuple[Fact, ...] = ()


def explain(fact: Fact, closure: dict[Fact, Proof]) -> list[str]:
    """Emit a first proof in dependency order, sharing repeated premises."""
    lines = []
    seen = set()
    stack = [(fact, False)]
    remaining = MAX_PROOF
    while stack:
        current, expanded = stack.pop()
        if current in seen:
            continue
        if current not in closure:
            raise ValueError("no proof for requested fact")
        proof = closure[current]
        if not expanded:
            remaining -= 1
            if remaining < 0:
                raise ValueError("proof length limit exceeded")
            stack.append((current, True))
            stack.extend((p, False) for p in reversed(proof.premises) if p[0] not in COMPARISONS)
            continue
        line = f"{proof.location}: {format_fact(current)}"
        if proof.premises:
            line += " :- " + ", ".join(map(format_fact, proof.premises))
        lines.append(line + ".")
        seen.add(current)
    return lines


def _ground(pattern: Fact, bindings: Bindings) -> Fact:
    return tuple(bindings.get(term, term) for term in pattern)


def _match(pattern: Fact, fact: Fact, bindings: Bindings) -> Bindings | None:
    result = bindings.copy()
    for term, value in zip(pattern[1:], fact[1:]):
        if _variable(term):
            if result.setdefault(term, value) != value:
                return None
        elif term != value:
            return None
    return result


class _Evaluation:
    def __init__(self):
        self.closure: dict[Fact, Proof] = {}
        self.relations = defaultdict(list)
        self.remaining = MAX_WORK

    def spend(self):
        self.remaining -= 1
        if self.remaining < 0:
            raise ValueError("inference work limit exceeded")

    def add(self, fact, proof):
        if fact in self.closure:
            return
        if len(self.closure) >= MAX_FACTS:
            raise ValueError("inference fact limit exceeded")
        self.closure[fact] = proof
        self.relations[fact[0]].append(fact)

    def matches(self, rule, index, bindings):
        # Recursion is limited to the number of conditions in one clause.
        if index == len(rule.body):
            yield bindings
            return
        condition = rule.body[index]
        name = condition[0]
        if name in COMPARISONS:
            self.spend()
            op, left, right = _ground(condition, bindings)
            if op not in ("=", r"\=") and not (isinstance(left, int) and isinstance(right, int)):
                raise ValueError(f"{rule.location}: ordering requires integers")
            if COMPARISONS[op](left, right):
                yield from self.matches(rule, index + 1, bindings)
            return

        candidates = self.relations[name]
        # Newly derived facts can extend the same relation during a recursive join.
        for position in range(len(candidates)):
            self.spend()
            result = _match(condition, candidates[position], bindings)
            if result is not None:
                yield from self.matches(rule, index + 1, result)


class Program:
    def __init__(self, clauses: list[Clause], inputs: dict[str, int]):
        self.inputs = inputs.copy()
        signatures = inputs.copy()
        for name, arity in inputs.items():
            if not _atom(name) or type(arity) is not int or not 1 <= arity <= MAX_ARITY:
                raise ValueError("invalid input signature")
        self.rules = []
        self.constants = []
        for clause in clauses:
            name = clause.head[0]
            arity = len(clause.head) - 1
            if name in inputs:
                raise ValueError(f"{clause.location}: cannot redefine input {name}")
            if signatures.setdefault(name, arity) != arity:
                raise ValueError(f"{clause.location}: inconsistent arity for {name}")
            if clause.body:
                self.rules.append(clause)
            else:
                self.constants.append(clause)
        for rule in self.rules:
            for condition in rule.body:
                name = condition[0]
                if name in COMPARISONS:
                    continue
                if name not in signatures:
                    raise ValueError(f"{rule.location}: undefined predicate {name}")
                if signatures[name] != len(condition) - 1:
                    raise ValueError(f"{rule.location}: wrong arity for {name}")

    def infer(self, facts: Iterable[Fact]) -> dict[Fact, Proof]:
        """Compute a fresh least fixed point. No facts persist between cases."""
        evaluation = _Evaluation()
        inputs = set()
        for fact in facts:
            evaluation.spend()
            if not isinstance(fact, tuple) or not fact or not _atom(fact[0]):
                raise ValueError("invalid input fact")
            if self.inputs.get(fact[0]) != len(fact) - 1:
                raise ValueError("unexpected input predicate or arity")
            for value in fact[1:]:
                if not _atom(value) and not (type(value) is int and len(str(value)) <= MAX_TOKEN):
                    raise ValueError("invalid input value")
            inputs.add(fact)
            if len(inputs) > MAX_FACTS:
                raise ValueError("input fact limit exceeded")
        for fact in sorted(inputs, key=format_fact):
            evaluation.add(fact, Proof("input"))
        for clause in self.constants:
            evaluation.add(clause.head, Proof(clause.location))

        while True:
            count = len(evaluation.closure)
            for rule in self.rules:
                evaluation.spend()
                for bindings in evaluation.matches(rule, 0, {}):
                    head = _ground(rule.head, bindings)
                    if head not in evaluation.closure:
                        premises = tuple(_ground(term, bindings) for term in rule.body)
                        evaluation.add(head, Proof(rule.location, premises))
            if len(evaluation.closure) == count:
                return evaluation.closure


def program(clauses: list[Clause], inputs: dict[str, int]) -> Program:
    return Program(clauses, inputs)
