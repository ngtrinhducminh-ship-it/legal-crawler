"""
Export multisource demo records to CSV, JSON, Markdown, and report.

Input:
  data/legal_records_processed_multisource_demo.jsonl

Outputs:
  data/legal_records_multisource_demo_export.csv
  data/legal_records_multisource_demo_export.json
  data/exports/multisource_demo_markdown/*.md
  reports/multisource_demo_export_report.csv
"""

from __future__ import annotations

import csv
import json
import re
from pathlib import Path


INPUT_JSONL = Path("data/legal_records_processed_multisource_demo.jsonl")
OUTPUT_CSV = Path("data/legal_records_multisource_demo_export.csv")
OUTPUT_JSON = Path("data/legal_records_multisource_demo_export.json")
OUTPUT_MD_DIR = Path("data/exports/multisource_demo_markdown")
OUTPUT_REPORT = Path("reports/multisource_demo_export_report.csv")


def read_jsonl(path: Path) -> list[dict]:
    records = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    return records


def safe_filename(text: str, max_len: int = 90) -> str:
    text = text.lower()
    text = re.sub(r"[^\w\s-]", "", text, flags=re.UNICODE)
    text = re.sub(r"\s+", "-", text).strip("-")
    return text[:max_len] or "record"


def flatten_record(record: dict) -> dict:
    metadata = record.get("metadata", {}) or {}
    quality = record.get("quality", {}) or {}

    return {
        "record_id": record.get("record_id", ""),
        "source_name": record.get("source_name", ""),
        "source_type": record.get("source_type", ""),
        "source_url": record.get("source_url", ""),
        "title": record.get("title", ""),
        "summary": record.get("summary", ""),
        "field": record.get("field", ""),
        "category": record.get("category", ""),
        "published_date": record.get("published_date", ""),
        "parse_status": record.get("parse_status", ""),
        "content_access_status": record.get("content_access_status", ""),
        "content_length": quality.get("content_length", ""),
        "author": metadata.get("author", ""),
        "news_category": metadata.get("news_category", ""),
    }


def write_markdown(record: dict, output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)

    record_id = record.get("record_id", "record")
    source_type = record.get("source_type", "unknown")
    title = record.get("title", "Untitled")
    metadata = record.get("metadata", {}) or {}
    quality = record.get("quality", {}) or {}

    filename = f"{source_type}_{safe_filename(record_id)}.md"
    path = output_dir / filename

    lines = [
        f"# {title}",
        "",
        "## Metadata",
        "",
        f"- Record ID: `{record_id}`",
        f"- Source type: `{source_type}`",
        f"- Source name: `{record.get('source_name', '')}`",
        f"- Source URL: {record.get('source_url', '')}",
        f"- Published date: {record.get('published_date', '')}",
        f"- Category: {record.get('category', '')}",
        f"- Field: {record.get('field', '')}",
        f"- Parse status: `{record.get('parse_status', '')}`",
        f"- Access status: `{record.get('content_access_status', '')}`",
        f"- Author: {metadata.get('author', '')}",
        f"- Content length: {quality.get('content_length', '')}",
        "",
        "## Summary",
        "",
        record.get("summary", "") or "_No summary extracted._",
        "",
        "## Content",
        "",
        record.get("content_text", "") or record.get("public_preview_text", "") or "_No public content extracted._",
        "",
    ]

    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    if not INPUT_JSONL.exists():
        raise SystemExit(f"Missing input: {INPUT_JSONL}")

    records = read_jsonl(INPUT_JSONL)

    OUTPUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_MD_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_REPORT.parent.mkdir(parents=True, exist_ok=True)

    flat = [flatten_record(record) for record in records]

    with OUTPUT_CSV.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(flat[0].keys()))
        writer.writeheader()
        writer.writerows(flat)

    OUTPUT_JSON.write_text(
        json.dumps(records, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    for old_file in OUTPUT_MD_DIR.glob("*.md"):
        old_file.unlink()

    for record in records:
        write_markdown(record, OUTPUT_MD_DIR)

    source_counts = {}
    access_counts = {}

    for record in records:
        source_type = record.get("source_type", "unknown")
        access_status = record.get("content_access_status", "unknown")
        source_counts[source_type] = source_counts.get(source_type, 0) + 1
        access_counts[access_status] = access_counts.get(access_status, 0) + 1

    with OUTPUT_REPORT.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["metric", "value", "count"])

        writer.writerow(["total_records", "all", len(records)])
        writer.writerow(["markdown_files", "all", len(list(OUTPUT_MD_DIR.glob("*.md")))])

        for source_type, count in sorted(source_counts.items()):
            writer.writerow(["source_type", source_type, count])

        for access_status, count in sorted(access_counts.items()):
            writer.writerow(["content_access_status", access_status, count])

    print("Multisource demo export complete")
    print(f"Records exported : {len(records)}")
    print(f"CSV              : {OUTPUT_CSV}")
    print(f"JSON             : {OUTPUT_JSON}")
    print(f"Markdown dir     : {OUTPUT_MD_DIR}")
    print(f"Report           : {OUTPUT_REPORT}")


if __name__ == "__main__":
    main()
