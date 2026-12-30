-- Mistakes in the invoices themselves.

-- Sales tax is not the right percentage of the subtotal (one cent of rounding is allowed).
INSERT INTO problems
SELECT 'wrong tax', invoice_no, NULL, abs(tax - (subtotal * tax_percent + 50) / 100),
       printf('Tax is %,d.%02d, should be %,d.%02d.', tax / 100, tax % 100,
              (subtotal * tax_percent + 50) / 100 / 100, (subtotal * tax_percent + 50) / 100 % 100)
FROM invoices, settings
WHERE abs(tax - (subtotal * tax_percent + 50) / 100) > 1;

-- Subtotal plus tax is not the total.
INSERT INTO problems
SELECT 'does not add up', invoice_no, NULL, abs(subtotal + tax - total),
       printf('Subtotal plus tax is %,d.%02d, total says %,d.%02d.', (subtotal + tax) / 100, (subtotal + tax) % 100, total / 100, total % 100)
FROM invoices
WHERE subtotal + tax <> total;

-- The same job billed twice: same customer and subtotal within a week, and the later invoice is unpaid.
INSERT INTO problems
SELECT 'billed twice', b.invoice_no, NULL, b.total, 'Same customer and amount as ' || MIN(a.invoice_no) || '.'
FROM invoices a
JOIN invoices b
  ON b.customer = a.customer AND b.subtotal = a.subtotal AND b.invoice_no > a.invoice_no
 AND julianday(b.issued) - julianday(a.issued) BETWEEN 0 AND 7
WHERE b.invoice_no IN (SELECT invoice_no FROM open_invoices)
GROUP BY b.invoice_no;
