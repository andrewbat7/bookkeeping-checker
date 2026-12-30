# Bookkeeping checker

Matches bank deposits to invoices and lists everything that does not add up. The rules are plain SQL, run on SQLite from Python. There is nothing to install.

![Sample report](docs/report.png)

## What it catches

| Problem | Example |
|---|---|
| Short paid or overpaid | Billed 1,502.90, received 1,402.90 |
| Swapped digits | 1,502.90 entered as 1,052.90 |
| Paid twice | Two full payments for one invoice |
| Billed twice | Same customer and amount within a week, second invoice unpaid |
| Wrong tax | 5% charged instead of 13% |
| Does not add up | Subtotal plus tax is not the total |
| Overdue | Unpaid after the due date, with the days late |
| Deposit without invoice | Money in that no invoice explains |

## How it matches

1. **By invoice number.** This covers one deposit for several invoices and one invoice paid in parts.
2. **By customer and amount** when the deposit names no invoice. This covers two invoices paid with one deposit.
3. **If two answers fit, it does not guess.** The deposit goes on the list for a person.

Each rule is one short statement in [sql/](sql), with a comment that says what it does. Amounts are stored in cents, so nothing is lost to rounding.

## Does it work?

`mark.py` makes sets of books with planted mistakes and marks the checker like an exam. Across 1,000 sets it found all 24,000 planted mistakes, with no false alarms.

The books are generated, so this shows that the rules do what they say. Real books will hold surprises. A deposit that fits no rule goes on the list instead of being dropped.

## Try it

```
python make_sample.py sample
python check.py sample --as-of 2026-09-30
python mark.py 1000
python -m unittest
```

To check your own books, put two files in a folder:

- `invoices.csv` with `invoice_no, customer, issued, due, subtotal, tax, total`
- `bank.csv` with `line_no, posted, description, amount` (money in is positive, money out is negative)

Dates are YYYY-MM-DD. The tax rate is 13% unless you pass `--tax-percent`.

## Limits

- The bank description has to show the invoice number or the customer name as written on the invoice.
- One tax rate per run.
- It checks customer payments only, not supplier bills.

Every customer and amount in the sample is made up. Built by directing Claude Code.
