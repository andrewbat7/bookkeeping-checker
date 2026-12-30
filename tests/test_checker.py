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
        for seed in range(1, 41):
            for messy in (False, True):
                invoices, bank, _ = build(seed, messy)
                db = check([[*r[:2], str(r[2]), str(r[3]), *r[4:]] for r in invoices], [[r[0], str(r[1]), *r[2:]] for r in bank], "2026-09-30")
                lost = db.execute("""SELECT line_no, description FROM bank b WHERE amount > 0
                                     AND line_no NOT IN (SELECT line_no FROM matches)
                                     AND line_no NOT IN (SELECT line_no FROM problems WHERE line_no IS NOT NULL)
                                     AND NOT EXISTS (SELECT 1 FROM problems WHERE note LIKE '%on bank lines%' AND ' ' || replace(note, '.', ' ') LIKE '% ' || b.line_no || ' %')""").fetchall()
                self.assertEqual(lost, [], f"set {seed}, messy {messy}")

    def test_exact_payment_wins_over_a_second_deposit_with_the_wrong_number(self):
        matches, problems = results([invoice("INV-1", 100000)], [(1, "2026-07-20", "DEPOSIT INV-1", 113000), (2, "2026-07-25", "DEPOSIT INV-1", 45000)])
        self.assertEqual((matches, problems), ({("INV-1", 1)}, {("deposit without invoice", None, 2, 45000)}))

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

    def test_invoice_numbers_are_read_however_they_are_typed(self):
        for text in ("DEPOSIT INV-1032", "DEPOSIT INV1032", "DEPOSIT INV 1032", "DEPOSIT #1032", "DEPOSIT INVOICE 1032", "E-TRANSFER RE 1032"):
            matches, problems = results([invoice("INV-1032", 100000)], [(1, "2026-07-20", text, 113000)])
            self.assertEqual((matches, problems), ({("INV-1032", 1)}, set()), text)

    def test_name_cut_off_by_the_bank(self):
        for text in ("MOBILE DEPOSIT FERNHOLLO", "EFT CREDIT FERNHOLLOW", "WIRE IN FERNHOLLOW MOV"):
            matches, _ = results([invoice("INV-1", 100000), invoice("INV-2", 200000, "Saltmarsh Foods")], [(1, "2026-07-20", text, 113000)])
            self.assertEqual(matches, {("INV-1", 1)}, text)

    def test_wrong_invoice_number_but_right_name_and_amount(self):
        matches, problems = results([invoice("INV-1023", 250000, "Saltmarsh Foods", issued="2026-09-10", due="2026-10-10"), invoice("INV-1032", 100000)],
                                    [(1, "2026-07-20", "E-TRANSFER FERNHOLLOW MOVERS INV-1023", 113000)])
        self.assertEqual((matches, problems), ({("INV-1032", 1)}, set()))

    def test_cheque_without_a_name(self):
        one, two = invoice("INV-1", 100000), invoice("INV-2", 100000, "Saltmarsh Foods")
        cheque = [(1, "2026-07-20", "CHEQUE DEPOSIT 00412", 113000)]
        self.assertEqual(results([one], cheque)[0], {("INV-1", 1)})
        self.assertEqual(results([one, two], cheque)[0], set())                   # fits two customers, so it is not matched

    def test_paid_twice_the_second_time_by_cheque(self):
        matches, problems = results([invoice("INV-1", 100000)], [(1, "2026-07-20", "DEPOSIT INV-1", 113000), (2, "2026-07-30", "CHEQUE DEPOSIT 00412", 113000)])
        self.assertEqual((matches, problems), ({("INV-1", 1)}, {("paid twice", "INV-1", 2, 113000)}))

    def test_wrong_amount_without_a_number_is_a_hint_not_a_guess(self):
        db = check([invoice("INV-1", 100000)], [(1, "2026-07-20", "E-TRANSFER FERNHOLLOW MO", 100000)], "2026-07-31")
        self.assertEqual(db.execute("SELECT COUNT(*) FROM matches").fetchone()[0], 0)
        kind, note = db.execute("SELECT kind, note FROM problems").fetchone()
        self.assertEqual(kind, "deposit without invoice")
        self.assertIn("Closest open invoice: INV-1", note)

    def test_messy_books(self):
        found = missed = false_alarms = 0
        for seed in range(1, 21):
            f, m, a = mark(seed, messy=True)
            found, missed, false_alarms = found + len(f), missed + len(m), false_alarms + len(a)
        self.assertGreater(found / (found + missed), 0.92)
        self.assertLess(false_alarms / 20, 5)

    def test_money_is_exact(self):
        self.assertEqual([cents(x) for x in ("1,254.30", "$0.07", "(12.00)", "-3.5", " 19 ")], [125430, 7, -1200, -350, 1900])


if __name__ == "__main__":
    unittest.main()
