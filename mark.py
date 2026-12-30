"""mark.py: marks the checker like an exam.

Usage: python mark.py 1000 [first set]

It makes that many different sets of books with planted mistakes, runs the checker on each one, and
counts the mistakes it found, the ones it missed and the false alarms.
"""
import sys
from collections import Counter

from check import check
from make_sample import AS_OF, build


def mark(seed):
    """Returns (found, missed, false_alarms) for one set of books, each a list of (kind, where, amount)."""
    invoices, bank, key = build(seed)
    db = check([[*r[:2], str(r[2]), str(r[3]), *r[4:]] for r in invoices], [[r[0], str(r[1]), *r[2:]] for r in bank], str(AS_OF))
    got = Counter(db.execute("SELECT kind, COALESCE(invoice_no, 'line ' || line_no), amount FROM problems").fetchall())
    want = Counter(tuple(k) for k in key)
    return list((got & want).elements()), list((want - got).elements()), list((got - want).elements())


if __name__ == "__main__":
    sets = int(sys.argv[1]) if len(sys.argv) > 1 else 100
    first = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    found, missed, false_alarms = [], [], []
    for seed in range(first, first + sets):
        for total, part in zip((found, missed, false_alarms), mark(seed)):
            total += [(seed, *row) for row in part]
    planted = len(found) + len(missed)
    print(f"{sets} sets of books, {planted} planted mistakes: {len(found)} found, {len(missed)} missed, {len(false_alarms)} false alarms")
    for label, rows in (("missed", missed), ("false alarm", false_alarms)):
        for seed, kind, where, amount in rows[:10]:
            print(f"  {label}: set {seed}, {kind}, {where}, {amount / 100:.2f}")
