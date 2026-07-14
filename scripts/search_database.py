"""
scripts/search_database.py — Day 5: search the offline SQLite legal-document
database.

Offline only. No web requests.

Input: data/legal_documents.sqlite

Examples:
    PYTHONPATH=. python3 scripts/search_database.py --query "thuế"
    PYTHONPATH=. python3 scripts/search_database.py --query "quyết định" --limit 5
    PYTHONPATH=. python3 scripts/search_database.py --content-access-status public
    PYTHONPATH=. python3 scripts/search_database.py --parse-status success --limit 20
"""

import argparse
import sqlite3
from pathlib import Path
from typing import Any

DEFAULT_DATABASE = Path("data/legal_documents.sqlite")
TABLE_NAME = "legal_documents"

# Columns searched when --query is provided
KEYWORD_COLUMNS = ["title", "document_number", "summary", "content_text"]

# Columns shown in the result output
DISPLAY_COLUMNS = [
    "title", "document_number", "issued_date", "effective_date",
    "status_normalized", "field_normalized", "content_access_status", "source_url",
]


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Search the offline legal-document SQLite database.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    p.add_argument("--database", type=Path, default=DEFAULT_DATABASE)
    p.add_argument("--query", type=str, default="",
                   help="Keyword searched in title, document_number, summary, content_text")
    p.add_argument("--status-normalized", type=str, default="",
                   help="Filter by status_normalized (e.g. active, expired)")
    p.add_argument("--field-normalized", type=str, default="",
                   help="Filter by field_normalized (substring match)")
    p.add_argument("--parse-status", type=str, default="",
                   help="Filter by parse_status (e.g. success, partial, restricted)")
    p.add_argument("--content-access-status", type=str, default="",
                   help="Filter by content_access_status (e.g. public, restricted_or_summary_only)")
    p.add_argument("--limit", type=int, default=10,
                   help="Maximum number of results to show")
    return p.parse_args()


# ---------------------------------------------------------------------------
# Query building
# ---------------------------------------------------------------------------

def build_query(args: argparse.Namespace) -> tuple[str, list[Any]]:
    """
    Build a parameterised SELECT statement from the CLI arguments.
    Returns (sql, params).
    """
    where_clauses: list[str] = []
    params: list[Any] = []

    # Keyword search across several columns
    if args.query:
        like = f"%{args.query}%"
        keyword_or = " OR ".join(f"{col} LIKE ?" for col in KEYWORD_COLUMNS)
        where_clauses.append(f"({keyword_or})")
        params.extend([like] * len(KEYWORD_COLUMNS))

    # Exact-match filters
    if args.status_normalized:
        where_clauses.append("status_normalized = ?")
        params.append(args.status_normalized)

    if args.parse_status:
        where_clauses.append("parse_status = ?")
        params.append(args.parse_status)

    if args.content_access_status:
        where_clauses.append("content_access_status = ?")
        params.append(args.content_access_status)

    # Substring filter (field names vary, so LIKE is more forgiving)
    if args.field_normalized:
        where_clauses.append("field_normalized LIKE ?")
        params.append(f"%{args.field_normalized}%")

    where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""

    sql = f"""
        SELECT {', '.join(DISPLAY_COLUMNS)}
        FROM {TABLE_NAME}
        {where_sql}
        ORDER BY issued_date DESC
        LIMIT ?
    """
    params.append(args.limit)

    return sql, params


# ---------------------------------------------------------------------------
# Result printing
# ---------------------------------------------------------------------------

def print_results(rows: list[sqlite3.Row]) -> None:
    if not rows:
        print("\nNo matching documents found.\n")
        return

    print(f"\nFound {len(rows)} document(s):\n")
    print("=" * 72)

    for i, row in enumerate(rows, 1):
        title = row["title"] or "(no title)"
        print(f"[{i}] {title}")
        print(f"      Document number : {row['document_number'] or '-'}")
        print(f"      Issued date     : {row['issued_date'] or '-'}")
        print(f"      Effective date  : {row['effective_date'] or '-'}")
        print(f"      Status          : {row['status_normalized'] or '-'}")
        print(f"      Field           : {row['field_normalized'] or '-'}")
        print(f"      Access status   : {row['content_access_status'] or '-'}")
        print(f"      Source URL      : {row['source_url'] or '-'}")
        print("-" * 72)

    print()


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    args = parse_args()

    if not args.database.exists():
        raise FileNotFoundError(
            f"Cannot find {args.database}. Run build_database.py first."
        )

    sql, params = build_query(args)

    conn = sqlite3.connect(args.database)
    try:
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        cur.execute(sql, params)
        rows = cur.fetchall()
    finally:
        conn.close()

    # Show the active filters for context
    active_filters = []
    if args.query:
        active_filters.append(f'query="{args.query}"')
    if args.status_normalized:
        active_filters.append(f"status_normalized={args.status_normalized}")
    if args.field_normalized:
        active_filters.append(f"field_normalized~{args.field_normalized}")
    if args.parse_status:
        active_filters.append(f"parse_status={args.parse_status}")
    if args.content_access_status:
        active_filters.append(f"content_access_status={args.content_access_status}")

    if active_filters:
        print("Filters: " + ", ".join(active_filters))
    else:
        print("Filters: none (showing most recent documents)")

    print_results(rows)


if __name__ == "__main__":
    main()