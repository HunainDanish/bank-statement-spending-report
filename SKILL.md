---
name: bank-statement-spending-report
description: Turn bank or credit-card statement CSVs into a private spending report - auto-detects the columns, categorises every transaction (editable rules), finds recurring subscriptions and their yearly cost, top merchants, biggest payments and month-by-month in/out - as an HTML report with charts plus a categorised CSV, then gives concrete ways to save. Runs fully offline. Use when the user shares a bank/card statement, asks where their money goes, wants a budget, or wants to find and cancel subscriptions.
---

# Bank statement → spending report

Private by design: everything runs locally; never upload the statement anywhere. Don't repeat full account
numbers, card numbers or balances back in chat beyond what the user needs.

## 1. Get the data

- Ask for CSV exports (most banks: Statements → Download → CSV/Excel). Several months or several accounts
  at once is best; pass them all. Overlapping duplicates are removed.
- Excel file: save as CSV first. PDF-only statement: extract the table (e.g. with pymupdf) into CSV with
  Date, Description, Amount columns and check a few rows with the user before going on.
- Ask: currency, and if dates are US style (`--us-dates`).

## 2. Run

```
python scripts/spending.py statement1.csv statement2.csv --currency USD --out spending-report.html
```
Standard library only. The script finds the date / description / amount columns (one signed Amount
column, or separate Debit and Credit columns; bank header lines above the table are skipped), and writes:

- `spending-report.html`: in / out / net / average monthly spend, spend by category (chart + table),
  month by month, **recurring charges** (same merchant, similar amount, about monthly) with their yearly
  cost, top merchants, the 10 biggest payments, and what is still uncategorised.
- `spending-report.csv`: every transaction with its category, ready for Excel or Google Sheets.

## 3. Fix the categories

The terminal output lists uncategorised merchants. Look at them, and write a `rules.json` with the user's
own merchants, then re-run with `--rules rules.json`:
```json
{"Groceries": ["al-fatah", "naheed"], "Kids": ["school fee", "toy"], "Business": ["upwork", "fiverr fee"]}
```
Keywords are matched as whole words, case-insensitive; a category given here replaces the default one.
Aim for under 5% uncategorised. Transfers between the user's own accounts are not spending; mark them
"Cash & transfers" so they don't inflate a category.

## 4. Advice that is specific, not generic

From the numbers (not guesses), give 3-5 actions, each with its money effect, e.g.:
- "3 streaming subscriptions = $47/month = $564/year. You used Hulu? If not, cancelling saves $216/yr."
- "Eating out was 18% of spending ($610/mo), up from $420 in Sept: a $400 cap saves ~$2.5k/yr."
- "Bank fees $38 in 3 months: ask the bank about a no-fee account."
Then offer a simple budget: 50/30/20 split of income, or category caps based on their own last 3 months.

## 5. Deliver

The HTML report (open it in a browser; it prints to PDF nicely), the CSV, the rules.json, and the short list
of actions. This is personal budgeting help, not financial or tax advice.
