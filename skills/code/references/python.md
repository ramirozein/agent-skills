# Python

## Keep dependencies and data explicit

Check `requires-python` and the versions used by the project's tests. When inspecting annotations on Python 3.14+, account for deferred evaluation. Use `annotationlib.get_annotations` with a format appropriate to the task if runtime introspection is needed. Ordinary typed functions require no introspection.

- Start with a function when the operation needs only its arguments. Use a dataclass when several callers share a named value with stable fields. Introduce a protocol when callers need a specific capability from interchangeable objects.
- Give easily confused parameters descriptive names and consider keyword-only arguments. Type annotations document expectations. Validate external data where it enters the application.
- Accept an `Iterable` for a single pass. Request a sequence if indexing or repeated traversal is essential. Avoid consuming a generator to count or inspect it before the actual work.
- Catch specific exceptions around the operation that can raise them. Preserve the cause with `raise ... from ...` when translating an error. Use a context manager for resources the function opens.

## Count overdue loans

The storage adapter has already converted dates. The dashboard needs a count and the reminder job needs the same decision for individual loans. A report uses one calendar date throughout the batch. Keyword-only fields keep the two dates distinct at construction.

```python
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True, kw_only=True)
class Loan:
    due_on: date
    returned_on: date | None


def is_overdue(loan: Loan, *, today: date) -> bool:
    return loan.returned_on is None and loan.due_on < today


def count_overdue(loans: Iterable[Loan], *, today: date) -> int:
    return sum(1 for loan in loans if is_overdue(loan, today=today))
```

Both callers already have a `Loan`, so the predicate accepts that value directly. The caller supplies the reporting date. If the original loop reads `date.today()` for each row, moving that read outside the loop changes what happens across midnight. Preserve the original timing during a refactor unless a single reporting date is part of the requirement.

## Prepare reminders in bounded batches

In Python 3.12+, `itertools.batched` lets a caller consume a generator in groups without materializing the entire report. Keep the final partial group. Python 3.13 added `strict=True` for cases where an incomplete group is invalid.

```python
from collections.abc import Iterator
from itertools import batched


def reminder_batches(
    loans: Iterable[Loan], *, today: date, size: int
) -> Iterator[tuple[Loan, ...]]:
    overdue = (loan for loan in loans if is_overdue(loan, today=today))
    return batched(overdue, size)
```

## Check the contract

Pass a generator with one outstanding loan due yesterday, one due today, and one already returned. Expect a count of one. Check an empty iterator and a future due date. With three overdue items and a batch size of two, expect groups of two and one. Use a fixed date so the tests can run without patching the system clock.
