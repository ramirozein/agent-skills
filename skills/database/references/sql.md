# SQL

## Keep SQL behind procedures and triggers

Check the database engine, version, and the project's migration workflow before writing SQL. Procedure, function, and trigger syntax differ across PostgreSQL, SQL Server, MySQL, and SQLite. Match the dialect already used by the schema.

Application code must not send ad-hoc SQL. Concatenated or interpolated statements invite SQL injection, and queries scattered through callers are hard to optimize as a set. Put each operation in a stored procedure, and put write-time invariants in a trigger. Call those objects with bound parameters.

- Give the application permission to execute the procedures it needs. Keep table access on the database role that owns those procedures when the project already uses that split.
- Bind every caller-supplied value. Never build a procedure name, filter, or identifier by concatenating input. If a procedure must assemble SQL, use the engine's parameterized dynamic SQL and quote identifiers separately from values.
- Write set-based statements. Filter and aggregate in the database. Return only the columns the caller uses. Avoid per-row round trips.
- Keep predicates sargable. Compare columns directly so an index can apply. A partial index for unsettled installments can serve the overdue count when the engine supports it.
- Name procedures, parameters, and CTEs for the business operation. List columns explicitly. Use a trigger for a rule that every insert or update must obey, and keep that trigger small enough to reason about.

If the engine has no stored procedures, keep SQL in the project's migration-managed views and triggers, and still keep concatenated SQL out of application code.

Use the normalized names from [Normalization](normalization.md). Quote mixed-case identifiers when the engine folds unquoted names.

## Count overdue installments

An installment is overdue only after its due date and only while it is still unsettled. The dashboard and the reminder job both need that decision as of one reporting date. The application calls a procedure; it does not query `tbl_ope_LoanInstallment` itself.

This PostgreSQL example keeps the comparison in one place:

```sql
CREATE OR REPLACE FUNCTION count_overdue_installments(p_today date)
RETURNS integer
LANGUAGE sql
STABLE
AS $$
    SELECT COUNT(*)::integer
    FROM "tbl_ope_LoanInstallment"
    WHERE "Installment_SettledOn" IS NULL
      AND "Installment_DueOn" < p_today
      AND "Installment_Active" = TRUE;
$$;
```

`Installment_DueOn < p_today` leaves an installment due on the reporting date off the overdue list. Wrapping `Installment_DueOn` in a function would hide the column from a plain index. The caller supplies `p_today`; the procedure does not read the clock, so a batch can reuse one date.

The adapter invokes `count_overdue_installments` with a bound date. An account number, customer identifier, or sort key from the caller follows the same rule.

## Reject an impossible settlement

A settlement date before the posting date is invalid on every write path, including a manual correction. Enforce that invariant with a trigger so a second client cannot skip it.

```sql
CREATE OR REPLACE FUNCTION reject_settlement_before_posting()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    IF NEW."LedgerEntry_SettledOn" IS NOT NULL
       AND NEW."LedgerEntry_SettledOn" < NEW."LedgerEntry_PostedOn" THEN
        RAISE EXCEPTION 'LedgerEntry_SettledOn cannot precede LedgerEntry_PostedOn';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER ledger_reject_settlement_before_posting
BEFORE INSERT OR UPDATE OF "LedgerEntry_PostedOn", "LedgerEntry_SettledOn"
ON "tbl_ope_LedgerEntry"
FOR EACH ROW
EXECUTE PROCEDURE reject_settlement_before_posting();
```

Keep side effects that callers must observe, such as sending a reminder, out of the trigger. Those belong in the workflow that already owns the clock and the output.

## Check the contract

Use a small fixture with stable identifiers. On April 10, `count_overdue_installments` should return 1.

| Installment | Due | Settled | Overdue on April 10 |
| --- | --- | --- | --- |
| A | April 9 | Still open | Yes |
| B | April 10 | Still open | No |
| C | April 9 | April 10 | No |
| D | April 11 | Still open | No |

An installment due that day, a settled installment, and a later due date stay out of the count. Adding a second related row for the overdue installment must not raise the count. Call a procedure that accepts an account number with a bound value containing quotes or comment markers, and confirm the input is treated as data. Insert or update a row whose `LedgerEntry_SettledOn` precedes `LedgerEntry_PostedOn` and expect the trigger to reject it. Apply the same cases on the project's engine if it is not PostgreSQL, using that dialect's procedure and trigger syntax.
