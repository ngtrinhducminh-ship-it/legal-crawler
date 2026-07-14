"""
generate_data_quality_report.py — Generate data quality reports and export files.

Run:
PYTHONPATH=. python3 scripts/generate_data_quality_report.py
"""

import argparse
import json
from pathlib import Path
from statistics import median
from datetime import datetime

import pandas as pd


KEY_FIELDS = [
    "title",
    "document_number",
    "legal_doc_type",
    "issuing_authority",
    "issued_date",
    "effective_date",
    "status",
    "signer",
    "field",
    "summary",
    "content_text",
    "public_preview_text",
    "source_url",
]


EXPORT_COLUMNS = [
    "source_url",
    "title",
    "document_number",
    "legal_doc_type",
    "issuing_authority",
    "issued_date",
    "effective_date",
    "expired_date",
    "status",
    "status_normalized",
    "signer",
    "field",
    "field_normalized",
    "summary",
    "content_access_status",
    "parse_status",
    "date_order_valid",
    "content_length",
    "public_preview_length",
]


def is_present(value) -> bool:
    if value is None:
        return False
    if isinstance(value, float) and pd.isna(value):
        return False
    if isinstance(value, str) and value.strip() == "":
        return False
    if isinstance(value, list) and len(value) == 0:
        return False
    return True


def read_jsonl(path: Path):
    records = []
    invalid_lines = 0

    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue

            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                invalid_lines += 1

    return records, invalid_lines


def ensure_parent(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)


def build_dataframe(records: list[dict]) -> pd.DataFrame:
    df = pd.DataFrame(records)

    for col in KEY_FIELDS + EXPORT_COLUMNS:
        if col not in df.columns:
            df[col] = ""

    # Always recompute length fields from text to avoid bad string/nan values.
    df["content_length"] = df["content_text"].fillna("").astype(str).str.len()
    df["public_preview_length"] = df["public_preview_text"].fillna("").astype(str).str.len()

    df["content_length"] = pd.to_numeric(df["content_length"], errors="coerce").fillna(0).astype(int)
    df["public_preview_length"] = pd.to_numeric(df["public_preview_length"], errors="coerce").fillna(0).astype(int)

    return df


def write_data_quality_summary(df: pd.DataFrame, invalid_json_lines: int, output_path: Path) -> None:
    content_lengths = pd.to_numeric(df["content_length"], errors="coerce").fillna(0).astype(int).tolist()

    summary = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "total_records": len(df),
        "invalid_json_lines": invalid_json_lines,
        "public_records": int((df["content_access_status"] == "public").sum()),
        "restricted_or_summary_only_records": int((df["content_access_status"] == "restricted_or_summary_only").sum()),
        "success_records": int((df["parse_status"] == "success").sum()),
        "restricted_parse_records": int((df["parse_status"] == "restricted").sum()),
        "date_order_valid_records": int((df["date_order_valid"] == True).sum()),
        "date_order_invalid_records": int((df["date_order_valid"] == False).sum()),
        "records_with_title": int(df["title"].apply(is_present).sum()),
        "records_with_document_number": int(df["document_number"].apply(is_present).sum()),
        "records_with_issued_date": int(df["issued_date"].apply(is_present).sum()),
        "records_with_effective_date": int(df["effective_date"].apply(is_present).sum()),
        "records_with_content_text": int(df["content_text"].apply(is_present).sum()),
        "records_with_public_preview_text": int(df["public_preview_text"].apply(is_present).sum()),
        "records_with_attachments": int(df.get("attachments", pd.Series([[]] * len(df))).apply(is_present).sum()),
        "average_content_length": round(sum(content_lengths) / len(content_lengths), 2) if content_lengths else 0,
        "median_content_length": median(content_lengths) if content_lengths else 0,
        "max_content_length": max(content_lengths) if content_lengths else 0,
        "min_content_length": min(content_lengths) if content_lengths else 0,
    }

    ensure_parent(output_path)
    pd.DataFrame([summary]).to_csv(output_path, index=False, encoding="utf-8-sig")


def write_missing_fields_summary(df: pd.DataFrame, output_path: Path) -> None:
    rows = []

    total = len(df)

    for field in KEY_FIELDS:
        present_count = int(df[field].apply(is_present).sum())
        missing_count = total - present_count
        present_rate = round(present_count / total, 4) if total else 0

        rows.append({
            "field_name": field,
            "present_count": present_count,
            "missing_count": missing_count,
            "present_rate": present_rate,
        })

    ensure_parent(output_path)
    pd.DataFrame(rows).to_csv(output_path, index=False, encoding="utf-8-sig")


def write_document_type_summary(df: pd.DataFrame, output_path: Path) -> None:
    rows = []

    grouped = df.groupby("legal_doc_type", dropna=False)

    for legal_doc_type, group in grouped:
        rows.append({
            "legal_doc_type": legal_doc_type if is_present(legal_doc_type) else "(missing)",
            "count": len(group),
            "public_count": int((group["content_access_status"] == "public").sum()),
            "restricted_count": int((group["content_access_status"] == "restricted_or_summary_only").sum()),
        })

    out = pd.DataFrame(rows).sort_values("count", ascending=False)

    ensure_parent(output_path)
    out.to_csv(output_path, index=False, encoding="utf-8-sig")


def write_content_quality_summary(df: pd.DataFrame, output_path: Path) -> None:
    rows = []

    for _, row in df.iterrows():
        missing_count = sum(not is_present(row.get(field, "")) for field in KEY_FIELDS)

        rows.append({
            "source_url": row.get("source_url", ""),
            "title": row.get("title", ""),
            "document_number": row.get("document_number", ""),
            "parse_status": row.get("parse_status", ""),
            "content_access_status": row.get("content_access_status", ""),
            "content_length": row.get("content_length", 0),
            "public_preview_length": row.get("public_preview_length", 0),
            "missing_fields_count": missing_count,
            "date_order_valid": row.get("date_order_valid", ""),
        })

    ensure_parent(output_path)
    pd.DataFrame(rows).to_csv(output_path, index=False, encoding="utf-8-sig")


def write_exports(df: pd.DataFrame, csv_path: Path, json_path: Path) -> None:
    export_df = df[EXPORT_COLUMNS].copy()

    ensure_parent(csv_path)
    ensure_parent(json_path)

    export_df.to_csv(csv_path, index=False, encoding="utf-8-sig")
    export_df.to_json(json_path, orient="records", force_ascii=False, indent=2)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate data quality reports.")
    parser.add_argument("--input-jsonl", default="data/legal_documents_processed.jsonl")
    parser.add_argument("--summary-csv", default="reports/data_quality_summary.csv")
    parser.add_argument("--missing-fields-csv", default="reports/missing_fields_summary.csv")
    parser.add_argument("--document-type-csv", default="reports/document_type_summary.csv")
    parser.add_argument("--content-quality-csv", default="reports/content_quality_summary.csv")
    parser.add_argument("--export-csv", default="data/legal_documents_export.csv")
    parser.add_argument("--export-json", default="data/legal_documents_export.json")
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    input_path = Path(args.input_jsonl)
    if not input_path.exists():
        raise SystemExit(f"Input file not found: {input_path}")

    records, invalid_json_lines = read_jsonl(input_path)
    df = build_dataframe(records)

    write_data_quality_summary(df, invalid_json_lines, Path(args.summary_csv))
    write_missing_fields_summary(df, Path(args.missing_fields_csv))
    write_document_type_summary(df, Path(args.document_type_csv))
    write_content_quality_summary(df, Path(args.content_quality_csv))
    write_exports(df, Path(args.export_csv), Path(args.export_json))

    print("\n==================================================")
    print("  Day 8 — Data Quality Report Summary")
    print("==================================================")
    print(f"  Total records          : {len(df)}")
    print(f"  Invalid JSON lines     : {invalid_json_lines}")
    print(f"  Public                 : {(df['content_access_status'] == 'public').sum()}")
    print(f"  Restricted/summary     : {(df['content_access_status'] == 'restricted_or_summary_only').sum()}")
    print(f"  Date-order invalid     : {(df['date_order_valid'] == False).sum()}")
    print("==================================================")
    print(f"  Summary report         → {args.summary_csv}")
    print(f"  Missing fields report  → {args.missing_fields_csv}")
    print(f"  Document type report   → {args.document_type_csv}")
    print(f"  Content quality report → {args.content_quality_csv}")
    print(f"  Export CSV             → {args.export_csv}")
    print(f"  Export JSON            → {args.export_json}")


if __name__ == "__main__":
    main()
