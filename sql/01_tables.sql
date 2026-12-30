-- The tables. Money is kept in cents so nothing is lost to rounding.

CREATE TABLE invoices (
  invoice_no TEXT PRIMARY KEY,
  customer   TEXT    NOT NULL,
  issued     TEXT    NOT NULL,
  due        TEXT    NOT NULL,
  subtotal   INTEGER NOT NULL,
  tax        INTEGER NOT NULL,
  total      INTEGER NOT NULL
);

CREATE TABLE bank (
  line_no     INTEGER PRIMARY KEY,
  posted      TEXT    NOT NULL,
  description TEXT    NOT NULL,
  amount      INTEGER NOT NULL          -- money in is positive, money out is negative
);

CREATE TABLE settings (as_of TEXT, tax_percent INTEGER);

-- Results. "matches" says which deposit paid which invoice. "problems" is the list for a person to look at.
CREATE TABLE matches  (invoice_no TEXT, line_no INTEGER, how TEXT);
CREATE TABLE problems (kind TEXT, invoice_no TEXT, line_no INTEGER, amount INTEGER, note TEXT);
