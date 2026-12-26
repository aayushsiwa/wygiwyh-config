# Kotak Credit Card PDF to CSV

A small local Python utility that extracts transactions from Kotak credit card PDF
statements and exports them as a bank-style CSV compatible with an existing
WYGIWYH transaction import profile.

The script was written against the Kotak811 Super.money credit card statement
layout supplied for development.

## Features

- Extracts the transaction table from page 2 of the statement.
- Supports one PDF, multiple PDF files, or directories containing PDFs.
- Merges extracted transactions into one CSV.
- Sorts transactions by transaction date, newest first.
- Assigns fresh sequential serial numbers across the merged output.
- Treats entries in the **Payments and Other Credits** section as credits.
- Also recognizes an amount suffixed with `Cr` as a credit.
- Retains the original transaction description, including payment references.
- Extracts and includes the transaction category from the statement.
- Warns about possible duplicates but does not remove them.
- Stops without writing a CSV if any selected PDF fails extraction, avoiding a
  silently incomplete merged file.

## Requirements

- Python 3.10 or newer
- `pdfplumber`

Install the dependency:

```bash
python -m pip install pdfplumber
```

## Usage

### Convert one statement

```bash
python main.py statement.pdf
```

By default, the CSV is written beside the PDF with the same filename:

```text
statement.pdf
statement.csv
```

### Merge all PDFs in a directory

```bash
python main.py ~/statements/kotak/
```

All PDFs directly inside the directory are processed and merged into
`kotak_cc_merged.csv` in the current working directory.

The `--merge` flag is accepted for clarity, but merging happens automatically
when multiple PDFs or a directory are supplied.

### Filter files by filename

For filenames such as `XXXXXXXXXXXXXXXXXXXXXw==_Apr-26.pdf`:

```bash
python main.py ~/statements/kotak/ \
  --pattern '*_Apr-26.pdf' \
  -o kotak_apr_26.csv
```

The pattern is a standard filename glob. The default is `*.pdf`.

### Include subdirectories

```bash
python main.py ~/statements/kotak/ \
  --recursive \
  -o kotak_cc_merged.csv
```

### Merge explicitly selected statements

```bash
python main.py jan.pdf feb.pdf mar.pdf \
  -o kotak_cc_merged.csv
```

### Full command options

```text
python main.py INPUT [INPUT ...]
    [--merge]
    [--pattern GLOB]
    [--recursive]
    [-o OUTPUT]
```

- `INPUT`: one or more PDF files and/or directories.
- `--merge`: optional descriptive flag; multiple inputs are merged regardless.
- `--pattern`: glob used when scanning directories (default: `*.pdf`).
- `--recursive`: search directories and their subdirectories.
- `-o`, `--output`: output CSV path.

## CSV format

The output columns are:

| Column        | How it is populated                                                  |
| ------------- | -------------------------------------------------------------------- |
| `Date`        | Statement transaction date, formatted as `DD-MM-YYYY`                |
| `Description` | Transaction description from the statement                           |
| `Category`    | Transaction category from the statement table                        |
| `Amount`      | Amount for transactions, include a `+` for credits or `-` for debits |

## Credit/debit handling

The script classifies transactions as credits or debits based on the statement's
transaction sections, and signs the amount accordingly:

- **Payments and Other Credits** → amount is positive (`+`)
- **Purchases made in this cycle** → amount is negative (`-`)
- An amount explicitly suffixed with `Cr` is also treated as a credit

The output `Amount` column uses `+` for credits and `-` for debits.

This is a statement-layout-specific rule. Review the generated CSV before
importing, especially if Kotak changes the statement format or adds new
transaction sections.

## Duplicate handling

The script checks for transactions with the same date, description, amount and
direction across the selected statements. It prints a warning with the source
PDF and row locations, but keeps every transaction.

This is intentional: two genuine transactions can have identical details.
If statements overlap, review duplicate warnings before importing.

## Important limitations

- The extractor expects the transaction table on the **second page** of the PDF.
- It expects the current Kotak statement table layout and date format such as
  `23-Mar-2026`.
- It uses text extraction, not OCR. Scanned/image-only PDFs may not work.
- It does not calculate a running balance.
- It does not automatically identify the source account used to pay the card.
- It does not reconcile extracted totals against the statement summary.
- It does not automatically remove duplicates.

## Recommended workflow

1. Keep downloaded Kotak credit card statements in one directory.
2. Run the script against that directory.
3. Review the per-statement counts and debit/credit totals printed in the
   terminal.
4. Review any possible duplicate warnings.
5. Open the generated CSV and spot-check dates, descriptions and amounts.
6. Import the CSV into WYGIWYH using your existing transaction import profile
   and select the `KKBK CC` account.

Do not import a merged file repeatedly unless your WYGIWYH import process can
reliably detect duplicates. The script warns about overlaps between PDFs, but
it does not track which statements have already been imported.

## Example output

```text
Found 2 PDF(s).
  statement_Apr-26.pdf: 13 transactions | debits ₹5,445.00 | credits ₹5,445.00
  statement_May-26.pdf: 18 transactions | debits ₹8,200.00 | credits ₹5,000.00

Conversion completed.
Output: /path/to/kotak_cc_merged.csv
Statements: 2
Transactions: 31
Total debits:  ₹13,645.00
Total credits: ₹10,445.00
Net activity:  ₹3,200.00
Sorted by transaction date, newest first. Possible duplicates are retained.
```

The figures above are illustrative only.
