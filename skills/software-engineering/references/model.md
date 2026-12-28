# Model and rule reference

This format applies only to the finite Prolog verification path. Generate declarations from confirmed requirements. The identifiers below illustrate syntax only. Model one subject class per workspace. Related objects have types and identities. Use an aggregate as the subject when one workflow spans several objects. A field can represent an observed fact about a related object when its meaning and source are explicit. Record anything the finite model cannot express as a coverage gap.

## Declare structure

Use ground declarations in `model.pl`.

| Declaration | Meaning |
| --- | --- |
| `subject(order).` and `instance(order, order1).` | Subject type and registered test entity |
| `state(open).` and `action(ship).` | One state and one possible attempt |
| `transition(open, ship, shipped).` | Permitted edge for an accepted action. Declare self-loops too. |
| `changes(pay, payment).` | Every accepted payment must change this field. Use for any required change to a field, role or state. |
| `domain(amount, 100).` | One allowed value of a required scalar field. Repeat for all values. |
| `role(buyer, customer, 1, 1).` and `instance(customer, alice).` | Outgoing association, target type, inclusive minimum and maximum, and a possible target |

The verifier generates `diagrams/classes.puml` and `diagrams/states.puml` from these declarations. Edit the declarations and regenerate the views. No rendering service is needed. Model every observable attribute whose preservation matters. For money use integer minor units. For timestamps choose a documented integer scale and business time zone.

## Express policies

Use period-terminated facts and positive Horn clauses in `rules.pl`. Use lowercase identifiers like `open_order`, integers with an optional minus sign, uppercase-initial variables, commas for conjunction, separate clauses for alternatives and `%` comments. Variables in the head need positive bindings in the body. Comparisons accept already bound operands. Use `=` and `\=` for equality and inequality, and `<`, `=<`, `>`, `>=` for integer ordering. Use only flat predicates with at least one argument. There are no calls to external code, functors, negation by failure, cut, arithmetic generators or directives.

Each inference starts fresh. The input predicates below and all structural declarations are reserved. Positive recursion computes a finite least fixed point. Helpers may infer intermediate facts.

| Input | Meaning |
| --- | --- |
| `entity(E)`, `current(S)`, `field(Key, Value)` | Subject ID, current state, scalar attribute |
| `link(Role, Target)`, `count(Role, N)` | One link or the exact size of a complete role list, including zero |
| `attempt(Action)`, `step(N)` | Current operation and one-based step |
| `prior(N, Action, Decision)` | Earlier attempt and predicted decision in this trace, including rejections |

Use a literal policy ID as the first output argument. Put each ID in the independent inventory. Use literal field and role names in output heads. Every ID, output kind and effect target must be exercised in a fully modeled trace. Give distinct obligations separate IDs so that one cannot mask another.

| Output | Meaning |
| --- | --- |
| `decision(br001, deny)` | Reject and preserve every declared observable |
| `decision(br002, allow)` | Accept and take a declared edge for this state and action |
| `effect(br003, payment, paid)` | Set a scalar on acceptance. Use `state` as the key to select among multiple edges. |
| `attach(br004, buyer, alice)` or `detach(br005, buyer, alice)` | Add a missing link or remove an existing link on acceptance |
| `invariant(br006, ok)` or `invariant(br006, broken)` | Evaluate a snapshot property on the initial state and after every step, independently of attempts or history |

Each attempt requires exactly one decision value. Multiple policies can agree. Unchanged fields and links are part of the contract. Confirm this assumption or record a pending question. A unique accepted edge determines the next state unless explicitly selected. Conflicting decisions, incompatible effects, missing edges, or an invariant without exactly `ok` block the model. Use separate IDs for invariants and action policies.

Declare mandatory changes in the model independently of their implementation in the rules. For example, `changes(renew, renewals).` catches a missing increment when a renewal is accepted. For a finite counter, enumerate successors such as `successor(0, 1).` and `successor(1, 2).` and join them in an effect rule. Cross-check the exact increment against the original examples. A changed value alone cannot establish that the increment was one.

For a threshold with exceptions, give each branch positive grounds. Include equality and the immediately adjacent valid inputs. Never infer the complement of a policy from a failed lookup or the order of its clauses.

## Define the finite scope

Generate `scenarios.json` from the actual constraints. Provide exactly three top-level properties.

- `policies` maps each ID to the corresponding business statement. Keep this inventory independent of which rules fired. Use `pending` for unresolved questions, an empty list when none remain.
- `processes` contains one or more uniquely named processes. Give each a registered `entity`, complete `initial` choices, a nonempty `actions` list and a `depth` from 1 through 16. Every modeled action must appear in at least one process.
- In `initial`, list alternatives for `state` and each field, or use `"*"` for its entire declared domain. For each role supply alternatives as complete lists of IDs, for example `[[], ["alice"], ["bob"]]`. Use separate processes for correlated inputs. Never use an empty list of links as a substitute for unknown data.

The verifier takes the Cartesian product of the initial choices and explores every action sequence of lengths 1 through depth, including repeated and denied operations. Include values below, at and above a threshold, relevant exceptions and negative attempts. Compare the calculated results with the written examples. An exhaustive run covers only the listed choices and bounds.

## Resource limits

A run explores up to 2,000 traces and 10,000 total attempted steps. Each input file is limited to 1 MiB. The evaluator accepts up to 10,000 clauses per file, 128 characters per token, 32 arguments per predicate and 64 conjuncts per rule. Each inference is limited to 10,000 facts and 250,000 work units. A proof has at most 1,000 lines. The run allows 16 MiB of predicted snapshot and proof text. A reached limit prevents full verification. If splitting a scope into smaller runs, retain the original coverage obligations and report any missing combinations.
