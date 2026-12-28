# NoSQL

Model each NoSQL family from the access path, not from a copied relational diagram. Keep the Fintech names from [Normalization](normalization.md) when a document, key, row, or node represents the same business object. Duplicate a catalog label only as a documented snapshot. When SQL remains the source of truth, update the SQL row first and then refresh the copy.

Use placeholders such as `cust_1001`, `acct_2001`, and `tok_example`. Do not store full card numbers, passwords, or raw secrets.

## Documents

Read the customer profile as one document. Embed contacts and the current KYC snapshot because the profile screen always needs them together. Keep ledger entries in their own collection because they grow without bound. Reference accounts by identifier instead of copying the balance onto the customer.

```json
{
  "_id": "cust_1001",
  "legalName": "Ada Cole",
  "taxId": "TAX-1001",
  "kyc": { "statusCode": "approved", "statusName": "Approved", "checkedAt": "2026-04-01T00:00:00Z" },
  "contacts": [
    { "kind": "email", "value": "ada@examplecorp.com" },
    { "kind": "phone", "value": "+15550100" }
  ],
  "accountIds": ["acct_2001", "acct_2002"],
  "active": true
}
```

`statusName` is a snapshot of the catalog label at the last KYC decision. A later catalog rename does not rewrite closed cases unless the product requires current labels everywhere.

Keep each ledger entry as its own document keyed by account and posting time:

```json
{
  "_id": "led_4001",
  "accountId": "acct_2001",
  "transactionTypeCode": "transfer_out",
  "amountMinor": 12500,
  "currencyCode": "USD",
  "postedOn": "2026-04-09",
  "settledOn": null,
  "active": true
}
```

Reject a write whose `settledOn` precedes `postedOn` in the same validation path that inserts the document. Count overdue installments with a query on `dueOn` and `settledOn`, using one reporting date supplied by the caller.

## Key-value

Use a key-value store for lookups that already know the key. Give every ephemeral value a TTL. Do not use this store as the ledger.

| Purpose | Key | Value | TTL |
| --- | --- | --- | --- |
| Session | `session:tok_example` | `{"userId":"user_5001","customerId":"cust_1001"}` | Remaining session lifetime |
| Idempotency | `idem:tr_3001` | `{"transferId":"tr_3001","status":"posted"}` | Retry window, such as 24 hours |
| Rate limit | `rate:user_5001:transfer` | Integer counter | Current window, such as 60 seconds |

Create the idempotency key before posting the transfer. A retry with the same key returns the stored result and does not post a second transfer. Bind the caller-supplied token or transfer identifier into the key; never concatenate an unchecked string into a command.

## Wide-column

Choose the partition key from the query. One table serves one access path. Do not join at read time.

To list an account's ledger for a statement period, partition by account and month, and cluster by posting time:

| account_id | period_code | posted_at | ledger_entry_id | amount_minor | settled_on |
| --- | --- | --- | --- | --- | --- |
| acct_2001 | 2026-04 | 2026-04-09T15:04:00Z | led_4001 | -12500 | null |

The partition key is `(account_id, period_code)`. A query that asks for every account in April needs a different table, keyed by period, because the first table cannot answer that question efficiently.

Keep installment due dates in a table partitioned for the overdue job, for example `(due_on)` clustered by `installment_id`, or accept a bounded scan of open periods. Document the chosen partition and the query it serves.

## Graphs

Store ownership and counterparties as edges. Walk the graph when the question is about a path, a shared device, or a cycle of transfers.

| Node | Identifier | Properties |
| --- | --- | --- |
| Customer | `cust_1001` | `legalName`, `active` |
| Account | `acct_2001` | `currencyCode`, `active` |
| Device | `dev_6001` | `fingerprint`, `active` |
| Transfer | `tr_3001` | `amountMinor`, `postedOn` |

| Edge | From | To | Meaning |
| --- | --- | --- | --- |
| `OWNS` | Customer | Account | The customer holds the account |
| `POSTED` | Account | Transfer | The source account posted the transfer |
| `PAID` | Transfer | Account | The destination account received the transfer |
| `USED` | Customer | Device | The customer signed in from the device |

A fraud walk starts at `cust_1001`, follows `USED` to a device, then follows `USED` backward to other customers who share that device. Keep balances and ledger amounts on the account or ledger node that owns them. Do not copy the balance onto every `OWNS` edge.

## Copies and sources of truth

| Fact | Source of truth | Allowed copy |
| --- | --- | --- |
| Account balance | SQL account row or the ledger that derives it | Document or cache snapshot with the time it was read |
| KYC status label | Catalog plus the latest KYC case | Profile document snapshot |
| Session | Key-value token | None |
| Shared device | Graph `USED` edges | None |

When a copy and its source disagree, trust the source, repair the copy, and record which reader saw the stale value.
