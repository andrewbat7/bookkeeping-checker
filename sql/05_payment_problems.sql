-- Deposits that do not pay an invoice correctly.

-- First, look for an exact explanation. A payment that seems short may be one of two parts.
CREATE TEMP TABLE second_parts AS
  SELECT i.invoice_no, b.line_no
  FROM per_invoice i
  JOIN invoices v USING (invoice_no)
  JOIN open_deposits b ON b.amount = i.total - i.received AND (b.customer = v.customer OR b.customer IS NULL)
  WHERE i.received < i.total AND i.invoice_no NOT IN (SELECT invoice_no FROM matches)
  GROUP BY i.invoice_no HAVING COUNT(*) = 1;

INSERT INTO matches
SELECT invoice_no, line_no, 'paid in parts' FROM second_parts
UNION ALL
SELECT n.invoice_no, n.line_no, 'paid in parts' FROM named n JOIN second_parts USING (invoice_no);

-- A payment that seems too large may include a second invoice that the line does not name.
CREATE TEMP TABLE second_invoices AS
  SELECT n.invoice_no, n.line_no, o.invoice_no AS also_paid
  FROM named n
  JOIN per_invoice i USING (invoice_no)
  JOIN per_deposit d USING (line_no)
  JOIN open_invoices o ON o.customer = n.customer AND o.total = n.amount - n.total
  WHERE i.deposits = 1 AND d.invoices = 1 AND n.posted >= o.issued
  GROUP BY n.line_no HAVING COUNT(*) = 1;

INSERT INTO matches
SELECT invoice_no, line_no, 'one deposit, several invoices' FROM second_invoices
UNION ALL
SELECT also_paid, line_no, 'one deposit, several invoices' FROM second_invoices;

-- No explanation, so it is a problem.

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

INSERT INTO problems                       -- the same, for a deposit that names no invoice
SELECT 'paid twice', MAX(i.invoice_no), b.line_no, b.amount, 'Same amount as this invoice, which is already paid.'
FROM open_deposits b
JOIN invoices i
  ON i.total = b.amount AND (i.customer = b.customer OR b.customer IS NULL) AND b.posted BETWEEN i.issued AND date(i.issued, '+90 days')
WHERE i.invoice_no IN (SELECT invoice_no FROM matches)
GROUP BY b.line_no
HAVING COUNT(*) = 1;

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
  AND n.invoice_no NOT IN (SELECT invoice_no FROM matches)
  AND n.amount = n.total + p * (((n.total / p) % 10) * 10 + (n.total / (10 * p)) % 10 - (n.total / p) % 100);

WITH places(p) AS (VALUES (1), (10), (100), (1000), (10000), (100000))
INSERT INTO problems                       -- the same, for a deposit that names no invoice
SELECT 'swapped digits', MAX(i.invoice_no), b.line_no, abs(b.amount - MAX(i.total)),
       printf('Invoice says %,d.%02d, bank says %,d.%02d.', MAX(i.total) / 100, MAX(i.total) % 100, b.amount / 100, b.amount % 100)
FROM open_deposits b
JOIN open_invoices i ON (i.customer = b.customer OR b.customer IS NULL) AND b.posted BETWEEN i.issued AND date(i.issued, '+90 days')
JOIN places
WHERE b.amount <> i.total
  AND b.amount = i.total + p * (((i.total / p) % 10) * 10 + (i.total / (10 * p)) % 10 - (i.total / p) % 100)
GROUP BY b.line_no
HAVING COUNT(DISTINCT i.invoice_no) = 1;

-- Short paid or overpaid: everything received for the invoice, against its total.
INSERT INTO problems
SELECT CASE WHEN i.received < i.total THEN 'short paid' ELSE 'overpaid' END,
       i.invoice_no, MAX(n.line_no), abs(i.received - i.total),
       printf('Billed %,d.%02d, received %,d.%02d%s.', i.total / 100, i.total % 100, i.received / 100, i.received % 100,
              CASE WHEN COUNT(*) > 1 THEN ' on bank lines ' || group_concat(n.line_no, ' and ') ELSE '' END)
FROM per_invoice i
JOIN named n USING (invoice_no)
JOIN per_deposit d USING (line_no)
WHERE i.received <> i.total
  AND i.invoice_no NOT IN (SELECT invoice_no FROM matches)
  AND i.invoice_no NOT IN (SELECT invoice_no FROM problems)
GROUP BY i.invoice_no
HAVING MAX(d.invoices) = 1;
