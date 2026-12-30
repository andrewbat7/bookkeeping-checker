-- What is left after every rule has run.

-- Unpaid invoices past their due date.
INSERT INTO problems
SELECT 'overdue', invoice_no, NULL, total,
       printf('%d days late.', julianday(as_of) - julianday(due))
FROM open_invoices, settings
WHERE due < as_of
  AND invoice_no NOT IN (SELECT invoice_no FROM problems WHERE kind = 'billed twice');

-- Deposits that no invoice explains, or that more than one invoice could explain.
INSERT INTO problems
SELECT 'deposit without invoice', NULL, line_no, amount, description
FROM open_deposits;

-- Safety net: a deposit that names an invoice but was not handled above still goes on the list.
INSERT INTO problems
SELECT 'needs a look', NULL, d.line_no, d.amount, b.description
FROM per_deposit d JOIN bank b USING (line_no)
WHERE d.line_no NOT IN (SELECT line_no FROM matches)
  AND d.line_no NOT IN (SELECT line_no FROM problems WHERE line_no IS NOT NULL)
  AND d.line_no NOT IN (SELECT n.line_no FROM named n JOIN problems p USING (invoice_no)
                        WHERE p.kind IN ('paid twice', 'short paid', 'overpaid', 'swapped digits'));
