-- Match deposits that name an invoice number.

-- First, list every deposit that names an invoice number in its description.
CREATE TABLE named AS
  SELECT i.invoice_no, i.total, b.line_no, b.posted, b.amount
  FROM bank b
  JOIN invoices i
    ON instr(' ' || upper(b.description) || ' ', ' ' || upper(i.invoice_no) || ' ') > 0
  WHERE b.amount > 0;

-- Then add that list up both ways: per invoice, and per deposit.
CREATE TABLE per_invoice AS
  SELECT invoice_no, total, COUNT(*) AS deposits, SUM(amount) AS received
  FROM named GROUP BY invoice_no;

CREATE TABLE per_deposit AS
  SELECT line_no, amount, COUNT(*) AS invoices, SUM(total) AS billed
  FROM named GROUP BY line_no;

-- One deposit, one invoice, same amount.
INSERT INTO matches
SELECT n.invoice_no, n.line_no, 'invoice number'
FROM named n
JOIN per_invoice i USING (invoice_no)
JOIN per_deposit d USING (line_no)
WHERE i.deposits = 1 AND d.invoices = 1 AND n.amount = n.total;

-- One deposit that names several invoices and pays all of them.
INSERT INTO matches
SELECT n.invoice_no, n.line_no, 'one deposit, several invoices'
FROM named n
JOIN per_invoice i USING (invoice_no)
JOIN per_deposit d USING (line_no)
WHERE d.invoices > 1 AND d.billed = n.amount AND i.deposits = 1;

-- One invoice paid in parts that add up to the total.
INSERT INTO matches
SELECT n.invoice_no, n.line_no, 'paid in parts'
FROM named n
JOIN per_invoice i USING (invoice_no)
JOIN per_deposit d USING (line_no)
WHERE i.deposits > 1 AND d.invoices = 1 AND i.received = i.total;
