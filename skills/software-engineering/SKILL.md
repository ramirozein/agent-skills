---
name: software-engineering
description: Discover business processes, stakeholders, roles, responsibilities, policies and permissions. Create value chains, RACI matrices, software diagrams, AWS, Azure and Google Cloud architecture views, and executable Python or Prolog validations. Use to explain a system, model a cloud or hybrid architecture, verify behavior against policy, implement policy-driven features such as login, or compare passwordless authentication options.
license: MIT
metadata:
  version: "2.2.0"
---

# Software engineering

Start from the user's question. Deliver a list when they ask for a list, an explanation when they ask how something works, and tested code when they ask for an implementation. Respond in the user's language. Work incrementally from evidence in the conversation, project, specifications and existing tests. Keep intended behavior distinct from observed behavior.

## Choose the deliverable

| User need | Procedure |
| --- | --- |
| Describe a business or module, list roles, discover relationships, policies or permissions | [Build the domain record](references/discovery.md). Return the known subset immediately and clarify consequential gaps. |
| Identify value, handoffs or accountability | [Value chain and RACI](references/discovery.md). Use the [diagram formats](references/diagrams.md) for visual output. |
| Explain an actual code path, design a workflow or draw a system | [Choose a notation and render the diagram](references/diagrams.md). A diagram alone requires no verifier or policy files. |
| Model where workloads run on AWS, Azure, Google Cloud or on-premises | [Cloud and hybrid architectures](references/cloud.md). Render the view with the [diagram formats](references/diagrams.md). |
| Turn requirements into repeatable checks or audit an implementation | [Build and run validations](references/verification.md). Distinguish model coverage, implementation evidence and gaps. |
| Recommend authentication options, verify access policy or implement sign-in | [Authentication and access](references/authentication.md). Follow the user's selected scope and the project's existing stack. |

These paths compose. Read only the relevant references. For example, verifying authentication uses the existing policies and the verification procedure. A role inventory does not require diagrams or test scaffolding.

## Build only what is known

1. Locate the applicable business vocabulary and source of authority. Trace a representative request to the observable result when explaining current software. If code and policy disagree, preserve both with their sources.
2. Record confirmed facts, proposed changes, conflicts and open questions separately. A job title establishes neither a responsibility nor an access right. A missing observation cannot establish a negative fact.
3. Ask the smallest concrete question whose answer changes a decision. Continue independent work while it is open. Reuse each answer in affected roles, rules, diagrams, tests and implementation without changing unrelated decisions.
4. For ongoing modeling, create or maintain `business-logic/specification.md` and `business-logic/diagrams/` in the target project. Use the [Python initializer](scripts/create.py) once if needed. It starts empty. Keep existing documents in place where they serve the same purpose. A one-off response or read-only review need not create files.

```sh
python3 -I -S /path/to/software-engineering/scripts/create.py .
```

Run the skill's rendering and verification tools with Python 3.10+ and its standard library. When the user chooses Prolog, generate the project's `.pl` files from confirmed requirements and pass them to the Python evaluator as data. Generate policies, examples and adapters only when the relevant facts are available. Never install packages, run remote scripts, add telemetry, or collect credentials, secrets or environment values.

## Implement and verify

When implementation is requested, trace each confirmed obligation to the project's actual decision point, affected callers and visible effects. Write a failing acceptance case where possible, implement the smallest complete change using existing conventions, and rerun the case and related regressions. Keep policy predictions independent of the code being tested. Preserve existing behavior outside the request. A missing permission decision must not turn into a new grant.

Report the result, scope, evidence, changed artifacts and unresolved decisions. Explain any counterexample with its input, expected outcome, observed outcome and reproduction command. State the limits of the checks. An audit or design request alone leaves application behavior unchanged.
