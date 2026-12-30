"""make_sample.py: writes three months of invented books for a truck repair shop, with known mistakes planted in them.

Usage: python make_sample.py [folder] [seed] [--messy]

With --messy the bank descriptions look the way they do in real life: cut off, shortened and mistyped.
It writes invoices.csv, bank.csv and answer_key.csv. The answer key lists every planted mistake, so the
checker can be marked like an exam. Every name and number is made up.
"""
import csv
import random
import sys
from datetime import date, timedelta
from pathlib import Path

START, AS_OF = date(2026, 7, 2), date(2026, 9, 30)
TAX_PERCENT = 13
CUSTOMERS = ["Marrowgate Freight", "Fernhollow Movers", "Thistledown Transport", "Bramblewick Logistics", "Copperline Distribution",
             "Saltmarsh Foods", "Quarrybank Paving", "Oxbow Aggregates", "Kestrelway Couriers", "Pinefold Haulage"]
MONEY_OUT = {"PREAUTH SHOP RENT": (420000, 420000), "SUPPLIER PAYMENT TIRES": (30000, 450000), "SUPPLIER PAYMENT PARTS": (8000, 300000),
             "PAYROLL": (280000, 620000), "HYDRO": (25000, 90000), "MONTHLY ACCOUNT FEE": (1500, 4500)}

# How many invoices behave in each way. The first group is normal business, the second group is mistakes.
NORMAL = {"names the invoice": 60, "customer only": 22, "two in one deposit": 8, "paid in parts": 6, "not due yet": 8}
MISTAKES = {"short paid": 3, "overpaid": 2, "swapped digits": 3, "paid twice": 2, "billed twice": 2,
            "wrong tax": 3, "does not add up": 2, "overdue": 4}
STRAY_DEPOSITS = 3


def tax_on(subtotal, percent=TAX_PERCENT):
    return (subtotal * percent + 50) // 100


def swap_digits(cents, rng):
    """1254.30 becomes 1524.30: two neighbouring digits typed the wrong way round."""
    digits = list(str(cents))
    spots = [i for i in range(len(digits) - 1) if digits[i] != digits[i + 1] and not (i == 0 and digits[1] == "0")]
    i = rng.choice(spots)
    digits[i], digits[i + 1] = digits[i + 1], digits[i]
    return int("".join(digits))


def roughen(text, no, customer, rng):
    """What banks and customers do to a description. The amount and the date stay right."""
    number, first_word = no.split("-")[1], customer.split()[0].upper()
    if rng.random() < 0.05:
        return f"CHEQUE DEPOSIT {rng.randint(100, 999):05d}"                       # no name, no invoice number
    if rng.random() < 0.05:
        k = rng.randrange(1, 3)                                                   # two digits the wrong way round
        text = text.replace(no, f"INV-{number[:k]}{number[k + 1]}{number[k]}{number[k + 2:]}")
    if rng.random() < 0.25:
        text = text.replace("INV-", rng.choice(["INV", "INV ", "#", ""]))
    if rng.random() < 0.15:
        text = text.replace(customer.upper(), first_word)
    if rng.random() < 0.20:
        text = text[:24].rstrip()                                                 # the bank cuts the line off
    return text


def build(seed=1, messy=False):
    """Returns (invoices, bank, answer_key) as lists of rows. Amounts are in cents."""
    rng = random.Random(seed)
    mess = random.Random(seed + 500000)                                           # its own dice, so both versions have the same books
    day = lambda first, last: first + timedelta(days=rng.randint(0, (last - first).days))
    price = lambda: rng.randint(2, 40) * 7250 + rng.randint(4000, 350000)      # half hours of labour, plus parts

    jobs = []
    for how, count in {**NORMAL, **MISTAKES}.items():
        for k in range(count):
            if how == "two in one deposit" and k % 2:
                first = jobs[-1]                                               # second half of a pair, same customer
                jobs.append(dict(how=how, customer=first["customer"], issued=min(first["issued"] + timedelta(days=rng.randint(0, 6)), AS_OF), subtotal=price(), pair=first))
                continue
            last = {"overdue": date(2026, 8, 20), "not due yet": date(2026, 9, 28)}.get(how, date(2026, 9, 18))
            first_day = date(2026, 9, 3) if how == "not due yet" else START
            jobs.append(dict(how=how, customer=rng.choice(CUSTOMERS), issued=day(first_day, last), subtotal=price()))
            if how == "billed twice":
                jobs.append(dict(jobs[-1], how="the copy", issued=jobs[-1]["issued"] + timedelta(days=rng.randint(0, 5))))

    jobs.sort(key=lambda j: (j["issued"], j["how"] == "the copy"))             # invoice numbers follow the calendar
    invoices, deposits, key = [], [], []
    for n, j in enumerate(jobs, 1001):
        j["no"], how = f"INV-{n}", j["how"]
        j["tax"] = tax_on(j["subtotal"], rng.choice([5, 15]) if how == "wrong tax" else TAX_PERCENT)
        j["total"] = j["subtotal"] + j["tax"]
        if how == "does not add up":
            j["total"] = swap_digits(j["total"], rng)
        invoices.append([j["no"], j["customer"], j["issued"], j["issued"] + timedelta(days=30), j["subtotal"], j["tax"], j["total"]])

    def pay(j, amount, text, after=None):
        posted = min((after or j["issued"]) + timedelta(days=rng.randint(2, 28)), AS_OF)
        text = text.format(customer=j["customer"], no=j["no"]).upper()
        deposits.append([posted, roughen(text, j["no"], j["customer"], mess) if messy else text, amount])
        return posted

    def with_number(j, amount, after=None):
        return pay(j, amount, rng.choice(["E-TRANSFER {customer} {no}", "EFT CREDIT {customer} RE {no}", "DEPOSIT {no}", "WIRE IN {customer} {no}"]), after)

    without_number = ["E-TRANSFER {customer}", "MOBILE DEPOSIT {customer}", "EFT CREDIT {customer}"]
    for j in jobs:
        how, no, total = j["how"], j["no"], j["total"]
        if how in ("names the invoice", "billed twice", "wrong tax", "does not add up"):
            with_number(j, total)
        elif how == "customer only":
            pay(j, total, rng.choice(without_number))
        elif how == "two in one deposit" and "pair" in j:
            both = f"E-TRANSFER {{customer}} {j['pair']['no']} {no}" if rng.random() < 0.5 else rng.choice(without_number)
            pay(j, total + j["pair"]["total"], both, max(j["issued"], j["pair"]["issued"]))
        elif how == "paid in parts":
            part = total * rng.randint(30, 60) // 100
            with_number(j, part), with_number(j, total - part)
        elif how == "short paid":
            missing = total * rng.randint(4, 25) // 100
            with_number(j, total - missing), key.append([how, no, missing])
        elif how == "overpaid":
            extra = total * rng.randint(4, 25) // 100
            with_number(j, total + extra), key.append([how, no, extra])
        elif how == "swapped digits":
            typed = swap_digits(total, rng)
            with_number(j, typed), key.append([how, no, abs(typed - total)])
        elif how == "paid twice":
            with_number(j, total), with_number(j, total), key.append([how, no, total])
        if how == "the copy":
            key.append(["billed twice", no, total])
        elif how == "wrong tax":
            key.append([how, no, abs(j["tax"] - tax_on(j["subtotal"]))])
        elif how == "does not add up":
            key.append([how, no, abs(j["subtotal"] + j["tax"] - total)])
        elif how == "overdue":
            key.append([how, no, total])

    strays = [[day(START, AS_OF), f"E-TRANSFER {rng.choice(CUSTOMERS)}".upper() + (" INV-0987" if k == 0 else ""), rng.randint(10000, 300000)] for k in range(STRAY_DEPOSITS)]
    out = [[day(START, AS_OF), text, -rng.randint(*MONEY_OUT[text])] for text in rng.choices(list(MONEY_OUT), k=40)]
    bank = []
    for line_no, (posted, text, amount) in enumerate(sorted(deposits + strays + out, key=lambda r: r[0]), 1):
        bank.append([line_no, posted, text, amount])
        if [posted, text, amount] in strays:
            key.append(["deposit without invoice", f"line {line_no}", amount])
    return invoices, bank, sorted(key)


def money(cents):
    return f"{'-' if cents < 0 else ''}{abs(cents) // 100}.{abs(cents) % 100:02d}"


def write(folder, seed=1, messy=False):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    invoices, bank, key = build(seed, messy)
    for name, header, rows, first_money in (
        ("invoices.csv", ["invoice_no", "customer", "issued", "due", "subtotal", "tax", "total"], invoices, 4),
        ("bank.csv", ["line_no", "posted", "description", "amount"], bank, 3),
        ("answer_key.csv", ["mistake", "where", "amount"], key, 2),
    ):
        with open(folder / name, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(header)
            writer.writerows(r[:first_money] + [money(c) for c in r[first_money:]] for r in rows)
    return len(invoices), len(bank), len(key)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--messy"]
    folder = args[0] if args else "sample"
    seed = int(args[1]) if len(args) > 1 else 1
    print("Wrote {} invoices, {} bank lines and {} planted mistakes to {}/".format(*write(folder, seed, "--messy" in sys.argv), folder))
