---
name: code
description: Write, debug, refactor, or review readable code in any language. Use when implementing a feature, tracing a regression, choosing tests for a change, or simplifying responsibilities and dependencies with Clean Architecture, SOLID, and KISS.
license: MIT
icon: code
metadata:
  version: "1.5.0"
---

# Code

Make it easy for the next reader to find a rule, follow its consequences, and change it safely. Start with the simplest design that expresses the required behavior. Add structure when you can name the problem it solves today.

## Understand the change

- Trace a representative input from its caller to the result and any side effects. Read nearby tests and a similar implementation. Use the project's terminology, idioms, and existing boundaries.
- Identify what should change and what callers rely on, including error behavior, ordering, and persisted data. Preserve those contracts unless the task calls for changing them.
- For debugging, test selection, or code review, use the relevant section of [Checking a change](references/verification.md). For review-only requests, leave the code untouched.

## Choose the language guide

Read the guide for each language you are changing or reviewing. The examples use a library lending system to illustrate independent decisions. For other languages, apply the principles below using local idioms.

Check the project's build settings, runtime targets, and supported versions before choosing an idiom. A newer local compiler can accept code that fails on a supported target. For new code, prefer stable features that clarify intent or remove manual work. Keep compatibility with existing consumers and avoid changing build targets just to use newer syntax. When reporting verification, distinguish the versions actually tested from those inferred to work.

| Language | Design decision | Example |
| --- | --- | --- |
| [Rust](references/rust.md) | Borrowing, lifetimes, and absence | Find a copy without cloning it |
| [C#](references/csharp.md) | Constructor injection, service lifetimes, and cancellation | Check a loan in the branch's time zone |
| [Java](references/java.md) | Records, defensive copies, and invariants | Capture a reading list |
| [TypeScript](references/typescript.md) | Runtime validation and discriminated unions | Decode a renewal response |
| [C++](references/cpp.md) | Ownership, views, and typed errors | Retain a scanned copy code |
| [Python](references/python.md) | Explicit inputs, iterables, and time | Count overdue loans |
| [SQL](references/sql.md) | Procedures, triggers, and set-based queries | Count overdue loans without ad-hoc SQL |

## Make the code read in execution order

- Name values for their meaning. Replace vague names like `data` or `limit` with the role or unit that matters, such as `pending_loans` or `timeout_ms`. Use verbs for actions and predicates that read naturally in a condition.
- Keep the main path easy to scan. Handle exceptional cases early when that reduces nesting. Give a complicated condition a domain name or spell out the branches when each has a different consequence.
- Keep related steps together. Extract a function when its name explains a decision or hides a detail the caller can safely ignore. Inline a helper if readers must open it to understand an otherwise obvious step.
- Limit mutable state to the code that owns it. Make writes and failure paths visible. Catch an error where the caller can recover or translate it meaningfully, preserving the cause.
- Use comments to record a constraint, trade-off, or surprising reason. If a comment merely narrates an expression, try improving the names or the expression first.

## Keep decisions independent of delivery and storage

Apply Clean Architecture by checking which code depends on which details. A request handler can parse input and call a scheduling rule. The scheduling rule should work with dates and appointments even if the HTTP framework or database changes.

Translate external representations at the boundary. Enforce business invariants where the decision lives so every entry point gets the same answer. Keep I/O in the surrounding workflow when possible. A function and its caller can provide this separation in one file.

When a change crosses a module boundary, compare the simplest local edit with the proposed abstraction. Check which callers need to change, where failures surface, and how each option can be tested. For a consequential decision, explain the constraint that decided it, the cost accepted, and what evidence would justify revisiting it.

## Use SOLID to diagnose specific problems

| Principle | Signal in the code | Smallest useful response |
| --- | --- | --- |
| Single responsibility | A policy change and a display change both require editing the same routine. | Separate the decision from the formatting. Keep steps that change together close together. |
| Open/closed | Adding another supported format requires edits to the same branching logic in several places. | Centralize format selection. Introduce interchangeable handlers if each format has independent behavior. |
| Liskov substitution | A caller must identify the implementation to know whether a missing record returns an empty result or raises an error. | Define the promised outcome and check it against every implementation. Split the contracts if the guarantees differ. |
| Interface segregation | A test double for a read-only report has to implement unused write operations. | Expose only the lookup capability the report needs. |
| Dependency inversion | Testing a business rule requires a database connection. | Pass in the needed values. If the rule must request data, define a narrow operation in the caller's terms and supply its implementation from outside. |

Use KISS to decide when to stop. Keep a local conditional if the alternatives are few and change together. Share duplicated logic when it represents the same rule and a correction belongs in every use. Leave similar expressions independent when they answer different questions.

## Decide what to refactor

Prioritize code that has caused recurring defects, forces coordinated edits, or prevents a meaningful test. Use evidence from the affected paths. If a cleanup would obscure the behavior change, separate the edits and verify each independently. Leave unrelated cleanup out of the patch.

A library considers a loan overdue only after its due date and only while the item is still out. If a reminder job and a dashboard both process loan records in memory, share a predicate that receives the relevant dates. Each caller owns its clock, storage access, and output.

A report of items **returned late** compares the return date with the due date and deserves its own rule. A mode flag on the overdue predicate would make the two meanings harder to distinguish.

If the dashboard already counts millions of loans in storage, moving every row into memory to reuse the predicate could make the report impractical. Keep the aggregate close to the data and run the same examples against both implementations to prevent drift.

## Verify the result

- For a bug, demonstrate the failure before the fix when feasible and rerun the same case afterward. For a refactor, capture observable behavior before moving code. For a feature, exercise the new outcome and the boundary most likely to be misread.
- When a public contract changes, check existing callers and update affected examples or documentation. Explain any migration step a caller needs.
- Run the relevant local tests and project checks. Inspect the diff for accidental contract changes, unrelated cleanup, and abstractions that only forward calls. Report what changed, what passed, and what remains unverified.
