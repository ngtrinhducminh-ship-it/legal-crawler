"""
build_unified_legal_records.py — Day 10 (Task 1 alignment):
convert processed legal documents into the unified legal-record model.

Offline only. No web requests. Reads existing processed JSONL and writes
unified records (JSONL/CSV/JSON) plus reports. Inputs are never modified.

Run:
    PYTHONPATH=. python3 scripts/build_unified_legal_records.py
"""

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

import pandas as pd

DEFAULT_INPUT = Path("data/legal_documents_processed.jsonl")
DEFAULT_OUTPUT_JSONL = Path("data/legal_records_processed.jsonl")
DEFAULT_OUTPUT_CSV = Path("data/legal_records_export.csv")
DEFAULT_OUTPUT_JSON = Path("data/legal_records_export.json")
DEFAULT_REPORT = Path("reports/unified_legal_records_report.csv")
DEFAULT_SOURCE_TYPE_REPORT = Path("reports/source_type_summary.csv")
REGISTRY_PATH = Path("schemas/source_type_registry.json")

SOURCE_NAME = "luatvietnam"
SOURCE_TYPE = "legal_document"
RESTRICTED_STATUS = "restricted_or_summary_only"

# Fallback required-field lists if the registry file is unavailable.
_FALLBACK_REQUIRED_COMMON = ["source_url", "title", "content_access_status"]
_FALLBACK_REQUIRED_METADATA = [
    "document_number", "legal_doc_type", "issuing_authority", "issued_date", "field",
]

REPORT_COLUMNS = [
    "record_index",
    "record_id",
    "source_type",
    "title",
    "source_url",
    "content_access_status",
    "parse_status",
    "missing_common_fields",
    "missing_metadata_fields",
    "export_status",
    "error",
]

SOURCE_TYPE_SUMMARY_COLUMNS = [
    "source_type",
    "record_count",
    "public_count",
    "restricted_or_summary_only_count",
    "success_count",
    "restricted_parse_count",
    "average_content_length",
]


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Build unified legal records from processed legal documents.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    p.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    p.add_argument("--output-jsonl", type=Path, default=DEFAULT_OUTPUT_JSONL)
    p.add_argument("--output-csv", type=Path, default=DEFAULT_OUTPUT_CSV)
    p.add_argument("--output-json", type=Path, default=DEFAULT_OUTPUT_JSON)
    p.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    p.add_argument("--source-type-report", type=Path, default=DEFAULT_SOURCE_TYPE_REPORT)
    p.add_argument("--limit", type=int, default=None,
                   help="Only convert the first N records (default: all)")
    return p.parse_args()


# ---------------------------------------------------------------------------
# Helpers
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
                print(f"[WARN] Skipping malformed JSON on line {line_no}: {exc}")
    return items


def load_required_fields() -> tuple[list[str], list[str]]:
    """Load required common/metadata fields for legal_document from the registry."""
    if REGISTRY_PATH.exists():
        try:
            registry = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
            entry = registry.get(SOURCE_TYPE, {})
            common = entry.get("required_common_fields") or _FALLBACK_REQUIRED_COMMON
            metadata = entry.get("required_metadata_fields") or _FALLBACK_REQUIRED_METADATA
            return list(common), list(metadata)
        except (json.JSONDecodeError, OSError) as exc:
            print(f"[WARN] Could not read registry ({exc}); using fallback field lists.")
    return list(_FALLBACK_REQUIRED_COMMON), list(_FALLBACK_REQUIRED_METADATA)


def short_hash(text: str, length: int = 8) -> str:
    return hashlib.sha1((text or "").encode("utf-8")).hexdigest()[:length]


def _is_nonempty(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return value.strip() != ""
    if isinstance(value, (list, dict)):
        return len(value) > 0
    return True


# ---------------------------------------------------------------------------
# Conversion
# ---------------------------------------------------------------------------

def to_unified_record(
    item: dict[str, Any],
    required_common: list[str],
    required_metadata: list[str],
) -> dict[str, Any]:
    """Convert one processed legal_document record into the unified model."""
    source_url = item.get("source_url", "") or ""
    title = item.get("title", "") or ""
    summary = item.get("summary", "") or ""
    content_text = item.get("content_text", "") or ""
    preview_text = item.get("public_preview_text", "") or ""
    legal_doc_type = item.get("legal_doc_type", "") or ""
    field_value = item.get("field", "") or item.get("field_normalized", "") or ""
    issued_date = item.get("issued_date", "") or ""
    access = item.get("content_access_status", "") or ""
    parse_status = item.get("parse_status", "") or ""

    record_id = f"{SOURCE_TYPE}_{short_hash(source_url)}"

    metadata = {
        "document_number": item.get("document_number", "") or "",
        "legal_doc_type": legal_doc_type,
        "issuing_authority": item.get("issuing_authority", "") or "",
        "issued_date": issued_date,
        "effective_date": item.get("effective_date", "") or "",
        "expired_date": item.get("expired_date", "") or "",
        "status": item.get("status", "") or "",
        "status_normalized": item.get("status_normalized", "") or "",
        "signer": item.get("signer", "") or "",
        "field": field_value,
        "field_normalized": item.get("field_normalized", "") or "",
        "attachments": item.get("attachments", []) or [],
    }

    record = {
        "record_id": record_id,
        "source_name": SOURCE_NAME,
        "source_type": SOURCE_TYPE,
        "source_url": source_url,
        "title": title,
        "summary": summary,
        "content_text": content_text,
        "public_preview_text": preview_text,
        "field": field_value,
        "category": legal_doc_type,          # coarse category mirrors legal_doc_type
        "published_date": issued_date,        # mirrors issued_date for legal_document
        "crawl_time": item.get("crawled_at", "") or "",
        "parse_status": parse_status,
        "content_access_status": access,
        "metadata": metadata,
    }

    # Missing-field checks against the registry's required lists
    missing_common = [f for f in required_common if not _is_nonempty(record.get(f))]
    missing_metadata = [f for f in required_metadata if not _is_nonempty(metadata.get(f))]

    is_restricted = access == RESTRICTED_STATUS

    record["quality"] = {
        "content_length": len(content_text),
        "preview_length": len(preview_text),
        "has_title": _is_nonempty(title),
        "has_content": _is_nonempty(content_text),
        "has_summary": _is_nonempty(summary),
        "has_document_number": _is_nonempty(metadata["document_number"]),
        "has_issued_date": _is_nonempty(issued_date),
        "is_restricted": is_restricted,
        "date_order_valid": bool(item.get("date_order_valid", True)),
        "missing_common_fields": missing_common,
        "missing_metadata_fields": missing_metadata,
    }

    return record


# ---------------------------------------------------------------------------
# Flattening for CSV
# ---------------------------------------------------------------------------

def flatten_for_csv(record: dict[str, Any]) -> dict[str, Any]:
    """Flatten nested metadata/quality into prefixed columns for a CSV row."""
    row: dict[str, Any] = {}
    for key, value in record.items():
        if key in ("metadata", "quality"):
            continue
        row[key] = value

    for key, value in record.get("metadata", {}).items():
        if key == "attachments":
            row["metadata_attachments_json"] = json.dumps(value, ensure_ascii=False)
            row["metadata_attachment_count"] = len(value) if isinstance(value, list) else 0
        else:
            row[f"metadata_{key}"] = value

    for key, value in record.get("quality", {}).items():
        if isinstance(value, list):
            row[f"quality_{key}"] = ", ".join(value)
        else:
            row[f"quality_{key}"] = value

    return row


# ---------------------------------------------------------------------------
# Output writers
# ---------------------------------------------------------------------------

def write_jsonl(records: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def write_json_array(records: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=2)


def write_csv(rows: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(path, index=False, encoding="utf-8-sig")


# ---------------------------------------------------------------------------
# Source-type summary
# ---------------------------------------------------------------------------

def build_source_type_summary(records: list[dict]) -> list[dict]:
    """Aggregate per source_type (currently only legal_document)."""
    summary: dict[str, dict[str, Any]] = {}

    for r in records:
        st = r.get("source_type", "unknown")
        bucket = summary.setdefault(st, {
            "record_count": 0,
            "public_count": 0,
            "restricted_or_summary_only_count": 0,
            "success_count": 0,
            "restricted_parse_count": 0,
            "_content_length_total": 0,
        })
        bucket["record_count"] += 1
        access = r.get("content_access_status", "")
        parse = r.get("parse_status", "")
        if access == "public":
            bucket["public_count"] += 1
        if access == RESTRICTED_STATUS:
            bucket["restricted_or_summary_only_count"] += 1
        if parse == "success":
            bucket["success_count"] += 1
        if parse == "restricted":
            bucket["restricted_parse_count"] += 1
        bucket["_content_length_total"] += r.get("quality", {}).get("content_length", 0)

    rows: list[dict] = []
    for st, b in summary.items():
        count = b["record_count"]
        avg = round(b["_content_length_total"] / count, 1) if count else 0.0
        rows.append({
            "source_type": st,
            "record_count": count,
            "public_count": b["public_count"],
            "restricted_or_summary_only_count": b["restricted_or_summary_only_count"],
            "success_count": b["success_count"],
            "restricted_parse_count": b["restricted_parse_count"],
            "average_content_length": avg,
        })
    return rows


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    args = parse_args()

    if not args.input.exists():
        raise FileNotFoundError(
            f"Input not found: {args.input}. Run process_legal_documents.py first."
        )

    required_common, required_metadata = load_required_fields()
    items = read_jsonl(args.input)
    if args.limit is not None:
        items = items[: args.limit]

    records: list[dict] = []
    report_rows: list[dict] = []

    for idx, item in enumerate(items):
        export_status = "ok"
        error = ""
        record: dict[str, Any] = {}
        try:
            record = to_unified_record(item, required_common, required_metadata)
            records.append(record)
        except Exception as exc:  # noqa: BLE001 — record per-record failure
            export_status = "error"
            error = str(exc)

        quality = record.get("quality", {})
        report_rows.append({
            "record_index": idx,
            "record_id": record.get("record_id", ""),
            "source_type": record.get("source_type", SOURCE_TYPE),
            "title": item.get("title", ""),
            "source_url": item.get("source_url", ""),
            "content_access_status": item.get("content_access_status", ""),
            "parse_status": item.get("parse_status", ""),
            "missing_common_fields": ", ".join(quality.get("missing_common_fields", [])),
            "missing_metadata_fields": ", ".join(quality.get("missing_metadata_fields", [])),
            "export_status": export_status,
            "error": error,
        })

    # Outputs
    write_jsonl(records, args.output_jsonl)
    write_json_array(records, args.output_json)
    write_csv([flatten_for_csv(r) for r in records], args.output_csv)
    write_csv(
        pd.DataFrame(report_rows, columns=REPORT_COLUMNS).to_dict("records"),
        args.report,
    )

    source_type_rows = build_source_type_summary(records)
    write_csv(
        pd.DataFrame(source_type_rows, columns=SOURCE_TYPE_SUMMARY_COLUMNS).to_dict("records"),
        args.source_type_report,
    )

    # Summary
    public = sum(1 for r in records if r["content_access_status"] == "public")
    restricted = sum(1 for r in records if r["content_access_status"] == RESTRICTED_STATUS)
    type_counts: dict[str, int] = {}
    for r in records:
        type_counts[r["source_type"]] = type_counts.get(r["source_type"], 0) + 1

    print("Unified legal records build complete")
    print(f"Records read: {len(items)}")
    print(f"Records written: {len(records)}")
    for st, c in sorted(type_counts.items()):
        print(f"source_type {st}: {c}")
    print(f"Public: {public}")
    print(f"Restricted/summary-only: {restricted}")
    print(f"Output JSONL: {args.output_jsonl}")
    print(f"Output CSV: {args.output_csv}")
    print(f"Output JSON: {args.output_json}")
    print(f"Report: {args.report}")
    print(f"Source type summary: {args.source_type_report}")


if __name__ == "__main__":
    main()