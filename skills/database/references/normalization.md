# Normalization

Normalize a relational schema so each fact has one home. Start from the questions the product asks, then split repeating groups, partial dependencies, and transitive dependencies. Keep the project's table names when they already exist. For a new Fintech schema, use `tbl_cat_` for catalogs, `tbl_ope_` for operational records, and `tbl_rel_` for many-to-many links. Prefix columns with the entity name. Audit operational and relation rows with `CreatedAt`, `CreatedBy`, `ModifiedAt`, and `ModifiedBy`. Soft-delete with `Active`.

Money is an integer in minor units plus a currency identifier. Examples use placeholders such as `cust_1001` and `acct_2001`.

## Start from one overloaded row

A transfer receipt that tries to carry the whole customer, the account, the currency, and every contact looks like this:

| Customer_Id | Customer_LegalName | Customer_TaxId | KycStatus_Name | Contact_Values | Account_Numbers | Currency_Code | Currency_Name | Transfer_Id | Transfer_AmountMinor | Counterparty_Name |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| cust_1001 | Ada Cole | TAX-1001 | Approved | email:ada@examplecorp.com; phone:+15550100 | acct_2001, acct_2002 | USD | US Dollar | tr_3001 | 12500 | Northwind LLC |

`Contact_Values` and `Account_Numbers` are repeating groups. `Currency_Name` depends on `Currency_Code`, not on the transfer. `KycStatus_Name` depends on the customer's status, not on the receipt.

## First normal form

Give every column an atomic value, and give every row a key. Move repeating contacts and accounts onto their own rows.

| Customer_Id | Contact_Kind | Contact_Value |
| --- | --- | --- |
| cust_1001 | email | ada@examplecorp.com |
| cust_1001 | phone | +15550100 |

| Customer_Id | Account_Id |
| --- | --- |
| cust_1001 | acct_2001 |
| cust_1001 | acct_2002 |

The transfer row now holds one customer, one source account, one currency code, and one counterparty. A customer with two accounts no longer needs a second copy of the legal name on the receipt.

## Second normal form

Remove columns that depend on only part of a composite key. After 1NF, a customer-account row keyed by `(Customer_Id, Account_Id)` must not store `Customer_LegalName` or `Account_Number`. Those values belong on `tbl_ope_Customer` and `tbl_ope_Account`. The relation row keeps the pair, the role of the customer on that account, and the audit columns.

## Third normal form

Remove columns that depend on another non-key column. `Currency_Name` depends on `Currency_Code`. `KycStatus_Name` depends on the status identifier. `CardBrand_Name` depends on the brand identifier. Store those labels once in catalog tables and keep only the foreign key on the operational row.

A catalog change then updates one row. Historical receipts that must keep the label shown at posting time store a snapshot on the ledger entry, and that snapshot is documented as a copy.

## Finished Fintech schema

Catalogs hold stable codes. Operations hold business events and current state. Relations hold many-to-many pairs.

### Catalogs

| Table | Key | Other columns |
| --- | --- | --- |
| `tbl_cat_Currency` | `Currency_Id` | `Currency_Code`, `Currency_Name`, `Currency_MinorUnits`, `Currency_Active` |
| `tbl_cat_AccountType` | `AccountType_Id` | `AccountType_Code`, `AccountType_Name`, `AccountType_Active` |
| `tbl_cat_TransactionType` | `TransactionType_Id` | `TransactionType_Code`, `TransactionType_Name`, `TransactionType_Active` |
| `tbl_cat_KycStatus` | `KycStatus_Id` | `KycStatus_Code`, `KycStatus_Name`, `KycStatus_Active` |
| `tbl_cat_CardBrand` | `CardBrand_Id` | `CardBrand_Code`, `CardBrand_Name`, `CardBrand_Active` |
| `tbl_cat_TokenType` | `TokenType_Id` | `TokenType_Code`, `TokenType_Name`, `TokenType_Active` |
| `tbl_cat_Period` | `Period_Id` | `Period_Code`, `Period_StartsOn`, `Period_EndsOn`, `Period_Active` |

### Operations

| Table | Key | Other columns |
| --- | --- | --- |
| `tbl_ope_Customer` | `Customer_Id` | `Customer_LegalName`, `Customer_TaxId`, `Customer_KycStatusId`, audit, `Customer_Active` |
| `tbl_ope_Account` | `Account_Id` | `Account_Number`, `Account_AccountTypeId`, `Account_CurrencyId`, `Account_BalanceMinor`, audit, `Account_Active` |
| `tbl_ope_Card` | `Card_Id` | `Card_AccountId`, `Card_CardBrandId`, `Card_LastFour`, `Card_ExpiresOn`, audit, `Card_Active` |
| `tbl_ope_Transfer` | `Transfer_Id` | `Transfer_SourceAccountId`, `Transfer_DestinationAccountId`, `Transfer_AmountMinor`, `Transfer_CurrencyId`, `Transfer_PostedOn`, audit, `Transfer_Active` |
| `tbl_ope_LedgerEntry` | `LedgerEntry_Id` | `LedgerEntry_AccountId`, `LedgerEntry_TransactionTypeId`, `LedgerEntry_AmountMinor`, `LedgerEntry_PostedOn`, `LedgerEntry_SettledOn`, audit, `LedgerEntry_Active` |
| `tbl_ope_Loan` | `Loan_Id` | `Loan_AccountId`, `Loan_PrincipalMinor`, `Loan_CurrencyId`, `Loan_OpenedOn`, audit, `Loan_Active` |
| `tbl_ope_LoanInstallment` | `Installment_Id` | `Installment_LoanId`, `Installment_DueOn`, `Installment_AmountMinor`, `Installment_SettledOn`, audit, `Installment_Active` |
| `tbl_ope_KycCase` | `KycCase_Id` | `KycCase_CustomerId`, `KycCase_KycStatusId`, `KycCase_OpenedOn`, `KycCase_ClosedOn`, audit, `KycCase_Active` |
| `tbl_ope_User` | `User_Id` | `User_CustomerId`, `User_Login`, audit, `User_Active` |
| `tbl_ope_Token` | `Token_Id` | `Token_UserId`, `Token_TokenTypeId`, `Token_ExpiresAt`, audit, `Token_Active` |
| `tbl_ope_Contact` | `Contact_Id` | `Contact_Kind`, `Contact_Value`, audit, `Contact_Active` |

Store only `Card_LastFour`. Keep the full card number out of the schema examples and out of application logs.

### Relations

| Table | Key | Other columns |
| --- | --- | --- |
| `tbl_rel_CustomerAccount` | `CustomerAccount_Id` | `CustomerAccount_CustomerId`, `CustomerAccount_AccountId`, `CustomerAccount_Role`, audit, `CustomerAccount_Active` |
| `tbl_rel_AccountCard` | `AccountCard_Id` | `AccountCard_AccountId`, `AccountCard_CardId`, audit, `AccountCard_Active` |
| `tbl_rel_CustomerContact` | `CustomerContact_Id` | `CustomerContact_CustomerId`, `CustomerContact_ContactId`, audit, `CustomerContact_Active` |

A unique constraint on each pair prevents the same customer from being linked twice to the same account.

## Cardinalities

- **1:1.** One user owns one current session token of a given type. Keep the foreign key on `tbl_ope_Token`.
- **1:N.** One loan has many installments. Keep `Installment_LoanId` on `tbl_ope_LoanInstallment`. One account has many ledger entries.
- **M:N.** A customer can hold several accounts, and a joint account can have several customers. Use `tbl_rel_CustomerAccount`. The same pattern links customers to contacts and accounts to cards when a card can be reissued onto another account.

```mermaid
erDiagram
    tbl_cat_KycStatus ||--o{ tbl_ope_Customer : classifies
    tbl_cat_Currency ||--o{ tbl_ope_Account : denominates
    tbl_cat_AccountType ||--o{ tbl_ope_Account : types
    tbl_ope_Customer ||--o{ tbl_rel_CustomerAccount : holds
    tbl_ope_Account ||--o{ tbl_rel_CustomerAccount : held_by
    tbl_ope_Account ||--o{ tbl_ope_LedgerEntry : posts
    tbl_ope_Account ||--o{ tbl_ope_Loan : funds
    tbl_ope_Loan ||--o{ tbl_ope_LoanInstallment : schedules
    tbl_ope_Customer ||--o{ tbl_ope_KycCase : opens
    tbl_ope_Customer ||--o{ tbl_rel_CustomerContact : lists
    tbl_ope_Contact ||--o{ tbl_rel_CustomerContact : used_by
    tbl_ope_Account ||--o{ tbl_rel_AccountCard : carries
    tbl_ope_Card ||--o{ tbl_rel_AccountCard : issued_for
    tbl_ope_User ||--o{ tbl_ope_Token : authenticates
```

## Check the normalized schema

- Insert two contacts for one customer and confirm the legal name still lives on one customer row.
- Link two customers to one joint account through `tbl_rel_CustomerAccount` and reject a duplicate pair.
- Rename a currency in `tbl_cat_Currency` and confirm operational rows still point at the same `Currency_Id`.
- Count overdue installments with the procedure in [SQL](sql.md) and confirm the April 10 fixture still returns 1.
