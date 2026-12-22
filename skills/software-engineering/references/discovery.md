# Discover a domain without inventing it

## Build an evidence record

Start with the boundary the user named. Search existing requirements, process documents and code for the same terms. A diagram or example supplied as a visual reference establishes presentation preferences only. Observed behavior is evidence about the implementation. A policy needs an authoritative source such as the business owner's statement or an accepted specification.

Use stable local IDs when records refer to one another. Maintain just the sections the work needs in the project's specification.

| Record | Capture when known |
| --- | --- |
| Stakeholder or role | Original name, aliases, scope, responsibilities, source and unresolved questions |
| Relationship | Named participants, direction, business verb, resource, scope, cardinality and evidence |
| Activity | Trigger, input, responsible performer, output, beneficiary and handoff |
| Policy | ID, source, applicability, required or prohibited outcome, exception, precedence, observable evidence and status |
| Permission | Principal or role, action, resource, tenant or ownership restrictions, conditions and authorizing policy ID |

Distinguish a stakeholder who cares about an outcome, a participant who does work and a role enforced by software. Keep the original labels until the user confirms aliases. Do not infer a reporting hierarchy from titles. Separate ability, permission, obligation and accountability. A requirement to monitor an operation alone cannot authorize approval, reversal or export.

Use **confirmed**, **observed**, **proposed**, **conflicting** and **unknown** deliberately. Never turn a proposal or an example into a confirmed rule. If two sources disagree, identify the exact case where decisions diverge and ask which rule applies. Preserve the rest of the model. When a source changes, recheck affected diagrams, permissions, tests and code paths.

## Ask useful questions

For a payments module where the user names a payments lead, a sales supervisor and a cashier, the confirmed relationship is that the three are identified stakeholders in that module. Return those names. Their operational roles and access remain unconfirmed. An unfinished list does not establish additional participants.

Ask “Who is responsible for monitoring payments?” when monitoring is the unresolved activity. If the answer identifies the cashier, record only that responsibility. Ask about scope or authority separately when it matters, for example “Which payments can the cashier see?” Avoid a questionnaire about every possible payment operation. If the request is simply to list roles, list known labels and flag unresolved distinctions briefly.

For a proposed policy, obtain the trigger, required outcome, exceptions and what would independently demonstrate compliance. “Only after approval” supplies a necessary condition. It does not say approval guarantees execution. Never resolve an ambiguity by copying a code path or favoring a broader permission.

## Value chain

Identify the recipient and the value delivered. Work backward through confirmed outputs and handoffs, then present primary activities in value-producing order. For each, name the input, transformation, output and recipient when known. Separate supporting capabilities shared by multiple stages. Include an owner or measure only with evidence. Keep upstream suppliers and downstream customers visible when relevant.

If order or scope is unknown, return a partial inventory and ask about the missing handoff. Draw only an established sequence. A value chain shows contributions to value. Branches, retries, parallel operations and exceptions belong in an accompanying activity diagram when requested.

## Responsibility matrix

Use the requested convention. For RACI, make rows specific activities or decisions and columns distinct roles. R performs the work, A owns the result, C gives input before the decision, I receives the outcome. AR means the same role is explicitly both accountable and responsible.

- Mark an unconfirmed cell with `?`. Reserve `-` for an explicit absence of responsibility. Never fill rows from seniority, job names or access logs.
- For a complete conventional row check for at least one R and exactly one A, including AR. Show missing owners, conflicting owners and segregation-of-duties questions. Preserve conflicting claims in the text record until resolved.
- A RACI matrix is not an access-control list. Build a separate permission mapping from confirmed policy. In particular, consult or inform assignments do not grant application access.

For a list or matrix, show a usable table in the response. When a visual or reusable artifact is requested, create editable sources and SVG with the [diagram guide](diagrams.md). Keep the same IDs and unresolved cells across all representations.
