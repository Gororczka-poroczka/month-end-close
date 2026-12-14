# 🧾 Month-End Close Toolkit: Bank Reconciliation + SQL Ledger Checks

![tests](https://github.com/Gororczka-poroczka/month-end-close/actions/workflows/tests.yml/badge.svg)
![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)
![SQL](https://img.shields.io/badge/SQL-SQLite-003B57?logo=sqlite&logoColor=white)
![pandas](https://img.shields.io/badge/pandas-150458?logo=pandas&logoColor=white)
![Excel close pack](https://img.shields.io/badge/output-Excel%20close%20pack-217346?logo=microsoftexcel&logoColor=white)

> A small **Record-to-Report** toolkit for the two jobs every accounting team does at month-end:
> **reconcile the bank** and **check the general ledger** before the period is closed.

---

## 📊 November 2026 close at a glance

<table>
<tr>
<td align="center"><b>88</b><br>cash lines checked</td>
<td align="center"><b>8</b><br>reconciling items explained</td>
<td align="center"><b>4</b><br>adjusting entries proposed</td>
<td align="center"><b>0.00</b><br>unexplained difference ✅</td>
<td align="center"><b>6</b><br>SQL checks run</td>
</tr>
</table>

---

## ⚙️ How it works

```mermaid
flowchart LR
    GL[📒 General ledger<br>general_ledger.csv] --> M
    B[🏦 Bank statement<br>bank_statement.csv] --> M[Match cash lines<br>3 passes]
    M --> R[Reconciliation<br>statement]
    M --> J[Proposed<br>journal entries]
    GL --> DB[(SQLite)] --> Q[6 SQL<br>control checks]
    R --> X[📗 Excel close pack]
    J --> X
    Q --> X
```

---

## 🏦 Part 1: Bank reconciliation

### The balances do not match, so why?

![Bank reconciliation bridge](images/bank_rec_bridge.png)

The bank says **73,894.42** and the books say **76,171.65**. The tool explains every złoty of the gap:

- **Bank side (timing).** Money already in the books but not yet in the bank. It will clear next month, so no entry is needed.
- **Book side (mistakes).** Items the books are missing or got wrong. These need a **journal entry**.

Both sides end at **77,139.02**, so the reconciliation is complete with **0.00 unexplained**.

### How lines are matched

```mermaid
flowchart TD
    S[Book line] --> P1{Same reference<br>and same amount?}
    P1 -->|yes| OK1[✅ MATCHED]
    P1 -->|same ref, other amount| E1[❌ AMOUNT_DIFFERENCE<br>+ transposition check]
    P1 -->|ref already used| E2[❌ DUPLICATE_IN_BOOKS]
    P1 -->|no reference| P3{Same amount<br>within ±3 days?}
    P3 -->|yes| OK2[✅ MATCHED_BY_AMOUNT_DATE]
    P3 -->|no| T[⏳ DEPOSIT_IN_TRANSIT<br>or OUTSTANDING_PAYMENT]
    BK[Bank line left over] --> N[❌ NOT_IN_BOOKS<br>fee, interest]
```

![Reconciling items](images/matching.png)

### What was found

| | Item | Amount | Action |
|---|---|---:|---|
| ⏳ | Customer receipt booked 30 Nov, arrives in bank 1 Dec | +6,400.00 | none, timing |
| ⏳ | Two supplier payments not yet cleared by the bank | −3,155.40 | none, timing |
| ❌ | Receipt booked as **1,350.00**, bank shows **1,530.00** | +180.00 | correct booking (**transposition error**: same digits, difference divisible by 9) |
| ❌ | Payment to Comarch booked **twice** | +820.00 | reverse duplicate |
| ❌ | Bank fee not booked | −45.00 | book expense |
| ❌ | Interest not booked | +12.37 | book income |

### Proposed adjusting entries

| Description | Debit | Credit | Amount |
|---|---|---|---:|
| Account maintenance fee | 5200 Bank charges | 1000 Cash | 45.00 |
| Interest credit | 1000 Cash | 4100 Interest income | 12.37 |
| Correct RCPT-TRP (transposition) | 1000 Cash | 1100 Receivables | 180.00 |
| Reverse duplicate PAY-DUP | 1000 Cash | 2000 Payables | 820.00 |

A test checks that posting these four entries moves the books **exactly** onto the adjusted balance.

---

## 🗄️ Part 2: SQL control checks

![SQL checks](images/sql_checks.png)

Each check is a plain `.sql` file in [`sql/`](sql/). They run on SQLite here, and the same queries
work on PostgreSQL or SQL Server with small changes.

| File | Control | Why it matters |
|---|---|---|
| [`01_trial_balance.sql`](sql/01_trial_balance.sql) | Debits = credits | If not, the ledger is broken |
| [`02_unbalanced_journals.sql`](sql/02_unbalanced_journals.sql) | Each entry balances by itself | Finds **which** entry broke the trial balance |
| [`03_duplicate_supplier_invoices.sql`](sql/03_duplicate_supplier_invoices.sql) | Same supplier + invoice number twice | Risk of paying twice |
| [`04_weekend_manual_postings.sql`](sql/04_weekend_manual_postings.sql) | Manual entries on Saturday/Sunday | Standard internal-control review |
| [`05_suspense_balance.sql`](sql/05_suspense_balance.sql) | Suspense account must be zero | Unclear items cannot stay open at close |
| [`06_out_of_period.sql`](sql/06_out_of_period.sql) | Entries dated outside the month | Wrong period, wrong results |

<details>
<summary><b>Example query: unbalanced journals</b></summary>

```sql
SELECT entry_id,
       MIN(date)                           AS date,
       MIN(description)                    AS description,
       ROUND(SUM(debit), 2)                AS total_debit,
       ROUND(SUM(credit), 2)               AS total_credit,
       ROUND(SUM(debit) - SUM(credit), 2)  AS difference
FROM gl
GROUP BY entry_id
HAVING ABS(SUM(debit) - SUM(credit)) > 0.005
ORDER BY entry_id;
```

Result: `JE-0061 Accrual consulting, debit 1000.00 / credit 990.00, difference 10.00`.
That is exactly the 10.00 by which the trial balance is off.
</details>

---

## 🚀 Run it

```bash
pip install -r requirements.txt
python generate_data.py     # sample books for November 2026 -> data/
python main.py              # console report + close_pack.xlsx
python make_charts.py       # charts -> images/
python -m pytest -q         # 9 tests
```

Your own data: `--gl`, `--bank`, `--accounts`, `--period 2026-11`, using CSVs with the same columns as the files in `data/`.

### 📗 The Excel close pack

| Sheet | Content |
|---|---|
| Bank rec | reconciliation statement |
| Reconciling items | every line that is not a simple match |
| Adjusting entries | journal entries to post |
| All cash lines | full matching result |
| Trial balance | balances per account |
| one sheet per SQL check | the problems found |

---

## 🧪 Tests

The sample data generator adds every problem on purpose and saves the correct answer.

| Test | What it checks |
|---|---|
| `test_reconciled` | unexplained difference = 0.00 |
| `test_timing_differences` | deposits in transit and outstanding payments are correct |
| `test_bank_items_not_in_books` | fee and interest are found |
| `test_booking_errors` | transposition and duplicate are found |
| `test_match_without_reference` | a payment without reference is matched by amount + date |
| `test_adjustments_fix_the_books` | proposed entries close the gap exactly |
| `test_transposition` | 1350 ↔ 1530 detected, 100 ↔ 101 not |
| `test_sql_checks` | each SQL check finds its problem and nothing else |
| `test_trial_balance_difference` | trial balance gap = unbalanced journal |

## 📁 Files

```
generate_data.py   creates one month of sample books with known problems
bank_rec.py        matching, reconciliation statement, adjusting entries
sql_checks.py      loads the ledger into SQLite and runs the queries in sql/
sql/               the control checks, one SQL file each
main.py            command line + Excel close pack
make_charts.py     charts for this README
tests/             pytest tests
```

**Stack:** Python · pandas · SQL (SQLite) · matplotlib · openpyxl · pytest
