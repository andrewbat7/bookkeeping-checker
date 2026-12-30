# Bookkeeping checker

[![tests](https://github.com/andrewbat7/bookkeeping-checker/actions/workflows/tests.yml/badge.svg)](https://github.com/andrewbat7/bookkeeping-checker/actions/workflows/tests.yml)

I keep the books for two truck service companies. Anyone who does that work knows the slow part: which deposit paid which invoice, and what is left over? This tool does the matching and hands me a short list of what needs a person.

![Sample report](docs/report.png)

## What ends up on the list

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

## The first version scored 100%. That was the problem.

To test this I needed books where every mistake is known. `make_sample.py` invents them: a truck shop's invoices and bank lines, with 24 mistakes hidden in each set.

The first version found every mistake in 1,000 sets. That said more about the exam than about the tool, because the bank lines were far too tidy. Real ones look like `E-TRANSFER MARROWGAT` or `CHEQUE DEPOSIT 00412`. The bank cuts them off, customers shorten their own name, and people type the wrong invoice number.

So the exam got harder, and the same rules fell apart. Then I had something to fix:

| On 1,000 sets of messy books | Mistakes found | False alarms per set |
|---|---|---|
| First version | 80% | 67 |
| Now | 95% | 4 |

These 1,000 sets were kept apart and not used while the rules were being fixed.

Almost all of the missing 5% is one case: the bank cut off the invoice number, and the amount is wrong too. Nobody can say for certain which invoice was meant. The tool lists the deposit, names the closest open invoice, and leaves the decision to me.

## Two rules it has to follow

1. **It never guesses.** If two invoices fit one deposit, it goes on the list.
2. **Nothing disappears.** Every deposit is either matched or on the list. There is a test for that.

## How I built it

I direct Claude Code, and it writes the code. My side is what the tool has to do, what counts as proof, and when it is good enough. That is why most of the work here went into the exam and not into the first version.

The rules are seven short SQL files in [sql/](sql), run in order. Someone who knows bookkeeping but not Python can read them and disagree with one.

## Try it

Python is all you need. There is nothing to install.

```
python make_sample.py sample --messy
python check.py sample --as-of 2026-09-30
python mark.py 200 --messy
python -m unittest
```

To check your own books, put `invoices.csv` and `bank.csv` in a folder with the same columns as the ones in [sample/](sample). Sales tax is 13% unless you pass `--tax-percent`.

## What it does not do

- It checks customer payments, not supplier bills.
- One tax rate per run.
- Every name and amount here is invented. Real client books stay private.

---

Andrew Bat, Toronto. I build AI automation for finance and operations. [LinkedIn](https://www.linkedin.com/in/andrew-bat/)
