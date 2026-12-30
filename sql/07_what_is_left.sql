-- What is left after every rule has run.

-- Unpaid invoices past their due date.
INSERT INTO problems
SELECT 'overdue', invoice_no, NULL, total,
       printf('%d days late.', julianday(as_of) - julianday(due))
FROM open_invoices, settings
WHERE due < as_of
  AND invoice_no NOT IN (SELECT invoice_no FROM problems WHERE kind = 'billed twice');

-- Deposits that no invoice explains, or that more than one could explain. If an open invoice of the same
-- customer is within 30%, it is named as a hint. The checker does not decide that they belong together.
CREATE TEMP TABLE hints AS
  SELECT d.line_no, printf('. Closest open invoice: %s, %,d.%02d.', i.invoice_no, i.total / 100, i.total % 100) AS hint,
         ROW_NUMBER() OVER (PARTITION BY d.line_no ORDER BY abs(i.total - d.amount)) AS nth
  FROM open_deposits d
  JOIN open_invoices i ON i.customer = d.customer AND abs(i.total - d.amount) * 10 <= i.total * 3;

INSERT INTO problems
SELECT 'deposit without invoice', NULL, d.line_no, d.amount, b.description || COALESCE(h.hint, '')
FROM open_deposits d
JOIN bank b USING (line_no)
LEFT JOIN hints h ON h.line_no = d.line_no AND h.nth = 1;

-- Safety net: a deposit that names an invoice but was not handled above still goes on the list.
INSERT INTO problems
SELECT 'needs a look', NULL, d.line_no, d.amount, b.description
FROM per_deposit d JOIN bank b USING (line_no)
WHERE d.line_no NOT IN (SELECT line_no FROM matches)
  AND d.line_no NOT IN (SELECT line_no FROM problems WHERE line_no IS NOT NULL)
  AND d.line_no NOT IN (SELECT n.line_no FROM named n JOIN problems p USING (invoice_no)
                        WHERE p.kind IN ('paid twice', 'short paid', 'overpaid', 'swapped digits'));
