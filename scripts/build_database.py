"""
scripts/build_database.py — Day 5: build an offline SQLite database from
processed legal-document JSONL.

Offline only. No web requests.

Input  : data/legal_documents_processed.jsonl
Output : data/legal_documents.sqlite
         reports/database_build_report.csv

Run with:
    PYTHONPATH=. python3 scripts/build_database.py
"""

import argparse
import json
import logging
import sqlite3
from collections import Counter
from pathlib import Path
from typing import Any

import pandas as pd

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

DEFAULT_INPUT_JSONL = Path("data/legal_documents_processed.jsonl")
DEFAULT_DATABASE = Path("data/legal_documents.sqlite")
DEFAULT_REPORT_CSV = Path("reports/database_build_report.csv")

TABLE_NAME = "legal_documents"

# ---------------------------------------------------------------------------
# Schema
# ---------------------------------------------------------------------------

CREATE_TABLE_SQL = f"""
CREATE TABLE {TABLE_NAME} (
    id                      INTEGER PRIMARY KEY AUTOINCREMENT,
    source                  TEXT,
    source_url              TEXT UNIQUE,
    document_type           TEXT,
    title                   TEXT,
    document_number         TEXT,
    legal_doc_type          TEXT,
    issuing_authority       TEXT,
    issued_date             TEXT,
    effective_date          TEXT,
    expired_date            TEXT,
    status                  TEXT,
    status_normalized       TEXT,
    signer                  TEXT,
    field                   TEXT,
    field_normalized        TEXT,
    summary                 TEXT,
    content_text            TEXT,
    public_preview_text     TEXT,
    content_access_status   TEXT,
    is_draft                INTEGER,
    date_order_valid        INTEGER,
    parse_status            TEXT,
    missing_fields_json     TEXT,
    attachments_json        TEXT,
    related_documents_json  TEXT,
    crawled_at              TEXT,
    content_length          INTEGER,
    public_preview_length   INTEGER
);
"""

# Column order used in the INSERT statement (must match the placeholders below)
INSERT_COLUMNS = [
    "source", "source_url", "document_type", "title", "document_number",
    "legal_doc_type", "issuing_authority", "issued_date", "effective_date",
    "expired_date", "status", "status_normalized", "signer", "field",
    "field_normalized", "summary", "content_text", "public_preview_text",
    "content_access_status", "is_draft", "date_order_valid", "parse_status",
    "missing_fields_json", "attachments_json", "related_documents_json",
    "crawled_at", "content_length", "public_preview_length",
]

INSERT_SQL = (
    f"INSERT OR IGNORE INTO {TABLE_NAME} ({', '.join(INSERT_COLUMNS)}) "
    f"VALUES ({', '.join(['?'] * len(INSERT_COLUMNS))})"
)

INDEXES = {
    "idx_legal_documents_document_number":       "document_number",
    "idx_legal_documents_issued_date":           "issued_date",
    "idx_legal_documents_status_normalized":     "status_normalized",
    "idx_legal_documents_field_normalized":      "field_normalized",
    "idx_legal_documents_parse_status":          "parse_status",
    "idx_legal_documents_content_access_status": "content_access_status",
}


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Build an offline SQLite database from processed JSONL.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    p.add_argument("--input-jsonl", type=Path, default=DEFAULT_INPUT_JSONL)
    p.add_argument("--database",    type=Path, default=DEFAULT_DATABASE)
    p.add_argument("--report-csv",  type=Path, default=DEFAULT_REPORT_CSV)
    return p.parse_args()


# ---------------------------------------------------------------------------
# JSONL reading
# ---------------------------------------------------------------------------

def read_jsonl(path: Path) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    with open(path, encoding="utf-8") as f:
        for line_no, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                items.append(json.loads(line))
            except json.JSONDecodeError as exc:
                logger.warning("Skipping malformed JSON on line %d: %s", line_no, exc)
    return items


# ---------------------------------------------------------------------------
# Field mapping helpers
# ---------------------------------------------------------------------------

def _to_int_bool(value: Any) -> int:
    """Convert a truthy/None value to 1/0 for SQLite INTEGER storage."""
    return 1 if value else 0


def _json_dump(value: Any) -> str:
    """Serialise a list/dict field to a JSON string (empty list if missing)."""
    if value is None:
        value = []
    return json.dumps(value, ensure_ascii=False)


def item_to_row(item: dict[str, Any]) -> tuple:
    """
    Convert a processed JSONL item into a tuple matching INSERT_COLUMNS.

    - list/dict fields → JSON strings
    - booleans → 0/1
    - content_length / public_preview_length → derived from text length
    """
    content_text = item.get("content_text", "") or ""
    preview_text = item.get("public_preview_text", "") or ""

    return (
        item.get("source", ""),
        item.get("source_url", ""),
        item.get("document_type", ""),
        item.get("title", ""),
        item.get("document_number", ""),
        item.get("legal_doc_type", ""),
        item.get("issuing_authority", ""),
        item.get("issued_date", ""),
        item.get("effective_date", ""),
        item.get("expired_date", ""),
        item.get("status", ""),
        item.get("status_normalized", ""),
        item.get("signer", ""),
        item.get("field", ""),
        item.get("field_normalized", ""),
        item.get("summary", ""),
        content_text,
        preview_text,
        item.get("content_access_status", ""),
        _to_int_bool(item.get("is_draft")),
        _to_int_bool(item.get("date_order_valid", True)),
        item.get("parse_status", ""),
        _json_dump(item.get("missing_fields")),
        _json_dump(item.get("attachments")),
        _json_dump(item.get("related_documents")),
        item.get("crawled_at", ""),
        len(content_text),
        len(preview_text),
    )


# ---------------------------------------------------------------------------
# Database building
# ---------------------------------------------------------------------------

def build_database(
    items: list[dict[str, Any]], database_path: Path
) -> tuple[int, int]:
    """
    Rebuild the database from scratch and insert all items.
    Returns (inserted_count, skipped_count).

    Skipped = rows ignored by INSERT OR IGNORE (duplicate source_url)
    or rows with no source_url.
    """
    database_path.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(database_path)
    try:
        cur = conn.cursor()

        # Rebuild from scratch
        cur.execute(f"DROP TABLE IF EXISTS {TABLE_NAME}")
        cur.execute(CREATE_TABLE_SQL)

        inserted = 0
        skipped = 0

        for item in items:
            source_url = (item.get("source_url") or "").strip()
            if not source_url:
                logger.warning("Skipping item with no source_url: %s", item.get("title", "")[:60])
                skipped += 1
                continue

            row = item_to_row(item)
            cur.execute(INSERT_SQL, row)
            if cur.rowcount == 1:
                inserted += 1
            else:
                # INSERT OR IGNORE skipped it (duplicate source_url)
                logger.info("Skipped duplicate source_url: %s", source_url)
                skipped += 1

        # Indexes
        for index_name, column in INDEXES.items():
            cur.execute(
                f"CREATE INDEX IF NOT EXISTS {index_name} ON {TABLE_NAME} ({column})"
            )

        conn.commit()
        return inserted, skipped
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------

def build_report(
    items: list[dict[str, Any]],
    inserted: int,
    skipped: int,
    database_path: Path,
) -> dict[str, Any]:
    """Build a single-row report dict summarising the build."""
    parse_counts = Counter(i.get("parse_status", "") for i in items)
    access_counts = Counter(i.get("content_access_status", "") for i in items)

    public_records = access_counts.get("public", 0)
    restricted_records = access_counts.get("restricted_or_summary_only", 0)
    success_records = parse_counts.get("success", 0)

    report: dict[str, Any] = {
        "total_records": len(items),
        "inserted_records": inserted,
        "skipped_records": skipped,
        "public_records": public_records,
        "restricted_records": restricted_records,
        "success_records": success_records,
        "database_path": str(database_path),
    }

    # Add per-status breakdowns as separate columns (prefixed for clarity)
    for status, count in sorted(parse_counts.items()):
        report[f"parse_status__{status or 'empty'}"] = count
    for status, count in sorted(access_counts.items()):
        report[f"content_access_status__{status or 'empty'}"] = count

    return report


def write_report(report: dict[str, Any], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame([report]).to_csv(path, index=False, encoding="utf-8-sig")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%H:%M:%S",
    )

    args = parse_args()

    if not args.input_jsonl.exists():
        raise FileNotFoundError(
            f"Cannot find {args.input_jsonl}. Run process_legal_documents.py first."
        )

    items = read_jsonl(args.input_jsonl)
    logger.info("Read %d items from %s", len(items), args.input_jsonl)

    inserted, skipped = build_database(items, args.database)
    logger.info("Inserted %d, skipped %d", inserted, skipped)

    report = build_report(items, inserted, skipped, args.database)
    write_report(report, args.report_csv)

    # Summary
    print("\n" + "=" * 52)
    print("  Day 5 — Database Build Summary")
    print("=" * 52)
    print(f"  Total records       : {report['total_records']}")
    print(f"  Inserted            : {report['inserted_records']}")
    print(f"  Skipped             : {report['skipped_records']}")
    print(f"  Public              : {report['public_records']}")
    print(f"  Restricted          : {report['restricted_records']}")
    print(f"  Success             : {report['success_records']}")

    parse_keys = [k for k in report if k.startswith("parse_status__")]
    if parse_keys:
        print("\n  parse_status breakdown")
        for k in parse_keys:
            print(f"    {k.replace('parse_status__',''):<28}: {report[k]}")

    access_keys = [k for k in report if k.startswith("content_access_status__")]
    if access_keys:
        print("\n  content_access_status breakdown")
        for k in access_keys:
            print(f"    {k.replace('content_access_status__',''):<28}: {report[k]}")

    print("=" * 52)
    print(f"  Database  → {args.database}")
    print(f"  Report    → {args.report_csv}")


if __name__ == "__main__":
    main()