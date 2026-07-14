"""
scripts/search_fts.py — Day 9: full-text search over the FTS5 index.

Offline only. No web requests.

Input: data/legal_documents.sqlite
       (requires the 'legal_documents_fts' table built by build_search_index.py)

Examples:
    PYTHONPATH=. python3 scripts/search_fts.py --query "thuế"
    PYTHONPATH=. python3 scripts/search_fts.py --query "hải quan" --limit 5
    PYTHONPATH=. python3 scripts/search_fts.py --query "thuế" --content-access-status public
    PYTHONPATH=. python3 scripts/search_fts.py --query "thuế" --export-csv data/search_results_thue.csv
    PYTHONPATH=. python3 scripts/search_fts.py --query "thuế" --export-json data/search_results_thue.json
"""

import argparse
import json
import sqlite3
import sys
from pathlib import Path

import pandas as pd

DEFAULT_DATABASE = Path("data/legal_documents.sqlite")
SOURCE_TABLE = "legal_documents"
FTS_TABLE = "legal_documents_fts"

# Columns written when exporting results
EXPORT_COLUMNS = [
    "title",
    "document_number",
    "issued_date",
    "effective_date",
    "status_normalized",
    "field_normalized",
    "content_access_status",
    "parse_status",
    "bm25_score",
    "snippet",
    "source_url",
]


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Full-text search over the legal_documents FTS5 index.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    p.add_argument("--query", required=True, help="Full-text search query")
    p.add_argument("--database", type=Path, default=DEFAULT_DATABASE)
    p.add_argument("--limit", type=int, default=10)
    p.add_argument("--content-access-status", type=str, default="")
    p.add_argument("--parse-status", type=str, default="")
    p.add_argument("--status-normalized", type=str, default="")
    p.add_argument("--field-normalized", type=str, default="")
    p.add_argument("--export-csv", type=Path, default=None)
    p.add_argument("--export-json", type=Path, default=None)
    return p.parse_args()


# ---------------------------------------------------------------------------
# Pre-flight checks
# ---------------------------------------------------------------------------

def ensure_database(database: Path) -> None:
    if not database.exists():
        sys.exit(
            f"ERROR: Database not found: {database}\n"
            "       Run scripts/build_database.py and scripts/build_search_index.py first."
        )


def ensure_table(conn: sqlite3.Connection, table: str, hint: str) -> None:
    row = conn.execute(
        "SELECT name FROM sqlite_master WHERE name=? AND type IN ('table','view')",
        (table,),
    ).fetchone()
    if row is None:
        sys.exit(f"ERROR: Table '{table}' not found.\n       {hint}")


def check_fts5_supported(conn: sqlite3.Connection) -> None:
    try:
        conn.execute("CREATE VIRTUAL TABLE temp._fts5_probe USING fts5(x)")
        conn.execute("DROP TABLE temp._fts5_probe")
    except sqlite3.OperationalError as exc:
        sys.exit(
            "ERROR: SQLite FTS5 is not supported by this Python's sqlite3 build.\n"
            f"       (detail: {exc})"
        )


# ---------------------------------------------------------------------------
# Search
# ---------------------------------------------------------------------------

def run_search(conn: sqlite3.Connection, args: argparse.Namespace) -> list[dict]:
    """
    Run the FTS MATCH query, join back to legal_documents for metadata,
    rank by bm25 (lower = better match), and apply optional filters.
    """
    # snippet(): column index 3 = content_text within the FTS table
    # (0=title,1=document_number,2=summary,3=content_text,4=public_preview_text,...)
    sql = f"""
        SELECT
            d.title                 AS title,
            d.document_number       AS document_number,
            d.issued_date           AS issued_date,
            d.effective_date        AS effective_date,
            d.status_normalized     AS status_normalized,
            d.field_normalized      AS field_normalized,
            d.content_access_status AS content_access_status,
            d.parse_status          AS parse_status,
            d.source_url            AS source_url,
            bm25({FTS_TABLE})       AS bm25_score,
            snippet({FTS_TABLE}, 3, '[', ']', ' … ', 12) AS snippet
        FROM {FTS_TABLE} f
        JOIN {SOURCE_TABLE} d ON d.id = f.rowid
        WHERE {FTS_TABLE} MATCH ?
    """
    params: list = [args.query]

    # Optional exact-match filters
    if args.content_access_status:
        sql += " AND d.content_access_status = ?"
        params.append(args.content_access_status)
    if args.parse_status:
        sql += " AND d.parse_status = ?"
        params.append(args.parse_status)
    if args.status_normalized:
        sql += " AND d.status_normalized = ?"
        params.append(args.status_normalized)
    if args.field_normalized:
        sql += " AND d.field_normalized LIKE ?"
        params.append(f"%{args.field_normalized}%")

    sql += " ORDER BY bm25_score ASC LIMIT ?"
    params.append(args.limit)

    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(sql, params).fetchall()
    except sqlite3.OperationalError as exc:
        # Most commonly an invalid FTS query syntax
        sys.exit(
            f"ERROR: Search failed: {exc}\n"
            "       Check your --query syntax (FTS5 treats characters like "
            '"(", ")", "*", and ":" specially).'
        )

    results = []
    for r in rows:
        d = dict(r)
        # Round score for readability; keep a number for export
        if d.get("bm25_score") is not None:
            d["bm25_score"] = round(d["bm25_score"], 4)
        # snippet can be None if content_text was empty (e.g. restricted pages)
        if not d.get("snippet"):
            d["snippet"] = ""
        results.append(d)
    return results


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------

def print_results(results: list[dict], args: argparse.Namespace) -> None:
    # Show active filters for context
    filters = [f'query="{args.query}"']
    if args.content_access_status:
        filters.append(f"content_access_status={args.content_access_status}")
    if args.parse_status:
        filters.append(f"parse_status={args.parse_status}")
    if args.status_normalized:
        filters.append(f"status_normalized={args.status_normalized}")
    if args.field_normalized:
        filters.append(f"field_normalized~{args.field_normalized}")
    print("Filters: " + ", ".join(filters))

    if not results:
        print("\nNo matching documents found.\n")
        return

    print(f"\nFound {len(results)} result(s), best match first:\n")
    print("=" * 74)
    for i, d in enumerate(results, 1):
        print(f"[{i}] {d['title'] or '(no title)'}")
        print(f"      Document number : {d['document_number'] or '-'}")
        print(f"      Issued date     : {d['issued_date'] or '-'}")
        print(f"      Effective date  : {d['effective_date'] or '-'}")
        print(f"      Status          : {d['status_normalized'] or '-'}")
        print(f"      Field           : {d['field_normalized'] or '-'}")
        print(f"      Access status   : {d['content_access_status'] or '-'}")
        print(f"      BM25 score      : {d['bm25_score']}  (lower = better)")
        if d["snippet"]:
            print(f"      Snippet         : {d['snippet']}")
        print(f"      Source URL      : {d['source_url'] or '-'}")
        print("-" * 74)
    print()


def export_results(results: list[dict], args: argparse.Namespace) -> None:
    # Normalise to the fixed export column set
    rows = [{col: r.get(col, "") for col in EXPORT_COLUMNS} for r in results]

    if args.export_csv:
        args.export_csv.parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(rows, columns=EXPORT_COLUMNS).to_csv(
            args.export_csv, index=False, encoding="utf-8-sig"
        )
        print(f"  Exported CSV  → {args.export_csv}  ({len(rows)} rows)")

    if args.export_json:
        args.export_json.parent.mkdir(parents=True, exist_ok=True)
        with open(args.export_json, "w", encoding="utf-8") as f:
            json.dump(rows, f, ensure_ascii=False, indent=2)
        print(f"  Exported JSON → {args.export_json}  ({len(rows)} rows)")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    args = parse_args()

    ensure_database(args.database)

    conn = sqlite3.connect(args.database)
    try:
        check_fts5_supported(conn)
        ensure_table(
            conn, SOURCE_TABLE,
            "Run scripts/build_database.py first.",
        )
        ensure_table(
            conn, FTS_TABLE,
            "The FTS index has not been built yet. "
            "Run: PYTHONPATH=. python3 scripts/build_search_index.py",
        )

        results = run_search(conn, args)
    finally:
        conn.close()

    print_results(results, args)
    if args.export_csv or args.export_json:
        export_results(results, args)


if __name__ == "__main__":
    main()