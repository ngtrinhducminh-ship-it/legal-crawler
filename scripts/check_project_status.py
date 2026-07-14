"""
check_project_status.py — Quick project health check.

Run:
PYTHONPATH=. python3 scripts/check_project_status.py
"""

from pathlib import Path
import json
import sqlite3
import pandas as pd


FILES_TO_CHECK = [
    "data/sample_urls_filled.csv",
    "data/legal_documents_parsed.jsonl",
    "data/legal_documents_processed.jsonl",
    "data/legal_documents.sqlite",
    "reports/legal_document_processing_report.csv",
    "reports/database_build_report.csv",
    "reports/data_quality_summary.csv",
    "reports/missing_fields_summary.csv",
    "reports/document_type_summary.csv",
    "reports/content_quality_summary.csv",
    "reports/search_index_report.csv",
    "data/legal_documents_export.csv",
    "data/legal_documents_export.json",
    "data/exports/attachment_manifest.json",
    "reports/markdown_export_report.csv",
    "reports/attachment_manifest_report.csv",
    "schemas/unified_legal_record.schema.json",
    "schemas/source_type_registry.json",
    "data/legal_records_processed.jsonl",
    "data/legal_records_export.csv",
    "data/legal_records_export.json",
    "reports/source_type_summary.csv",
    "reports/unified_legal_records_report.csv",
    "README.md",
    "requirements.txt",
]


def check_files() -> None:
    print("\n=== File check ===")
    for file_path in FILES_TO_CHECK:
        path = Path(file_path)
        status = "OK" if path.exists() else "MISSING"
        print(f"{status:8} {file_path}")


def check_processing_report() -> None:
    path = Path("reports/legal_document_processing_report.csv")
    print("\n=== Processing report ===")

    if not path.exists():
        print("MISSING reports/legal_document_processing_report.csv")
        return

    df = pd.read_csv(path, encoding="utf-8-sig")

    print("Total processed:", len(df))

    if "parse_status" in df.columns:
        print("\nparse_status:")
        print(df["parse_status"].value_counts(dropna=False))

    if "content_access_status" in df.columns:
        print("\ncontent_access_status:")
        print(df["content_access_status"].value_counts(dropna=False))

    if "date_order_valid" in df.columns:
        print("\ndate_order_valid:")
        print(df["date_order_valid"].value_counts(dropna=False))

        bad = df[df["date_order_valid"] == False]
        print("\nBad date-order rows:", len(bad))


def check_database() -> None:
    path = Path("data/legal_documents.sqlite")
    print("\n=== SQLite database ===")

    if not path.exists():
        print("MISSING data/legal_documents.sqlite")
        return

    conn = sqlite3.connect(path)
    cur = conn.cursor()

    try:
        cur.execute("SELECT COUNT(*) FROM legal_documents")
        print("Total rows:", cur.fetchone()[0])

        cur.execute("""
            SELECT content_access_status, COUNT(*)
            FROM legal_documents
            GROUP BY content_access_status
        """)

        print("\ncontent_access_status:")
        for row in cur.fetchall():
            print(row)

    except sqlite3.Error as exc:
        print("Database check error:", exc)

    finally:
        conn.close()


def check_fts_index() -> None:
    path = Path("data/legal_documents.sqlite")
    print("\n=== FTS search index ===")

    if not path.exists():
        print("MISSING data/legal_documents.sqlite")
        return

    conn = sqlite3.connect(path)
    cur = conn.cursor()

    try:
        cur.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
              AND name = 'legal_documents_fts'
        """)
        exists = cur.fetchone() is not None

        if not exists:
            print("MISSING legal_documents_fts")
            print("Run: PYTHONPATH=. python3 scripts/build_search_index.py")
            return

        print("legal_documents_fts: OK")

        cur.execute("SELECT COUNT(*) FROM legal_documents_fts")
        print("FTS rows:", cur.fetchone()[0])

        cur.execute("""
            SELECT title
            FROM legal_documents_fts
            WHERE legal_documents_fts MATCH 'thuế'
            LIMIT 1
        """)
        sample = cur.fetchone()
        print("Sample FTS query:", "OK" if sample else "NO RESULT")

    except sqlite3.Error as exc:
        print("FTS check error:", exc)

    finally:
        conn.close()


def check_exports() -> None:
    """Check the Day 10 Markdown and attachment-manifest outputs.

    These are optional: if they are missing we print a clear hint to run the
    export scripts rather than failing the health check harshly.
    """
    print("\n=== Markdown and attachment exports ===")

    # Markdown directory + file count
    md_dir = Path("data/exports/markdown")
    if md_dir.is_dir():
        md_files = sorted(md_dir.glob("*.md"))
        print("Markdown directory: OK")
        print("Markdown files:", len(md_files))
    else:
        print("Markdown directory: MISSING")
        print("  run: PYTHONPATH=. python3 scripts/export_legal_markdown.py")

    # Attachment manifest JSON + item count
    manifest_path = Path("data/exports/attachment_manifest.json")
    if manifest_path.exists():
        print("Attachment manifest: OK")
        try:
            with open(manifest_path, encoding="utf-8") as f:
                manifest = json.load(f)
            count = len(manifest) if isinstance(manifest, list) else 0
            print("Manifest items:", count)
        except (json.JSONDecodeError, OSError) as exc:
            print("Manifest items: ERROR reading manifest:", exc)
    else:
        print("Attachment manifest: MISSING")
        print("  run: PYTHONPATH=. python3 scripts/export_attachment_manifest.py")

    # Reports
    md_report = Path("reports/markdown_export_report.csv")
    if md_report.exists():
        print("Markdown report: OK")
    else:
        print("Markdown report: MISSING")
        print("  run: PYTHONPATH=. python3 scripts/export_legal_markdown.py")

    att_report = Path("reports/attachment_manifest_report.csv")
    if att_report.exists():
        print("Attachment report: OK")
    else:
        print("Attachment report: MISSING")
        print("  run: PYTHONPATH=. python3 scripts/export_attachment_manifest.py")


def check_unified_records() -> None:
    """Check the Task 1 unified legal-record outputs.

    Optional: if files are missing, print a clear hint rather than failing hard.
    """
    print("\n=== Unified legal records ===")

    schema_path = Path("schemas/unified_legal_record.schema.json")
    registry_path = Path("schemas/source_type_registry.json")
    print("Unified schema:", "OK" if schema_path.exists() else "MISSING")
    print("Source type registry:", "OK" if registry_path.exists() else "MISSING")

    jsonl_path = Path("data/legal_records_processed.jsonl")
    if jsonl_path.exists():
        print("Unified JSONL: OK")
        try:
            records = [
                json.loads(line)
                for line in jsonl_path.read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            print("Unified records:", len(records))
            counts: dict = {}
            for r in records:
                st = r.get("source_type", "unknown")
                counts[st] = counts.get(st, 0) + 1
            print("Source types:")
            for st, c in sorted(counts.items()):
                print(f"  {st}: {c}")
        except (json.JSONDecodeError, OSError) as exc:
            print("Unified records: ERROR reading JSONL:", exc)
    else:
        print("Unified JSONL: MISSING")
        print("  run: PYTHONPATH=. python3 scripts/build_unified_legal_records.py")

    csv_path = Path("data/legal_records_export.csv")
    print("Unified CSV export:", "OK" if csv_path.exists() else "MISSING")

    json_path = Path("data/legal_records_export.json")
    print("Unified JSON export:", "OK" if json_path.exists() else "MISSING")

    st_report = Path("reports/source_type_summary.csv")
    print("Source type report:", "OK" if st_report.exists() else "MISSING")

    unified_report = Path("reports/unified_legal_records_report.csv")
    print("Unified records report:", "OK" if unified_report.exists() else "MISSING")

    if not jsonl_path.exists():
        print("  run: PYTHONPATH=. python3 scripts/build_unified_legal_records.py")


def main() -> None:
    print("Checking LuatVietnam legal crawler project status...")
    check_files()
    check_processing_report()
    check_database()
    check_fts_index()
    check_exports()
    check_unified_records()
    print("\nDONE: project status check complete.")


if __name__ == "__main__":
    main()