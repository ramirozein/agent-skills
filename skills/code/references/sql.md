# SQL

## Keep SQL behind procedures and triggers

Check the database engine, version, and the project's migration workflow before writing SQL. Procedure, function, and trigger syntax differ across PostgreSQL, SQL Server, MySQL, and SQLite. Match the dialect already used by the schema.

Application code must not send ad-hoc SQL. Concatenated or interpolated statements invite SQL injection, and queries scattered through callers are hard to optimize as a set. Put each operation in a stored procedure, and put write-time invariants in a trigger. Call those objects with bound parameters.

- Give the application permission to execute the procedures it needs. Keep table access on the database role that owns those procedures when the project already uses that split.
- Bind every caller-supplied value. Never build a procedure name, filter, or identifier by concatenating input. If a procedure must assemble SQL, use the engine's parameterized dynamic SQL and quote identifiers separately from values.
- Write set-based statements. Filter and aggregate in the database. Return only the columns the caller uses. Avoid per-row round trips.
- Keep predicates sargable. Compare columns directly so an index can apply. A partial index for outstanding loans can serve the overdue count when the engine supports it.
- Name procedures, parameters, and CTEs for the business operation. List columns explicitly. Use a trigger for a rule that every insert or update must obey, and keep that trigger small enough to reason about.

If the engine has no stored procedures, keep SQL in the project's migration-managed views and triggers, and still keep concatenated SQL out of application code.

## Count overdue loans

A loan is overdue only after its due date and only while the copy is still out. The dashboard and the reminder job both need that decision as of one reporting date. The application calls a procedure; it does not query `loans` itself.

This PostgreSQL example keeps the comparison in one place:

```sql
CREATE OR REPLACE FUNCTION count_overdue_loans(p_today date)
RETURNS integer
LANGUAGE sql
STABLE
AS $$
    SELECT COUNT(*)::integer
    FROM loans
    WHERE returned_on IS NULL
      AND due_on < p_today;
$$;
```

`due_on < p_today` leaves a loan due on the reporting date off the overdue list. Wrapping `due_on` in a function would hide the column from a plain index. The caller supplies `p_today`; the procedure does not read the clock, so a batch can reuse one date.

The adapter invokes `count_overdue_loans` with a bound date. A copy code, branch identifier, or sort key from the caller follows the same rule.

## Reject an impossible return

A return date before the loan date is invalid on every write path, including a manual correction. Enforce that invariant with a trigger so a second client cannot skip it.

```sql
CREATE OR REPLACE FUNCTION reject_return_before_loan()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    IF NEW.returned_on IS NOT NULL
       AND NEW.returned_on < NEW.borrowed_on THEN
        RAISE EXCEPTION 'returned_on cannot precede borrowed_on';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER loans_reject_return_before_loan
BEFORE INSERT OR UPDATE OF borrowed_on, returned_on ON loans
FOR EACH ROW
EXECUTE PROCEDURE reject_return_before_loan();
```

Keep side effects that callers must observe, such as sending a reminder, out of the trigger. Those belong in the workflow that already owns the clock and the output.

## Check the contract

Load the fixture from [Checking a change](verification.md). On April 10, `count_overdue_loans` should return 1. A loan due that day, a returned loan, and a later due date stay out of the count. Adding a second related row for the overdue loan must not raise the count. Call a procedure that accepts a copy code with a bound value containing quotes or comment markers, and confirm the input is treated as data. Insert or update a row whose `returned_on` precedes `borrowed_on` and expect the trigger to reject it. Apply the same cases on the project's engine if it is not PostgreSQL, using that dialect's procedure and trigger syntax.
