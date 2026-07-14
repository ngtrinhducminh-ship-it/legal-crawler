"""
Export attachment/media references from unified LuatVietnam legal records.

Input:
  data/legal_records_processed.jsonl

Outputs:
  data/exports/attachment_manifest.json
  reports/attachment_manifest_report.csv
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path
from typing import Any


DEFAULT_INPUT = Path("data/legal_records_processed.jsonl")
DEFAULT_OUTPUT_JSON = Path("data/exports/attachment_manifest.json")
DEFAULT_REPORT = Path("reports/attachment_manifest_report.csv")


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []

    with path.open("r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            line = line.strip()
            if not line:
                continue

            try:
                records.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSONL at line {line_number}: {exc}") from exc

    return records


def safe_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value.strip()
    return str(value).strip()


def normalize_attachments(value: Any) -> list[dict[str, str]]:
    if not value:
        return []

    if isinstance(value, str):
        text = value.strip()
        if not text:
            return []

        try:
            parsed = json.loads(text)
            return normalize_attachments(parsed)
        except json.JSONDecodeError:
            if text.startswith("http"):
                return [{"label": text, "url": text}]
            return [{"label": text, "url": ""}]

    if isinstance(value, dict):
        label = safe_text(
            value.get("label")
            or value.get("title")
            or value.get("name")
            or value.get("filename")
        )
        url = safe_text(value.get("url") or value.get("href") or value.get("link"))
        return [{"label": label or url or "Attachment", "url": url}]

    if isinstance(value, list):
        results: list[dict[str, str]] = []
        for item in value:
            results.extend(normalize_attachments(item))
        return results

    return []


def infer_file_type(url: str, label: str) -> str:
    """Infer file type from URL first, then label.

    The previous version searched the combined string "url label",
    so a URL ending in .pdf followed by a label could fail the end-of-string regex.
    """
    known = {
        "pdf",
        "doc",
        "docx",
        "xls",
        "xlsx",
        "csv",
        "zip",
        "rar",
        "jpg",
        "jpeg",
        "png",
        "gif",
        "webp",
        "mp4",
        "mov",
    }

    for candidate in [url, label]:
        text = safe_text(candidate).lower()
        match = re.search(r"\.([a-z0-9]{2,5})(?:\?|#|$)", text)
        if match:
            ext = match.group(1)
            return ext if ext in known else "unknown"

    return "unknown"


def infer_media_type(file_type: str) -> str:
    if file_type in {"jpg", "jpeg", "png", "gif", "webp"}:
        return "image"
    if file_type in {"mp4", "mov"}:
        return "video"
    return "attachment"


def is_generic_luatvietnam_profile(label: str, url: str) -> bool:
    """Filter out generic LuatVietnam marketing/profile PDFs.

    These links are not document-specific attachments, so keeping them would
    falsely report that every legal record has an attachment.
    """
    text = f"{safe_text(label)} {safe_text(url)}".lower()

    generic_patterns = [
        "profile_luatvietnam",
        "profile tra cứu văn bản",
        "profile tra cuu van ban",
        "profile_luatvietnam_8.8.2023",
    ]

    return any(pattern in text for pattern in generic_patterns)


def write_json(path: Path, data: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def write_report(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)

    fieldnames = [
        "record_index",
        "title",
        "document_number",
        "source_url",
        "source_type",
        "content_access_status",
        "attachment_count",
        "export_status",
        "error",
    ]

    with path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def export_manifest(input_path: Path, output_json: Path, report_path: Path) -> None:
    records = read_jsonl(input_path)

    manifest: list[dict[str, Any]] = []
    report_rows: list[dict[str, Any]] = []
    documents_with_attachments = 0

    for index, record in enumerate(records):
        metadata = record.get("metadata") or {}
        raw_attachments = normalize_attachments(metadata.get("attachments"))
        attachments = [
            item
            for item in raw_attachments
            if not is_generic_luatvietnam_profile(
                safe_text(item.get("label")),
                safe_text(item.get("url"))
            )
        ]

        if attachments:
            documents_with_attachments += 1

        for attachment in attachments:
            label = safe_text(attachment.get("label"))
            url = safe_text(attachment.get("url"))
            file_type = infer_file_type(url, label)
            media_type = infer_media_type(file_type)

            manifest.append(
                {
                    "record_index": index,
                    "record_id": safe_text(record.get("record_id")),
                    "source_name": safe_text(record.get("source_name")),
                    "source_type": safe_text(record.get("source_type")),
                    "source_url": safe_text(record.get("source_url")),
                    "title": safe_text(record.get("title")),
                    "document_number": safe_text(metadata.get("document_number")),
                    "content_access_status": safe_text(record.get("content_access_status")),
                    "media_type": media_type,
                    "url": url,
                    "label": label or url or "Attachment",
                    "file_type": file_type,
                    "local_downloaded": False
                }
            )

        report_rows.append(
            {
                "record_index": index,
                "title": safe_text(record.get("title")),
                "document_number": safe_text(metadata.get("document_number")),
                "source_url": safe_text(record.get("source_url")),
                "source_type": safe_text(record.get("source_type")),
                "content_access_status": safe_text(record.get("content_access_status")),
                "attachment_count": len(attachments),
                "export_status": "success",
                "error": "",
            }
        )

    write_json(output_json, manifest)
    write_report(report_path, report_rows)

    print("Attachment manifest export complete")
    print(f"Records read: {len(records)}")
    print(f"Manifest items: {len(manifest)}")
    print(f"Documents with attachments: {documents_with_attachments}")
    print(f"Output: {output_json}")
    print(f"Report: {report_path}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Export attachment manifest from unified legal records.")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output-json", type=Path, default=DEFAULT_OUTPUT_JSON)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    export_manifest(args.input, args.output_json, args.report)


if __name__ == "__main__":
    main()
