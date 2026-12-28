---
name: database
description: Design, review, or change SQL and NoSQL stores. Use when modeling a schema, normalizing tables, writing procedures or triggers, or choosing document, key-value, wide-column, or graph layouts.
license: MIT
icon: database
metadata:
  version: "1.0.0"
---

# Database

Keep each fact in one place that every writer can trust, and shape reads around the questions the product actually asks. Match the engine, dialect, and naming already used by the project. When the project has no convention, use the Fintech examples in the references.

## Understand the store

- Identify the engine, version, and migration workflow before writing schema or queries. Procedure, trigger, index, and type syntax differ across PostgreSQL, SQL Server, MySQL, SQLite, and each NoSQL family.
- Trace a representative write and a representative read. Record the invariants that every writer must obey, the questions each caller asks, and the identifiers those callers already hold.
- Preserve existing contracts unless the task changes them: keys, uniqueness, money units, time zones, soft-delete flags, and audit columns.
- For a review, explain the modeling problem and the smallest correction. Leave stored data unchanged unless the task asks for a migration.

## Choose the modeling path

| Store | Design decision | Reference |
| --- | --- | --- |
| Relational SQL | Normalize catalogs, operations, and relations; keep writes behind procedures and triggers | [Normalization](references/normalization.md) and [SQL](references/sql.md) |
| Document | Embed data that is read together; reference data that changes on its own | [NoSQL](references/nosql.md) |
| Key-value | Name keys for the lookup; give ephemeral values an explicit TTL | [NoSQL](references/nosql.md) |
| Wide-column | Choose the partition key from the query; keep one table per access path | [NoSQL](references/nosql.md) |
| Graph | Store ownership and counterparties as edges; walk relationships instead of joining copies | [NoSQL](references/nosql.md) |

These paths compose. A payments product can keep the ledger in SQL, cache a session token in a key-value store, and walk shared devices in a graph. Read only the references that match the engines in scope.

## Apply shared rules

- Store money as integer minor units with an explicit currency. Do not persist a floating-point amount.
- Accept timestamps and reporting dates from the caller. Do not let a procedure, trigger, or document writer read the clock when a batch must reuse one instant.
- Bind every caller-supplied value. Never build a table name, collection, key, filter, or identifier by concatenating input.
- Keep secrets, full card numbers, and raw credentials out of examples, logs, and stored documents. Use placeholders such as `tok_example` and `acct_example`.
- Give catalog rows stable codes. Copy a catalog label into a read model only when that copy is a snapshot the reader is allowed to see after the catalog changes.
- Mark inactive rows with `Active` when the project uses soft delete. Filter inactive rows in the procedure or query that owns the business rule.
- Record `CreatedAt`, `CreatedBy`, `ModifiedAt`, and `ModifiedBy` on operational and relation rows when the project already audits writes that way.

## Design the change

1. Name the business objects and the questions they must answer. Separate catalogs, operational records, and many-to-many links.
2. For SQL, take the starting row through [normalization](references/normalization.md) until every non-key column depends on the key, the whole key, and nothing but the key. Put each operation in a [procedure](references/sql.md) and each write-time invariant in a trigger.
3. For NoSQL, start from the access path in [NoSQL](references/nosql.md). Duplicate a value only when the read cannot afford a second lookup, and name the writer that keeps the copy current.
4. Write the migration or collection change in the project's existing workflow. Backfill copies before switching readers. Keep the previous shape until every caller has moved.

## Verify the result

- Exercise the invariant that the change claims to protect, including a rejected write and a successful write. Use a fixed reporting date when the rule depends on time.
- Confirm that a bound value containing quotes or comment markers is treated as data. Confirm that a second related row does not multiply a count.
- For a NoSQL copy, update the source and show whether the reader is supposed to see the old snapshot or the new value.
- Report the engine and version actually used, the cases that passed, and any path that remains unverified.
