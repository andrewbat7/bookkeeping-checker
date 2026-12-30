-- Read each deposit: who paid, and which invoice numbers the line names.
-- Banks cut descriptions off. Customers shorten their own name and type invoice numbers their own way.

-- The description as plain words, so that INV-1032, INV1032, INV 1032 and #1032 all become 1032.
CREATE TABLE lines AS
  SELECT line_no, posted, amount,
         ' ' || replace(replace(replace(replace(upper(description), 'INVOICE', ' '), 'INV', ' '), '#', ' '), '-', ' ') || ' ' AS words
  FROM bank
  WHERE amount > 0;

CREATE TABLE customers AS
  SELECT DISTINCT customer, replace(upper(customer), '-', ' ') AS full_name,
         replace(upper(substr(customer, 1, instr(customer || ' ', ' ') - 1)), '-', ' ') AS first_word
  FROM invoices;

-- Who paid. The full name is best. The first word of the name will do, even if the bank cut that word off
-- after five letters or more. If two customers fit equally well, nobody is picked.
CREATE TABLE payer AS
WITH RECURSIVE
  letters(n) AS (SELECT 5 UNION ALL SELECT n + 1 FROM letters WHERE n < 30),
  fits AS (
    SELECT l.line_no, c.customer, instr(l.words, ' ' || c.full_name || ' ') > 0 AS whole_name
    FROM lines l
    JOIN customers c
      ON instr(l.words, ' ' || c.first_word || ' ') > 0
      OR EXISTS (SELECT 1 FROM letters WHERE n < length(c.first_word) AND l.words LIKE '% ' || substr(c.first_word, 1, n) || ' ')
  )
SELECT line_no, MAX(customer) AS customer
FROM fits f
WHERE whole_name = (SELECT MAX(whole_name) FROM fits g WHERE g.line_no = f.line_no)
GROUP BY line_no
HAVING COUNT(*) = 1;

-- Which invoices the line names.
CREATE TABLE named AS
  SELECT i.invoice_no, i.customer, i.total, l.line_no, l.posted, l.amount
  FROM lines l
  JOIN invoices i
    ON instr(l.words, ' ' || trim(replace(replace(replace(upper(i.invoice_no), 'INV', ''), '#', ''), '-', ' ')) || ' ') > 0;

-- Mistyped numbers. If the number belongs to another customer, the name wins.
DELETE FROM named
WHERE customer <> (SELECT customer FROM payer WHERE payer.line_no = named.line_no);

-- If the amount does not fit the invoice named, but fits exactly one other invoice of the same customer
-- that nobody has named, the amount wins.
DELETE FROM named
WHERE line_no IN (
  SELECT n.line_no
  FROM named n
  JOIN invoices i
    ON i.customer = n.customer AND i.total = n.amount AND n.posted BETWEEN i.issued AND date(i.issued, '+90 days')
  WHERE n.amount <> n.total
    AND i.invoice_no NOT IN (SELECT invoice_no FROM named)
  GROUP BY n.line_no
  HAVING COUNT(DISTINCT i.invoice_no) = 1);

-- If one deposit pays the invoice exactly, the invoice is settled. Another deposit that names only this
-- invoice, with a different amount, has to mean something else.
DELETE FROM named
WHERE amount <> total
  AND invoice_no IN (SELECT invoice_no FROM named WHERE amount = total)
  AND line_no IN (SELECT line_no FROM named GROUP BY line_no HAVING COUNT(*) = 1);
