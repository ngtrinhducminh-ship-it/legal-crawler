"""
demo_project.py — Lightweight demo for the LuatVietnam legal crawler project.

Run:
PYTHONPATH=. python3 scripts/demo_project.py
"""

import sqlite3
from pathlib import Path


DATABASE = Path("data/legal_documents.sqlite")


def print_database_summary() -> None:
    print("\n=== Database summary ===")

    if not DATABASE.exists():
        print("Missing database:", DATABASE)
        return

    conn = sqlite3.connect(DATABASE)
    cur = conn.cursor()

    try:
        cur.execute("SELECT COUNT(*) FROM legal_documents")
        print("Total rows:", cur.fetchone()[0])

        cur.execute("""
            SELECT content_access_status, COUNT(*)
            FROM legal_documents
            GROUP BY content_access_status
        """)
        print("\nContent access:")
        for status, count in cur.fetchall():
            print(f"- {status}: {count}")

        cur.execute("""
            SELECT parse_status, COUNT(*)
            FROM legal_documents
            GROUP BY parse_status
        """)
        print("\nParse status:")
        for status, count in cur.fetchall():
            print(f"- {status}: {count}")

    finally:
        conn.close()


def print_sample_search_results(keyword: str = "thuế", limit: int = 5) -> None:
    print(f"\n=== Sample search: {keyword!r} ===")

    if not DATABASE.exists():
        print("Missing database:", DATABASE)
        return

    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    try:
        like_query = f"%{keyword}%"
        cur.execute(
            """
            SELECT
                title,
                document_number,
                issued_date,
                effective_date,
                content_access_status,
                source_url
            FROM legal_documents
            WHERE
                title LIKE ?
                OR document_number LIKE ?
                OR summary LIKE ?
                OR content_text LIKE ?
                OR public_preview_text LIKE ?
            ORDER BY issued_date DESC
            LIMIT ?
            """,
            (like_query, like_query, like_query, like_query, like_query, limit),
        )

        rows = cur.fetchall()

        if not rows:
            print("No results found.")
            return

        for i, row in enumerate(rows, start=1):
            print("-" * 72)
            print(f"[{i}] {row['title']}")
            print("    Document number:", row["document_number"] or "-")
            print("    Issued date    :", row["issued_date"] or "-")
            print("    Effective date :", row["effective_date"] or "-")
            print("    Access status  :", row["content_access_status"] or "-")
            print("    Source URL     :", row["source_url"] or "-")

    finally:
        conn.close()


def main() -> None:
    print("LuatVietnam Legal Crawler — Demo")
    print_database_summary()
    print_sample_search_results("thuế", 5)
    print("\nDONE: demo complete.")


if __name__ == "__main__":
    main()
