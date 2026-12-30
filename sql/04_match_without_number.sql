-- Match deposits that do not name an invoice, using who paid and the exact amount.
-- If more than one answer fits, nothing is matched. The checker does not guess.

-- What is still open: invoices without a payment, and deposits without an explanation.
CREATE VIEW open_invoices AS
  SELECT * FROM invoices
  WHERE invoice_no NOT IN (SELECT invoice_no FROM named)
    AND invoice_no NOT IN (SELECT invoice_no FROM matches)
    AND invoice_no NOT IN (SELECT invoice_no FROM problems WHERE line_no IS NOT NULL AND invoice_no IS NOT NULL);

CREATE VIEW open_deposits AS
  SELECT l.line_no, l.posted, l.amount, p.customer
  FROM lines l
  LEFT JOIN payer p USING (line_no)
  WHERE l.line_no NOT IN (SELECT line_no FROM named)
    AND l.line_no NOT IN (SELECT line_no FROM matches)
    AND l.line_no NOT IN (SELECT line_no FROM problems WHERE line_no IS NOT NULL);

-- One deposit equals one open invoice of the same customer. If two deposits fit, the first one counts.
WITH pairs AS (
  SELECT i.invoice_no, b.line_no,
         ROW_NUMBER() OVER (PARTITION BY i.invoice_no ORDER BY b.posted, b.line_no) AS nth_deposit,
         COUNT(*)     OVER (PARTITION BY b.line_no) AS invoices_that_fit
  FROM open_invoices i
  JOIN open_deposits b
    ON b.customer = i.customer AND b.amount = i.total
   AND b.posted BETWEEN i.issued AND date(i.issued, '+90 days')
)
INSERT INTO matches
SELECT invoice_no, line_no, 'customer and amount'
FROM pairs
WHERE nth_deposit = 1 AND invoices_that_fit = 1;

-- One deposit equals two open invoices of the same customer added together. A deposit without a name, such as
-- a cheque, counts too, because the amount has to be right to the cent.
CREATE TEMP TABLE sums AS
  SELECT a.invoice_no AS first_invoice, c.invoice_no AS second_invoice, b.line_no,
         COUNT(*) OVER (PARTITION BY b.line_no) AS pairs_that_fit
  FROM open_invoices a
  JOIN open_invoices c
    ON c.customer = a.customer AND c.invoice_no > a.invoice_no
  JOIN open_deposits b
    ON b.amount = a.total + c.total AND (b.customer = a.customer OR b.customer IS NULL)
   AND b.posted BETWEEN max(a.issued, c.issued) AND date(min(a.issued, c.issued), '+90 days');

INSERT INTO matches
SELECT first_invoice,  line_no, 'two invoices added together' FROM sums WHERE pairs_that_fit = 1
UNION ALL
SELECT second_invoice, line_no, 'two invoices added together' FROM sums WHERE pairs_that_fit = 1;

-- Two deposits of the same customer add up to one open invoice.
CREATE TEMP TABLE halves AS
  SELECT i.invoice_no, x.line_no AS first_line, y.line_no AS second_line,
         COUNT(*) OVER (PARTITION BY i.invoice_no) AS ways
  FROM open_invoices i
  JOIN open_deposits x
    ON x.amount < i.total AND (x.customer = i.customer OR x.customer IS NULL)
   AND x.posted BETWEEN i.issued AND date(i.issued, '+90 days')
  JOIN open_deposits y
    ON y.amount = i.total - x.amount AND (y.customer = i.customer OR y.customer IS NULL)
   AND y.posted BETWEEN i.issued AND date(i.issued, '+90 days') AND y.line_no > x.line_no;

INSERT INTO matches
SELECT invoice_no, first_line,  'paid in parts' FROM halves WHERE ways = 1
UNION ALL
SELECT invoice_no, second_line, 'paid in parts' FROM halves WHERE ways = 1;

-- No name and no number, for example a cheque. The exact amount has to fit one open invoice, and nothing else.
WITH pairs AS (
  SELECT i.invoice_no, b.line_no,
         COUNT(*) OVER (PARTITION BY i.invoice_no) AS deposits_that_fit,
         COUNT(*) OVER (PARTITION BY b.line_no)    AS invoices_that_fit
  FROM open_invoices i
  JOIN open_deposits b
    ON b.amount = i.total AND b.posted BETWEEN i.issued AND date(i.issued, '+90 days')
  WHERE b.customer IS NULL
)
INSERT INTO matches
SELECT invoice_no, line_no, 'amount only'
FROM pairs
WHERE deposits_that_fit = 1 AND invoices_that_fit = 1;
