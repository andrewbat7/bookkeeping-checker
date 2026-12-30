"""Run with: python -m unittest"""
import unittest

from check import cents, check
from make_sample import build, tax_on
from mark import mark


def invoice(no, subtotal, customer="Fernhollow Movers", issued="2026-07-10", due="2026-08-09"):
    return (no, customer, issued, due, subtotal, tax_on(subtotal), subtotal + tax_on(subtotal))


def results(invoices, bank):
    db = check(invoices, bank, "2026-09-30")
    return set(db.execute("SELECT invoice_no, line_no FROM matches")), set(db.execute("SELECT kind, invoice_no, line_no, amount FROM problems"))


class TestChecker(unittest.TestCase):
    def test_finds_every_planted_mistake_and_nothing_else(self):
        for seed in range(1, 21):
            found, missed, false_alarms = mark(seed)
            self.assertEqual((missed, false_alarms), ([], []), f"set {seed}")
            self.assertEqual(len(found), 24)

    def test_every_deposit_ends_up_somewhere(self):
        invoices, bank, _ = build(7)
        db = check([[*r[:2], str(r[2]), str(r[3]), *r[4:]] for r in invoices], [[r[0], str(r[1]), *r[2:]] for r in bank], "2026-09-30")
        lost = db.execute("""SELECT description FROM bank WHERE amount > 0
                             AND line_no NOT IN (SELECT line_no FROM matches)
                             AND line_no NOT IN (SELECT line_no FROM problems WHERE line_no IS NOT NULL)""").fetchall()
        self.assertEqual(lost, [])

    def test_does_not_guess_when_two_invoices_fit(self):
        matches, problems = results([invoice("INV-1", 100000), invoice("INV-2", 100000, issued="2026-08-25", due="2026-09-24")],
                                    [(1, "2026-09-01", "E-TRANSFER FERNHOLLOW MOVERS", 113000)])
        self.assertEqual(matches, set())
        self.assertIn(("deposit without invoice", None, 1, 113000), problems)

    def test_one_deposit_for_two_invoices(self):
        matches, problems = results([invoice("INV-1", 100000), invoice("INV-2", 250000)], [(1, "2026-07-20", "E-TRANSFER FERNHOLLOW MOVERS", 395500)])
        self.assertEqual((matches, problems), ({("INV-1", 1), ("INV-2", 1)}, set()))

    def test_paid_in_parts_is_fine(self):
        matches, problems = results([invoice("INV-1", 100000)], [(1, "2026-07-20", "DEPOSIT INV-1", 60000), (2, "2026-07-30", "DEPOSIT INV-1", 53000)])
        self.assertEqual((matches, problems), ({("INV-1", 1), ("INV-1", 2)}, set()))

    def test_paid_twice_keeps_the_first_payment(self):
        matches, problems = results([invoice("INV-1", 100000)], [(1, "2026-07-20", "DEPOSIT INV-1", 113000), (2, "2026-07-30", "DEPOSIT INV-1", 113000)])
        self.assertEqual((matches, problems), ({("INV-1", 1)}, {("paid twice", "INV-1", 2, 113000)}))

    def test_swapped_digits_are_not_called_a_short_payment(self):
        _, problems = results([invoice("INV-1", 133000)], [(1, "2026-07-20", "DEPOSIT INV-1", 105290)])     # 1,502.90 typed as 1,052.90
        self.assertEqual(problems, {("swapped digits", "INV-1", 1, 45000)})

    def test_deposit_that_names_two_invoices_but_does_not_cover_them(self):
        _, problems = results([invoice("INV-1", 100000), invoice("INV-2", 250000)], [(1, "2026-07-20", "WIRE INV-1 INV-2", 300000)])
        self.assertEqual(problems, {("needs a look", None, 1, 300000)})

    def test_inv_1_is_not_found_inside_inv_10(self):
        matches, _ = results([invoice("INV-1", 100000), invoice("INV-10", 100000)], [(1, "2026-07-20", "DEPOSIT INV-10", 113000)])
        self.assertEqual(matches, {("INV-10", 1)})

    def test_money_is_exact(self):
        self.assertEqual([cents(x) for x in ("1,254.30", "$0.07", "(12.00)", "-3.5", " 19 ")], [125430, 7, -1200, -350, 1900])


if __name__ == "__main__":
    unittest.main()
