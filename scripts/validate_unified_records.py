"""
Validate unified legal records against source-type registry.

Inputs:
  configs/source_type_registry.json
  data/legal_records_processed.jsonl
  data/legal_records_processed_multisource_demo.jsonl

Outputs:
  reports/unified_record_validation_report.csv
  reports/unified_record_validation_summary.md
"""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any


REGISTRY_PATH = Path("configs/source_type_registry.json")
INPUTS = [
    ("production", Path("data/legal_records_processed.jsonl")),
    ("multisource_demo", Path("data/legal_records_processed_multisource_demo.jsonl")),
]

OUTPUT_CSV = Path("reports/unified_record_validation_report.csv")
OUTPUT_MD = Path("reports/unified_record_validation_summary.md")


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []

    records = []
    with path.open("r", encoding="utf-8") as f:
        for line_no, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
                record["_line_no"] = line_no
                records.append(record)
            except json.JSONDecodeError:
                records.append({
                    "_line_no": line_no,
                    "_invalid_json": True,
                    "_raw": line,
                })

    return records


def has_value(record: dict[str, Any], field: str) -> bool:
    value = record.get(field)

    if value is None:
        return False

    if isinstance(value, str) and not value.strip():
        return False

    if isinstance(value, list) and not value:
        return False

    if isinstance(value, dict) and not value:
        return False

    return True


def validate_record(dataset_name: str, record: dict[str, Any], registry: dict[str, Any]) -> dict[str, Any]:
    record_id = record.get("record_id", "")
    source_type = record.get("source_type", "unknown")

    if record.get("_invalid_json"):
        return {
            "dataset": dataset_name,
            "line_no": record.get("_line_no", ""),
            "record_id": record_id,
            "source_type": source_type,
            "validation_status": "invalid_json",
            "missing_common_fields": "",
            "missing_source_fields": "",
            "unknown_source_type": "",
            "notes": "Invalid JSON line",
        }

    if source_type not in registry:
        return {
            "dataset": dataset_name,
            "line_no": record.get("_line_no", ""),
            "record_id": record_id,
            "source_type": source_type,
            "validation_status": "failed",
            "missing_common_fields": "",
            "missing_source_fields": "",
            "unknown_source_type": source_type,
            "notes": "Unknown source_type not found in registry",
        }

    spec = registry[source_type]

    common_fields = spec.get("required_common_fields", [])
    source_fields = spec.get("required_source_fields", [])

    missing_common = [field for field in common_fields if not has_value(record, field)]
    missing_source = [field for field in source_fields if not has_value(record, field)]

    # For restricted legal documents, source-specific fields may legitimately be partial.
    access_status = record.get("content_access_status", "")
    if source_type == "legal_document" and access_status == "restricted_or_summary_only":
        validation_status = "partial_allowed" if not missing_common else "failed"
    elif missing_common or missing_source:
        validation_status = "failed"
    else:
        validation_status = "passed"

    return {
        "dataset": dataset_name,
        "line_no": record.get("_line_no", ""),
        "record_id": record_id,
        "source_type": source_type,
        "validation_status": validation_status,
        "missing_common_fields": "; ".join(missing_common),
        "missing_source_fields": "; ".join(missing_source),
        "unknown_source_type": "",
        "notes": "",
    }


def main() -> None:
    if not REGISTRY_PATH.exists():
        raise SystemExit(f"Missing registry: {REGISTRY_PATH}")

    registry = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))

    rows = []

    for dataset_name, path in INPUTS:
        records = read_jsonl(path)

        for record in records:
            rows.append(validate_record(dataset_name, record, registry))

    OUTPUT_CSV.parent.mkdir(parents=True, exist_ok=True)

    fieldnames = [
        "dataset",
        "line_no",
        "record_id",
        "source_type",
        "validation_status",
        "missing_common_fields",
        "missing_source_fields",
        "unknown_source_type",
        "notes",
    ]

    with OUTPUT_CSV.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    summary = {}

    for row in rows:
        key = (row["dataset"], row["validation_status"])
        summary[key] = summary.get(key, 0) + 1

    source_counts = {}

    for row in rows:
        key = (row["dataset"], row["source_type"])
        source_counts[key] = source_counts.get(key, 0) + 1

    md = [
        "# Unified Record Validation Summary",
        "",
        "## Purpose",
        "",
        "This report validates production and multisource demo records against the source-type registry.",
        "",
        "## Validation status counts",
        "",
        "| Dataset | Status | Count |",
        "|---|---|---:|",
    ]

    for (dataset, status), count in sorted(summary.items()):
        md.append(f"| {dataset} | {status} | {count} |")

    md.extend([
        "",
        "## Source type counts",
        "",
        "| Dataset | Source type | Count |",
        "|---|---|---:|",
    ])

    for (dataset, source_type), count in sorted(source_counts.items()):
        md.append(f"| {dataset} | {source_type} | {count} |")

    md.extend([
        "",
        "## Interpretation",
        "",
        "`passed` means the record contains all required common and source-specific fields.",
        "",
        "`partial_allowed` means the record is intentionally restricted or summary-only, so some source-specific legal document fields may be incomplete.",
        "",
        "`failed` means required fields are missing and should be reviewed.",
        "",
        "The registry makes the multisource model explicit and prepares the project for adding standards, technical regulations, legal Q&A, and legal consulting pages.",
    ])

    OUTPUT_MD.write_text("\n".join(md), encoding="utf-8")

    print("Unified record validation complete")
    print(f"CSV report      : {OUTPUT_CSV}")
    print(f"Markdown report : {OUTPUT_MD}")

    print()
    print("Validation counts:")
    for (dataset, status), count in sorted(summary.items()):
        print(f"- {dataset} / {status}: {count}")


if __name__ == "__main__":
    main()
