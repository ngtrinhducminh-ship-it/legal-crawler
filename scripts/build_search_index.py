"""
scripts/build_search_index.py — Day 9: build a SQLite FTS5 full-text search
index from the existing legal_documents table.

Offline only. No web requests. The main legal_documents table is never modified.

Input  : data/legal_documents.sqlite  (table: legal_documents)
Output : FTS5 virtual table 'legal_documents_fts' inside the same database
         reports/search_index_report.csv

Run with:
    PYTHONPATH=. python3 scripts/build_search_index.py
"""

import argparse
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

DEFAULT_DATABASE = Path("data/legal_documents.sqlite")
DEFAULT_REPORT_CSV = Path("reports/search_index_report.csv")

SOURCE_TABLE = "legal_documents"
FTS_TABLE = "legal_documents_fts"

# Columns indexed for full-text search (order matters for the INSERT below)
FTS_COLUMNS = [
    "title",
    "document_number",
    "summary",
    "content_text",
    "public_preview_text",
    "field_normalized",
    "status_normalized",
]


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Build a SQLite FTS5 full-text search index.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    p.add_argument("--database", type=Path, default=DEFAULT_DATABASE)
    p.add_argument("--report-csv", type=Path, default=DEFAULT_REPORT_CSV)
    return p.parse_args()


# ---------------------------------------------------------------------------
# Pre-flight checks
# ---------------------------------------------------------------------------

def check_fts5_supported(conn: sqlite3.Connection) -> None:
    """Exit with a clear message if this SQLite build lacks FTS5."""
    try:
        conn.execute("CREATE VIRTUAL TABLE temp._fts5_probe USING fts5(x)")
        conn.execute("DROP TABLE temp._fts5_probe")
    except sqlite3.OperationalError as exc:
        sys.exit(
            "ERROR: SQLite FTS5 is not supported by this Python's sqlite3 build.\n"
            f"       (detail: {exc})\n"
            "       Try a newer Python, or a SQLite compiled with FTS5 enabled."
        )


def check_source_table(conn: sqlite3.Connection) -> None:
    """Exit with a clear message if the legal_documents table is missing."""
    row = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
        (SOURCE_TABLE,),
    ).fetchone()
    if row is None:
        sys.exit(
            f"ERROR: Table '{SOURCE_TABLE}' not found in the database.\n"
            "       Run scripts/build_database.py first to create it."
        )


# ---------------------------------------------------------------------------
# Index building
# ---------------------------------------------------------------------------

def build_fts_index(conn: sqlite3.Connection) -> tuple[int, int]:
    """
    Drop and recreate the FTS5 table, then populate it from legal_documents.
    Returns (total_source_records, indexed_records).

    rowid of the FTS table is mapped to legal_documents.id so results can be
    joined back to the main table.
    """
    cur = conn.cursor()

    # Rebuild from scratch
    cur.execute(f"DROP TABLE IF EXISTS {FTS_TABLE}")
    cur.execute(
        f"CREATE VIRTUAL TABLE {FTS_TABLE} USING fts5("
        f"{', '.join(FTS_COLUMNS)}, "
        f"tokenize = 'unicode61'"
        f")"
    )

    total = conn.execute(f"SELECT COUNT(*) FROM {SOURCE_TABLE}").fetchone()[0]

    # Populate. Insert id into rowid so FTS rows map to legal_documents.id.
    select_cols = ", ".join(FTS_COLUMNS)
    insert_cols = ", ".join(FTS_COLUMNS)
    cur.execute(
        f"INSERT INTO {FTS_TABLE} (rowid, {insert_cols}) "
        f"SELECT id, {select_cols} FROM {SOURCE_TABLE}"
    )

    indexed = conn.execute(f"SELECT COUNT(*) FROM {FTS_TABLE}").fetchone()[0]

    conn.commit()
    return total, indexed


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------

def write_report(
    report: dict, path: Path
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame([report]).to_csv(path, index=False, encoding="utf-8-sig")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    args = parse_args()

    if not args.database.exists():
        sys.exit(
            f"ERROR: Database not found: {args.database}\n"
            "       Run scripts/build_database.py first."
        )

    conn = sqlite3.connect(args.database)
    try:
        check_fts5_supported(conn)
        check_source_table(conn)

        total, indexed = build_fts_index(conn)
    finally:
        conn.close()

    report = {
        "database_path": str(args.database),
        "source_table": SOURCE_TABLE,
        "fts_table": FTS_TABLE,
        "total_source_records": total,
        "indexed_records": indexed,
        "created_at": datetime.now().isoformat(timespec="seconds"),
    }
    write_report(report, args.report_csv)

    # Summary
    print("\n" + "=" * 52)
    print("  Day 9 — FTS5 Search Index Build")
    print("=" * 52)
    print(f"  Database            : {args.database}")
    print(f"  Source table        : {SOURCE_TABLE}")
    print(f"  FTS table           : {FTS_TABLE}")
    print(f"  Indexed columns     : {', '.join(FTS_COLUMNS)}")
    print(f"  Source records      : {total}")
    print(f"  Indexed records     : {indexed}")
    if total != indexed:
        print(f"  NOTE                : {total - indexed} record(s) not indexed")
    print("=" * 52)
    print(f"  Report  → {args.report_csv}")
    print(f"\n  Next: PYTHONPATH=. python3 scripts/search_fts.py --query \"thuế\"")


if __name__ == "__main__":
    main()