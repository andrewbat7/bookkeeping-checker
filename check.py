"""check.py: matches bank deposits to invoices and lists everything that does not add up.

Usage: python check.py sample --as-of 2026-09-30

The folder needs invoices.csv and bank.csv. The rules are the SQL files in sql/, run in order.
The result is printed and saved as report.html in the same folder.
"""
import argparse
import csv
import html
import sqlite3
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

SQL = Path(__file__).parent / "sql"
WHAT_TO_DO = {
    "short paid": "Ask the customer for the difference.",
    "overpaid": "Refund the extra or credit the next invoice.",
    "swapped digits": "Two digits are the wrong way round. Check the payment slip and correct the entry.",
    "paid twice": "Refund the second payment or credit it.",
    "billed twice": "Cancel the second invoice if it is the same job.",
    "wrong tax": "Correct the invoice before the sales tax return is filed.",
    "does not add up": "Fix the total and send a corrected invoice.",
    "overdue": "Send a reminder, oldest first.",
    "deposit without invoice": "Find out what it paid for. There may be a missing invoice.",
    "needs a look": "The deposit names invoices it does not pay exactly. Check it by hand.",
}


def cents(text):
    """'1,254.30' becomes 125430. Decimal keeps it exact. (12.00) in brackets means minus 12.00."""
    text = text.strip().replace("$", "").replace(",", "")
    if text.startswith("(") and text.endswith(")"):
        text = "-" + text[1:-1]
    return int((Decimal(text) * 100).quantize(Decimal(1), ROUND_HALF_UP))


def money(c):
    return f"{'-' if c < 0 else ''}{abs(c) // 100:,}.{abs(c) % 100:02d}"


def read_csv(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def check(invoices, bank, as_of, tax_percent=13):
    """Loads the rows, runs every SQL rule in order and returns the database with the results in it."""
    db = sqlite3.connect(":memory:")
    first, *rules = sorted(SQL.glob("*.sql"))
    db.executescript(first.read_text(encoding="utf-8"))
    db.execute("INSERT INTO settings VALUES (?, ?)", (as_of, tax_percent))
    db.executemany("INSERT INTO invoices VALUES (?, ?, ?, ?, ?, ?, ?)", invoices)
    db.executemany("INSERT INTO bank VALUES (?, ?, ?, ?)", bank)
    for rule in rules:
        db.executescript(rule.read_text(encoding="utf-8"))
    return db


def check_folder(folder, as_of, tax_percent=13):
    folder = Path(folder)
    invoices = [(r["invoice_no"], r["customer"], r["issued"], r["due"], cents(r["subtotal"]), cents(r["tax"]), cents(r["total"])) for r in read_csv(folder / "invoices.csv")]
    bank = [(int(r["line_no"]), r["posted"], r["description"], cents(r["amount"])) for r in read_csv(folder / "bank.csv")]
    return check(invoices, bank, as_of, tax_percent)


def summary(db):
    one = lambda sql: db.execute(sql).fetchone()[0]
    return {
        "invoices": one("SELECT COUNT(*) FROM invoices"),
        "deposits": one("SELECT COUNT(*) FROM bank WHERE amount > 0"),
        "matched": one("SELECT COUNT(DISTINCT invoice_no) FROM matches"),
        "not_due": one("SELECT COUNT(*) FROM open_invoices WHERE invoice_no NOT IN (SELECT invoice_no FROM problems WHERE invoice_no IS NOT NULL)"),
        "problems": one("SELECT COUNT(*) FROM problems"),
        "how": db.execute("SELECT how, COUNT(DISTINCT invoice_no) FROM matches GROUP BY how ORDER BY 2 DESC").fetchall(),
        "kinds": db.execute("SELECT kind, COUNT(*), SUM(amount) FROM problems GROUP BY kind ORDER BY 3 DESC").fetchall(),
    }


def problem_rows(db, kind):
    return db.execute("""
        SELECT COALESCE(p.invoice_no, 'bank line ' || p.line_no), COALESCE(i.customer, ''), COALESCE(b.posted, i.issued), p.amount, p.note
        FROM problems p LEFT JOIN invoices i USING (invoice_no) LEFT JOIN bank b ON b.line_no = p.line_no
        WHERE p.kind = ? ORDER BY CASE WHEN p.kind = 'overdue' THEN i.due END, p.amount DESC""", (kind,)).fetchall()


def write_report(db, path, as_of):
    s, e = summary(db), html.escape
    tiles = [("Invoices checked", s["invoices"]), ("Matched to a deposit", s["matched"]), ("Open, not due yet", s["not_due"]), ("Things to check", s["problems"])]
    parts = [f"<div class=tile><b>{n}</b><span>{e(label)}</span></div>" for label, n in tiles]
    sections = []
    for kind, count, total in s["kinds"]:
        rows = "".join(f"<tr><td>{e(where)}</td><td>{e(who)}</td><td>{e(day)}</td><td class=n>{money(amount)}</td><td>{e(note)}</td></tr>" for where, who, day, amount, note in problem_rows(db, kind))
        sections.append(f"<section><h2>{e(kind.capitalize())} <small>{count} found, {money(total)} in total</small></h2><p>{e(WHAT_TO_DO[kind])}</p>"
                        f"<table><tr><th>Where</th><th>Customer</th><th>Date</th><th class=n>Amount</th><th>Detail</th></tr>{rows}</table></section>")
    words = {"invoice number": "by invoice number", "customer and amount": "by customer and amount", "two invoices added together": "as pairs paid in one deposit",
             "one deposit, several invoices": "as several invoices in one deposit", "amount only": "by amount alone"}
    how = ", ".join(f"{n} {e(words.get(h, h))}" for h, n in s["how"])
    Path(path).write_text(f"""<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width, initial-scale=1"><title>Bookkeeping check</title>
<style>
body{{font:15px/1.5 "Segoe UI",system-ui,sans-serif;color:#1d2430;background:#f5f6f8;margin:0;padding:32px 20px}}
main{{max-width:900px;margin:auto}} h1{{font-size:26px;margin:0 0 4px}} .sub{{color:#5b6472;margin:0 0 20px}}
.tiles{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin-bottom:12px}}
.tile,section{{background:#fff;border:1px solid #dfe3e8;border-radius:8px;padding:14px 16px}} .tile b{{display:block;font-size:28px;line-height:1.2}} .tile span{{color:#5b6472}}
section{{margin-top:14px;overflow-x:auto}} h2{{font-size:17px;margin:0}} h2 small{{font-weight:400;color:#5b6472;font-size:14px;margin-left:6px}} section p{{margin:2px 0 10px;color:#5b6472}}
table{{border-collapse:collapse;width:100%;min-width:640px;table-layout:fixed;font-size:14px}} th:nth-child(1){{width:13%}} th:nth-child(2){{width:24%}} th:nth-child(3){{width:13%}} th:nth-child(4){{width:14%}} th{{text-align:left;color:#5b6472;font-weight:600}} th,td{{padding:6px 10px 6px 0;border-top:1px solid #eceff2;vertical-align:top}} .n{{text-align:right;padding-right:22px;font-variant-numeric:tabular-nums;white-space:nowrap}}
</style><main><h1>Bookkeeping check</h1><p class=sub>As at {e(as_of)}. Matched: {how}.</p><div class=tiles>{''.join(parts)}</div>{''.join(sections)}</main></html>""", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Match bank deposits to invoices and list what does not add up.")
    parser.add_argument("folder", help="folder with invoices.csv and bank.csv")
    parser.add_argument("--as-of", default=date.today().isoformat(), help="date to judge overdue invoices by, YYYY-MM-DD (default: today)")
    parser.add_argument("--tax-percent", type=int, default=13, help="sales tax rate (default: 13, Ontario HST)")
    args = parser.parse_args()
    db = check_folder(args.folder, args.as_of, args.tax_percent)
    s = summary(db)
    print(f"{s['invoices']} invoices and {s['deposits']} deposits, as at {args.as_of}")
    print(f"{s['matched']} invoices matched to a deposit, {s['not_due']} open and not due yet, {s['problems']} things to check:\n")
    for kind, count, total in s["kinds"]:
        print(f"  {kind:24} {count:3}   {money(total):>12}")
    report = Path(args.folder) / "report.html"
    write_report(db, report, args.as_of)
    print(f"\nFull list: {report}")


if __name__ == "__main__":
    main()
