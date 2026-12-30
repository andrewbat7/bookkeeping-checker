-- Deposits that name an invoice but do not pay it correctly.

-- Paid twice: every deposit is the full amount. The first one counts, the rest is money to give back.
CREATE VIEW full_payments AS
  SELECT n.invoice_no, n.line_no, n.amount,
         ROW_NUMBER() OVER (PARTITION BY n.invoice_no ORDER BY n.posted, n.line_no) AS nth
  FROM named n
  JOIN per_invoice i USING (invoice_no)
  WHERE i.deposits > 1
    AND NOT EXISTS (SELECT 1 FROM named x WHERE x.invoice_no = n.invoice_no AND x.amount <> x.total);

INSERT INTO matches
SELECT invoice_no, line_no, 'invoice number' FROM full_payments WHERE nth = 1;

INSERT INTO problems
SELECT 'paid twice', invoice_no, line_no, amount, 'The same invoice was already paid in full.' FROM full_payments WHERE nth > 1;

-- Swapped digits: the deposit is the invoice total with two neighbouring digits the wrong way round.
WITH places(p) AS (VALUES (1), (10), (100), (1000), (10000), (100000))
INSERT INTO problems
SELECT DISTINCT 'swapped digits', n.invoice_no, n.line_no, abs(n.amount - n.total),
       printf('Invoice says %,d.%02d, bank says %,d.%02d.', n.total / 100, n.total % 100, n.amount / 100, n.amount % 100)
FROM named n
JOIN per_invoice i USING (invoice_no)
JOIN per_deposit d USING (line_no)
JOIN places
WHERE i.deposits = 1 AND d.invoices = 1 AND n.amount <> n.total
  AND n.amount = n.total + p * (((n.total / p) % 10) * 10 + (n.total / (10 * p)) % 10 - (n.total / p) % 100);

-- Short paid or overpaid: everything received for the invoice, against its total.
INSERT INTO problems
SELECT CASE WHEN i.received < i.total THEN 'short paid' ELSE 'overpaid' END,
       i.invoice_no, MAX(n.line_no), abs(i.received - i.total),
       printf('Billed %,d.%02d, received %,d.%02d.', i.total / 100, i.total % 100, i.received / 100, i.received % 100)
FROM per_invoice i
JOIN named n USING (invoice_no)
JOIN per_deposit d USING (line_no)
WHERE i.received <> i.total
  AND i.invoice_no NOT IN (SELECT invoice_no FROM matches)
  AND i.invoice_no NOT IN (SELECT invoice_no FROM problems)
GROUP BY i.invoice_no
HAVING MAX(d.invoices) = 1;
