# Checking a change

Choose a check that could distinguish the intended behavior from a plausible mistake. Use the sections relevant to the task.

## Locate the first disagreement

Reduce a failure to a concrete input, starting state, expected outcome, and observed outcome. Find a nearby case that works. Keep other inputs fixed while changing the condition that might explain the difference.

Suppose a library dashboard counts two overdue loans while the reminder job selects one. Both should use April 10 as the reporting date. Use a small fixture with stable identifiers.

| Loan | Due | Returned | Overdue on April 10 |
| --- | --- | --- | --- |
| A | April 9 | Still out | Yes |
| B | April 10 | Still out | No |
| C | April 9 | April 10 | No |
| D | April 11 | Still out | No |

Compare the selected identifiers before counting. The extra record tells you which question to ask.

- **A and B** could mean the dashboard includes the due date itself. Check the date each caller actually passed. If both used April 10, inspect the comparison. If one used April 11, inspect how the reporting date was derived.
- **A and C** points toward the return status. Check whether the query filtered returned items and whether the adapter preserved the return date.
- **A twice** suggests that a join or repeated input multiplied a loan. Check the rows before aggregation. Counting distinct IDs could conceal a faulty join.

Fix the earliest step that violates the contract. If the failure cannot be reproduced, report what the evidence rules out, what remains uncertain, and the next observation that would separate the remaining explanations.

## Choose a test that can catch the mistake

| What could break | Where to check | Observable result |
| --- | --- | --- |
| The date comparison changes | Focused rule test with a fixed date | Only A qualifies. Exercise each row independently so two mistakes cannot cancel out in the total. |
| The query drops a filter or multiplies rows | Local integration test using the project's storage adapter | The aggregate is one. Adding a second related row for A leaves it at one. |
| A producer changes the shape of a renewal response | Contract test using a representative serialized response and the [TypeScript decoder](typescript.md) | A refusal retains its reason. A malformed success fails validation. |
| Cancellation looks like a missing loan | Exercise the [C# query](csharp.md) with a canceled read | Cancellation reaches the caller. A completed read with no active loan returns false. |
| A caller concatenates a filter into SQL | Call a [SQL procedure](sql.md) with a bound text value that contains quotes | The input is treated as data. The statement shape stays the same. |
| A renewal succeeds but the dashboard stays stale | Exercise the flow through the existing application entry points | Renew A past April 10, reload the dashboard, and expect zero overdue loans. |

Keep the component responsible for the suspected mistake in the test. A stub returning a prepared count cannot catch a join error. If the real boundary is unavailable, state which part the substitute leaves unchecked.

## Review the effect on callers

Read the changed path with its callers and tests. For a diff review, distinguish regressions introduced by the patch from pre-existing concerns. Follow the risks supported by the change.

- **Access and data.** When moving a query, check that it still respects the caller's scope. A branch-specific report should exclude another branch's loans even when both have the same due date.
- **Failure and retry.** When an operation writes state, consider what the caller observes if the write succeeds but the reply is lost. If the same renewal can be retried, verify that one request cannot extend a loan twice.
- **Work per request.** When moving a lookup inside a loop, compare the number of reads for one item and a batch. Distinguish an observed increase in reads from an unmeasured claim about latency.
- **Compatibility.** If a response or stored value changes shape, follow an existing consumer through the new path. Check older data when it can still be read.

Lead with findings that affect users or stored data. Give the location, triggering case, consequence, and a focused correction with a way to verify it. Label assumptions and keep optional simplifications separate. If no defect is supported, say so and identify any meaningful gap in verification.

### Example review comment on the [Python predicate](python.md)

> In `is_overdue`, changing `due_on < today` to `due_on <= today` sends a reminder on the last valid day. Keep the strict comparison and add a case for an outstanding loan due today. The reminder list should exclude it.
