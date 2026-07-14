"""
Export unified LuatVietnam legal records to Markdown files.

Input:
  data/legal_records_processed.jsonl

Outputs:
  data/exports/markdown/*.md
  reports/markdown_export_report.csv
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import unicodedata
from pathlib import Path
from typing import Any


DEFAULT_INPUT = Path("data/legal_records_processed.jsonl")
DEFAULT_OUTPUT_DIR = Path("data/exports/markdown")
DEFAULT_REPORT = Path("reports/markdown_export_report.csv")


def read_jsonl(path: Path, limit: int | None = None) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []

    with path.open("r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            line = line.strip()
            if not line:
                continue

            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSONL at line {line_number}: {exc}") from exc

            records.append(record)

            if limit is not None and len(records) >= limit:
                break

    return records


def safe_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value.strip()
    return str(value).strip()


def yaml_quote(value: Any) -> str:
    return json.dumps(safe_text(value), ensure_ascii=False)


def slugify(value: str, max_length: int = 80) -> str:
    normalized = unicodedata.normalize("NFKD", value)
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii")
    ascii_text = ascii_text.lower()
    ascii_text = re.sub(r"[^a-z0-9]+", "-", ascii_text)
    ascii_text = ascii_text.strip("-")
    if not ascii_text:
        ascii_text = "legal-record"
    return ascii_text[:max_length].strip("-")


def short_hash(value: str) -> str:
    return hashlib.sha1(value.encode("utf-8")).hexdigest()[:8]


def make_filename(record: dict[str, Any]) -> str:
    metadata = record.get("metadata") or {}
    source_url = safe_text(record.get("source_url"))
    document_number = safe_text(metadata.get("document_number"))
    title = safe_text(record.get("title"))
    record_id = safe_text(record.get("record_id"))

    base = document_number or title or record_id or "legal-record"
    slug = slugify(base)
    suffix = short_hash(source_url or record_id or title or slug)

    return f"{slug}-{suffix}.md"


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
            return [{"title": text, "url": ""}]

    if isinstance(value, list):
        attachments: list[dict[str, str]] = []
        for item in value:
            if isinstance(item, dict):
                title = safe_text(item.get("title") or item.get("label") or item.get("name"))
                url = safe_text(item.get("url") or item.get("href") or item.get("link"))
                attachments.append({"title": title or url or "Attachment", "url": url})
            elif isinstance(item, str):
                attachments.append({"title": item.strip(), "url": ""})
        return attachments

    if isinstance(value, dict):
        title = safe_text(value.get("title") or value.get("label") or value.get("name"))
        url = safe_text(value.get("url") or value.get("href") or value.get("link"))
        return [{"title": title or url or "Attachment", "url": url}]

    return []


def is_generic_luatvietnam_profile(label: str, url: str) -> bool:
    """Filter out generic LuatVietnam marketing/profile PDFs."""
    text = f"{safe_text(label)} {safe_text(url)}".lower()
    generic_patterns = [
        "profile_luatvietnam",
        "profile tra cứu văn bản",
        "profile tra cuu van ban",
        "profile_luatvietnam_8.8.2023",
    ]
    return any(pattern in text for pattern in generic_patterns)


def make_markdown(record: dict[str, Any]) -> str:
    metadata = record.get("metadata") or {}

    title = safe_text(record.get("title")) or "Untitled legal record"
    summary = safe_text(record.get("summary"))
    content_text = safe_text(record.get("content_text"))
    public_preview_text = safe_text(record.get("public_preview_text"))
    content_access_status = safe_text(record.get("content_access_status"))

    attachments = [
        item
        for item in normalize_attachments(metadata.get("attachments"))
        if not is_generic_luatvietnam_profile(
            item.get("title") or item.get("label") or "",
            item.get("url") or ""
        )
    ]

    frontmatter_fields = {
        "record_id": record.get("record_id"),
        "source_name": record.get("source_name"),
        "source_type": record.get("source_type"),
        "title": record.get("title"),
        "document_number": metadata.get("document_number"),
        "legal_doc_type": metadata.get("legal_doc_type"),
        "issuing_authority": metadata.get("issuing_authority"),
        "issued_date": metadata.get("issued_date"),
        "effective_date": metadata.get("effective_date"),
        "expired_date": metadata.get("expired_date"),
        "status": metadata.get("status"),
        "field": record.get("field") or metadata.get("field"),
        "category": record.get("category"),
        "published_date": record.get("published_date"),
        "signer": metadata.get("signer"),
        "parse_status": record.get("parse_status"),
        "content_access_status": record.get("content_access_status"),
        "source_url": record.get("source_url"),
    }

    lines: list[str] = ["---"]
    for key, value in frontmatter_fields.items():
        lines.append(f"{key}: {yaml_quote(value)}")
    lines.append("---")
    lines.append("")
    lines.append(f"# {title}")
    lines.append("")

    lines.append("## Metadata")
    lines.append("")
    lines.append("| Field | Value |")
    lines.append("|---|---|")

    metadata_rows = [
        ("Record ID", record.get("record_id")),
        ("Source type", record.get("source_type")),
        ("Document number", metadata.get("document_number")),
        ("Document type", metadata.get("legal_doc_type")),
        ("Issuing authority", metadata.get("issuing_authority")),
        ("Issued date", metadata.get("issued_date")),
        ("Effective date", metadata.get("effective_date")),
        ("Expired date", metadata.get("expired_date")),
        ("Status", metadata.get("status")),
        ("Field", record.get("field") or metadata.get("field")),
        ("Category", record.get("category")),
        ("Published date", record.get("published_date")),
        ("Signer", metadata.get("signer")),
        ("Access status", record.get("content_access_status")),
        ("Parse status", record.get("parse_status")),
        ("Source URL", record.get("source_url")),
    ]

    for label, value in metadata_rows:
        display = safe_text(value) or "-"
        lines.append(f"| {label} | {display} |")

    lines.append("")
    lines.append("## Summary")
    lines.append("")
    lines.append(summary or "_No summary available._")
    lines.append("")

    lines.append("## Content")
    lines.append("")

    if content_text:
        lines.append(content_text)
    elif content_access_status == "restricted_or_summary_only":
        lines.append(
            "_Full public content is not available for this document. "
            "The pipeline stores only public metadata and public preview text._"
        )
    else:
        lines.append("_No public content extracted._")

    lines.append("")

    lines.append("## Public Preview")
    lines.append("")
    lines.append(public_preview_text or "_No public preview text available._")
    lines.append("")

    lines.append("## Attachments")
    lines.append("")

    if attachments:
        for attachment in attachments:
            label = attachment.get("title") or attachment.get("url") or "Attachment"
            url = attachment.get("url") or ""
            if url:
                lines.append(f"- [{label}]({url})")
            else:
                lines.append(f"- {label}")
    else:
        lines.append("_No attachment references available._")

    lines.append("")
    return "\n".join(lines)


def write_report(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)

    fieldnames = [
        "record_index",
        "markdown_file",
        "title",
        "document_number",
        "source_url",
        "source_type",
        "parse_status",
        "content_access_status",
        "content_length",
        "preview_length",
        "attachment_count",
        "export_status",
        "error",
    ]

    with path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def export_markdown(
    input_path: Path,
    output_dir: Path,
    report_path: Path,
    limit: int | None,
    overwrite: bool,
) -> None:
    records = read_jsonl(input_path, limit=limit)
    output_dir.mkdir(parents=True, exist_ok=True)

    report_rows: list[dict[str, Any]] = []
    written = 0
    public_count = 0
    restricted_count = 0

    for index, record in enumerate(records):
        metadata = record.get("metadata") or {}
        content_access_status = safe_text(record.get("content_access_status"))

        if content_access_status == "public":
            public_count += 1
        elif content_access_status == "restricted_or_summary_only":
            restricted_count += 1

        filename = make_filename(record)
        output_path = output_dir / filename
        attachments = [
        item
        for item in normalize_attachments(metadata.get("attachments"))
        if not is_generic_luatvietnam_profile(
            item.get("title") or item.get("label") or "",
            item.get("url") or ""
        )
    ]

        row = {
            "record_index": index,
            "markdown_file": str(output_path),
            "title": safe_text(record.get("title")),
            "document_number": safe_text(metadata.get("document_number")),
            "source_url": safe_text(record.get("source_url")),
            "source_type": safe_text(record.get("source_type")),
            "parse_status": safe_text(record.get("parse_status")),
            "content_access_status": content_access_status,
            "content_length": len(safe_text(record.get("content_text"))),
            "preview_length": len(safe_text(record.get("public_preview_text"))),
            "attachment_count": len(attachments),
            "export_status": "success",
            "error": "",
        }

        try:
            if output_path.exists() and not overwrite:
                row["export_status"] = "skipped_exists"
            else:
                markdown = make_markdown(record)
                output_path.write_text(markdown, encoding="utf-8")
                written += 1
        except Exception as exc:
            row["export_status"] = "error"
            row["error"] = str(exc)

        report_rows.append(row)

    write_report(report_path, report_rows)

    print("Markdown export complete")
    print(f"Records read: {len(records)}")
    print(f"Markdown files written: {written}")
    print(f"Public: {public_count}")
    print(f"Restricted/summary-only: {restricted_count}")
    print(f"Report: {report_path}")
    print(f"Output directory: {output_dir}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Export unified legal records to Markdown.")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--overwrite", action="store_true", default=True)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    export_markdown(
        input_path=args.input,
        output_dir=args.output_dir,
        report_path=args.report,
        limit=args.limit,
        overwrite=args.overwrite,
    )


if __name__ == "__main__":
    main()
