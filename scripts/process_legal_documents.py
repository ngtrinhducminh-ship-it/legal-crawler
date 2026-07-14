"""
scripts/process_legal_documents.py — Day 3 processing pipeline.

Reads   : data/legal_documents_parsed.jsonl
Writes  : data/legal_documents_processed.jsonl
          reports/legal_document_processing_report.csv
          reports/legal_document_duplicate_report.csv  (only if duplicates exist)

Pipeline
--------
  parsed JSONL
    → clean_item()        (cleaner.py)
    → normalize_item()    (normalizer.py)
    → deduplicate_items() (deduplicator.py)
    → processed JSONL + reports

Run with:
  PYTHONPATH=. python3 scripts/process_legal_documents.py
"""

import json
import logging
import os
from collections import Counter
from pathlib import Path
from typing import Any

import pandas as pd

from processors.cleaner import clean_item
from processors.deduplicator import deduplicate_items, quality_score
from processors.normalizer import normalize_item

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

INPUT_JSONL = Path("data/legal_documents_parsed.jsonl")
OUTPUT_JSONL = Path("data/legal_documents_processed.jsonl")
PROCESSING_REPORT_CSV = Path("reports/legal_document_processing_report.csv")
DUPLICATE_REPORT_CSV = Path("reports/legal_document_duplicate_report.csv")

# ---------------------------------------------------------------------------
# Report columns (order matters for readability)
# ---------------------------------------------------------------------------

REPORT_COLUMNS = [
    "source_url",
    "title",
    "parse_status",
    "content_access_status",
    "document_number",
    "issued_date",
    "effective_date",
    "expired_date",
    "status",
    "status_normalized",
    "field",
    "field_normalized",
    "date_order_valid",
    "is_draft",
    "content_length",
    "public_preview_length",
    "attachment_count",
    "quality_score",
]


# ---------------------------------------------------------------------------
# I/O helpers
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


def write_jsonl(items: list[dict[str, Any]], path: Path) -> None:
    """Atomic write: temp file → rename."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".jsonl.tmp")
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            for item in items:
                f.write(json.dumps(item, ensure_ascii=False) + "\n")
        os.replace(tmp, path)
    except Exception:
        tmp.unlink(missing_ok=True)
        raise


def write_csv(rows: list[dict], path: Path, columns: list[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(rows, columns=columns)
    df.to_csv(path, index=False, encoding="utf-8-sig")


# ---------------------------------------------------------------------------
# Report-row builder
# ---------------------------------------------------------------------------

def build_report_row(item: dict) -> dict:
    return {
        "source_url": item.get("source_url", ""),
        "title": item.get("title", ""),
        "parse_status": item.get("parse_status", ""),
        "content_access_status": item.get("content_access_status", ""),
        "document_number": item.get("document_number", ""),
        "issued_date": item.get("issued_date", ""),
        "effective_date": item.get("effective_date", ""),
        "expired_date": item.get("expired_date", ""),
        "status": item.get("status", ""),
        "status_normalized": item.get("status_normalized", ""),
        "field": item.get("field", ""),
        "field_normalized": item.get("field_normalized", ""),
        "date_order_valid": item.get("date_order_valid", True),
        "is_draft": item.get("is_draft", False),
        "content_length": len(item.get("content_text", "") or ""),
        "public_preview_length": len(item.get("public_preview_text", "") or ""),
        "attachment_count": len(item.get("attachments", []) or []),
        "quality_score": quality_score(item),
    }


# ---------------------------------------------------------------------------
# Summary printer
# ---------------------------------------------------------------------------

def print_summary(
    input_count: int,
    processed_count: int,
    deduped_count: int,
    duplicates_removed: int,
    items: list[dict],
) -> None:
    parse_counts = Counter(i.get("parse_status", "") for i in items)
    access_counts = Counter(i.get("content_access_status", "") for i in items)
    date_order_counts = Counter(i.get("date_order_valid", True) for i in items)

    print("\n" + "=" * 50)
    print("  Day 3 Processing Summary")
    print("=" * 50)
    print(f"  Input items          : {input_count}")
    print(f"  After cleaning       : {processed_count}")
    print(f"  After deduplication  : {deduped_count}")
    print(f"  Duplicates removed   : {duplicates_removed}")

    print("\n  parse_status")
    for status, count in sorted(parse_counts.items()):
        print(f"    {status:<28}: {count}")

    print("\n  content_access_status")
    for status, count in sorted(access_counts.items()):
        print(f"    {status:<28}: {count}")

    print("\n  date_order_valid")
    for valid, count in sorted(date_order_counts.items(), key=lambda x: str(x[0])):
        label = "valid" if valid else "INVALID (effective < issued)"
        print(f"    {label:<36}: {count}")

    print("=" * 50)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%H:%M:%S",
    )

    if not INPUT_JSONL.exists():
        raise FileNotFoundError(
            f"Cannot find {INPUT_JSONL}. Run parse_legal_documents.py first."
        )

    # 1. Read
    raw_items = read_jsonl(INPUT_JSONL)
    input_count = len(raw_items)
    logger.info("Read %d items from %s", input_count, INPUT_JSONL)

    # 2. Clean → normalise
    processed: list[dict] = []
    for item in raw_items:
        item = clean_item(item)
        item = normalize_item(item)
        processed.append(item)

    processed_count = len(processed)
    logger.info("Cleaned and normalised %d items", processed_count)

    # 3. Deduplicate
    kept, duplicate_rows = deduplicate_items(processed)
    deduped_count = len(kept)
    duplicates_removed = len(duplicate_rows)
    logger.info(
        "Deduplication: kept %d, removed %d duplicates",
        deduped_count,
        duplicates_removed,
    )

    # 4. Write processed JSONL
    write_jsonl(kept, OUTPUT_JSONL)
    logger.info("Wrote %s", OUTPUT_JSONL)

    # 5. Write processing report
    report_rows = [build_report_row(item) for item in kept]
    write_csv(report_rows, PROCESSING_REPORT_CSV, columns=REPORT_COLUMNS)
    logger.info("Wrote %s", PROCESSING_REPORT_CSV)

    # 6. Write duplicate report (only if needed)
    if duplicate_rows:
        write_csv(duplicate_rows, DUPLICATE_REPORT_CSV)
        logger.info("Wrote %s (%d rows)", DUPLICATE_REPORT_CSV, len(duplicate_rows))
    else:
        logger.info("No duplicates found — skipping duplicate report")

    # 7. Summary
    print_summary(input_count, processed_count, deduped_count, duplicates_removed, kept)
    print(f"\n  Output  → {OUTPUT_JSONL}")
    print(f"  Report  → {PROCESSING_REPORT_CSV}")
    if duplicate_rows:
        print(f"  Dupes   → {DUPLICATE_REPORT_CSV}")


if __name__ == "__main__":
    main()