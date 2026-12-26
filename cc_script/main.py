#!/usr/bin/env python3
"""Convert Kotak credit-card PDF statements into one merged CSV.

Requires: python -m pip install pdfplumber

Examples:
  python kotak_pdf_to_csv.py statement.pdf
  python kotak_pdf_to_csv.py ./statements/
  python kotak_pdf_to_csv.py ./statements/ --pattern '*_Apr-26.pdf' -o kotak.csv
  python kotak_pdf_to_csv.py jan.pdf feb.pdf mar.pdf -o kotak_cc.csv
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Iterable

import pdfplumber

COLUMNS = ["Date", "Description", "Category", "Amount"]
DATE_FORMAT = "%d-%b-%Y"
DATE_RE = re.compile(r"^\d{2}-[A-Za-z]{3}-\d{4}$")
AMOUNT_RE = re.compile(r"^\s*([\d,]+(?:\.\d{1,2})?)\s*(Cr)?\s*$", re.IGNORECASE)


@dataclass(frozen=True)
class Transaction:
    date: datetime
    description: str
    category: str
    amount: Decimal  # negative = debit/purchase; positive = credit/payment/refund
    source: str
    source_row: int


def parse_amount(raw: str) -> tuple[Decimal, bool]:
    match = AMOUNT_RE.match(raw or "")
    if not match:
        raise ValueError(f"Unrecognized amount: {raw!r}")
    try:
        amount = Decimal(match.group(1).replace(",", ""))
    except InvalidOperation as exc:
        raise ValueError(f"Invalid amount: {raw!r}") from exc
    return amount, bool(match.group(2))


def extract_statement(pdf_path: Path) -> list[Transaction]:
    """Extract transactions from page 2 of the supported Kotak statement layout."""
    transactions: list[Transaction] = []

    with pdfplumber.open(pdf_path) as pdf:
        if len(pdf.pages) < 2:
            raise ValueError("PDF has fewer than two pages; transaction table not found.")

        tables = pdf.pages[1].extract_tables()
        if not tables:
            raise ValueError("No transaction table found on page 2.")

        section: str | None = None
        for table in tables:
            for row_number, row in enumerate(table, start=1):
                if not row or len(row) < 4:
                    continue

                date_text = (row[0] or "").strip()
                description = re.sub(r"\s+", " ", (row[1] or "").strip())
                category = (row[2] or "").strip()
                amount_text = (row[3] or "").strip()

                if "Payments and Other Credits" in description:
                    section = "credits"
                    continue
                if "Purchases made in this cycle" in description:
                    section = "purchases"
                    continue
                if description.startswith("Total "):
                    continue
                if not DATE_RE.match(date_text) or not description or not amount_text:
                    continue

                amount, marked_credit = parse_amount(amount_text)
                is_credit = section == "credits" or marked_credit
                signed_amount = amount if is_credit else -amount

                transactions.append(
                    Transaction(
                        date=datetime.strptime(date_text, DATE_FORMAT),
                        description=description,
                        category=category,
                        amount=signed_amount,
                        source=pdf_path.name,
                        source_row=row_number,
                    )
                )

    if not transactions:
        raise ValueError("No transactions extracted. The PDF may use a different layout.")
    return transactions


def collect_pdfs(inputs: Iterable[str], pattern: str, recursive: bool) -> list[Path]:
    found: list[Path] = []
    for item in inputs:
        path = Path(item).expanduser()
        if path.is_dir():
            iterator = path.rglob(pattern) if recursive else path.glob(pattern)
            found.extend(p for p in iterator if p.is_file())
        elif path.is_file() and path.suffix.lower() == ".pdf":
            found.append(path)
        elif not path.exists():
            raise FileNotFoundError(f"Input does not exist: {path}")
        else:
            raise ValueError(f"Not a PDF file or directory: {path}")

    unique = {p.resolve(): p for p in found}
    return sorted(unique.values(), key=lambda p: (p.name.lower(), str(p).lower()))


def warn_possible_duplicates(transactions: list[Transaction]) -> None:
    seen: dict[tuple, list[Transaction]] = defaultdict(list)
    for tx in transactions:
        key = (tx.date.date(), tx.description.casefold(), tx.amount)
        seen[key].append(tx)

    duplicates = [items for items in seen.values() if len(items) > 1]
    if duplicates:
        print("\nWARNING: Possible duplicate transactions found (not removed):", file=sys.stderr)
        for items in duplicates:
            first = items[0]
            locations = ", ".join(f"{x.source} row {x.source_row}" for x in items)
            print(
                f"  {first.date:%d-%m-%Y} | {first.description} | "
                f"{first.amount:+.2f} -> {locations}",
                file=sys.stderr,
            )


def write_csv(transactions: list[Transaction], output_path: Path) -> None:
    # Newest first. Stable sorting preserves original input order for same-day rows.
    transactions.sort(key=lambda tx: tx.date, reverse=True)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with output_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        for tx in transactions:
            writer.writerow(
                {
                    "Date": tx.date.strftime("%d-%m-%Y"),
                    "Description": tx.description,
                    "Category": tx.category,
                    "Amount": f"{tx.amount:+.2f}",
                }
            )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Convert Kotak credit-card PDF statement(s) into a merged CSV."
    )
    parser.add_argument("inputs", nargs="+", help="PDF file(s) and/or directories containing PDFs")
    parser.add_argument("--pattern", default="*.pdf", help="Directory filename glob (default: *.pdf)")
    parser.add_argument("--recursive", action="store_true", help="Search directories recursively")
    parser.add_argument("-o", "--output", help="Output CSV path")
    args = parser.parse_args()

    try:
        pdfs = collect_pdfs(args.inputs, args.pattern, args.recursive)
        if not pdfs:
            raise ValueError(f"No PDFs matched pattern {args.pattern!r}.")

        print(f"Found {len(pdfs)} PDF(s).")
        all_transactions: list[Transaction] = []
        failures: list[tuple[Path, str]] = []

        for pdf_path in pdfs:
            try:
                extracted = extract_statement(pdf_path)
                all_transactions.extend(extracted)
                debits = sum((-t.amount for t in extracted if t.amount < 0), Decimal("0"))
                credits = sum((t.amount for t in extracted if t.amount > 0), Decimal("0"))
                print(
                    f"  {pdf_path.name}: {len(extracted)} transactions | "
                    f"debits ₹{debits:,.2f} | credits ₹{credits:,.2f}"
                )
            except Exception as exc:
                failures.append((pdf_path, str(exc)))

        if failures:
            details = "\n".join(f"  {path.name}: {error}" for path, error in failures)
            raise ValueError("One or more PDFs failed; no CSV was written:\n" + details)

        if not all_transactions:
            raise ValueError("No transactions found.")

        if args.output:
            output_path = Path(args.output).expanduser()
        elif len(pdfs) == 1 and Path(args.inputs[0]).expanduser().is_file():
            output_path = pdfs[0].with_suffix(".csv")
        else:
            output_path = Path("kotak_cc_merged.csv")

        warn_possible_duplicates(all_transactions)
        write_csv(all_transactions, output_path)

        debits = sum((-t.amount for t in all_transactions if t.amount < 0), Decimal("0"))
        credits = sum((t.amount for t in all_transactions if t.amount > 0), Decimal("0"))
        print("\nConversion completed.")
        print(f"Output: {output_path.resolve()}")
        print(f"Statements: {len(pdfs)}")
        print(f"Transactions: {len(all_transactions)}")
        print(f"Total debits:  ₹{debits:,.2f}")
        print(f"Total credits: ₹{credits:,.2f}")
        print(f"Net activity:  ₹{credits - debits:,.2f}")
        print("Sorted by transaction date, newest first. Possible duplicates are retained.")
        return 0

    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

