-- Match deposits that do not name an invoice, using the customer and the amount.
-- If more than one answer fits, nothing is matched. The checker does not guess.

-- What is still open: invoices that no deposit names, and deposits that name no invoice.
CREATE VIEW open_invoices AS
  SELECT * FROM invoices
  WHERE invoice_no NOT IN (SELECT invoice_no FROM named)
    AND invoice_no NOT IN (SELECT invoice_no FROM matches);

CREATE VIEW open_deposits AS
  SELECT * FROM bank
  WHERE amount > 0
    AND line_no NOT IN (SELECT line_no FROM named)
    AND line_no NOT IN (SELECT line_no FROM matches);

-- One deposit equals one open invoice of the same customer.
WITH pairs AS (
  SELECT i.invoice_no, b.line_no,
         COUNT(*) OVER (PARTITION BY i.invoice_no) AS deposits_that_fit,
         COUNT(*) OVER (PARTITION BY b.line_no)    AS invoices_that_fit
  FROM open_invoices i
  JOIN open_deposits b
    ON b.amount = i.total
   AND instr(upper(b.description), upper(i.customer)) > 0
   AND b.posted BETWEEN i.issued AND date(i.issued, '+90 days')
)
INSERT INTO matches
SELECT invoice_no, line_no, 'customer and amount'
FROM pairs
WHERE deposits_that_fit = 1 AND invoices_that_fit = 1;

-- One deposit equals two open invoices of the same customer added together.
CREATE TEMP TABLE sums AS
  SELECT a.invoice_no AS first_invoice, c.invoice_no AS second_invoice, b.line_no,
         COUNT(*) OVER (PARTITION BY b.line_no) AS pairs_that_fit
  FROM open_invoices a
  JOIN open_invoices c
    ON c.customer = a.customer AND c.invoice_no > a.invoice_no
  JOIN open_deposits b
    ON b.amount = a.total + c.total
   AND instr(upper(b.description), upper(a.customer)) > 0
   AND b.posted BETWEEN max(a.issued, c.issued) AND date(min(a.issued, c.issued), '+90 days');

INSERT INTO matches
SELECT first_invoice,  line_no, 'two invoices added together' FROM sums WHERE pairs_that_fit = 1
UNION ALL
SELECT second_invoice, line_no, 'two invoices added together' FROM sums WHERE pairs_that_fit = 1;
