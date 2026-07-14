"""
Build a demo unified record file that combines existing legal_document records
with one offline-parsed legal_news sample.

This does not overwrite the stable main unified dataset.

Inputs:
  data/legal_records_processed.jsonl
  data/local_html_outputs/legal_news_sample_parsed.json

Outputs:
  data/legal_records_processed_multisource_demo.jsonl
  reports/multisource_demo_report.csv
"""

from __future__ import annotations

import csv
import json
from pathlib import Path


LEGAL_RECORDS_JSONL = Path("data/legal_records_processed.jsonl")
LEGAL_NEWS_SAMPLE_JSON = Path("data/local_html_outputs/legal_news_sample_parsed.json")

OUTPUT_JSONL = Path("data/legal_records_processed_multisource_demo.jsonl")
OUTPUT_REPORT = Path("reports/multisource_demo_report.csv")


def read_jsonl(path: Path) -> list[dict]:
    records = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    return records


def write_jsonl(path: Path, records: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for record in records:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")


def main() -> None:
    if not LEGAL_RECORDS_JSONL.exists():
        raise SystemExit(f"Missing input: {LEGAL_RECORDS_JSONL}")

    if not LEGAL_NEWS_SAMPLE_JSON.exists():
        raise SystemExit(f"Missing input: {LEGAL_NEWS_SAMPLE_JSON}")

    records = read_jsonl(LEGAL_RECORDS_JSONL)
    news_record = json.loads(LEGAL_NEWS_SAMPLE_JSON.read_text(encoding="utf-8"))

    existing_ids = {record.get("record_id") for record in records}

    news_record["record_id"] = "legal_news_demo_001"
    news_record["source_name"] = "LuatVietnam"
    news_record["source_type"] = "legal_news"

    if news_record["record_id"] not in existing_ids:
        records.append(news_record)

    write_jsonl(OUTPUT_JSONL, records)

    counts = {}
    access_counts = {}

    for record in records:
        source_type = record.get("source_type", "unknown")
        access_status = record.get("content_access_status", "unknown")

        counts[source_type] = counts.get(source_type, 0) + 1
        access_counts[access_status] = access_counts.get(access_status, 0) + 1

    OUTPUT_REPORT.parent.mkdir(parents=True, exist_ok=True)

    with OUTPUT_REPORT.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["metric", "value", "count"])

        for source_type, count in sorted(counts.items()):
            writer.writerow(["source_type", source_type, count])

        for access_status, count in sorted(access_counts.items()):
            writer.writerow(["content_access_status", access_status, count])

        writer.writerow(["total_records", "all", len(records)])

    print("Multisource demo build complete")
    print(f"Output JSONL : {OUTPUT_JSONL}")
    print(f"Report CSV   : {OUTPUT_REPORT}")
    print()
    print("Source type counts:")
    for source_type, count in sorted(counts.items()):
        print(f"- {source_type}: {count}")


if __name__ == "__main__":
    main()
