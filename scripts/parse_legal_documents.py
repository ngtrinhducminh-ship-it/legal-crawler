"""
parse_legal_documents.py — Fetch and parse legal document detail pages.

Reads   : data/sample_urls_filled.csv
Writes  : data/legal_documents_parsed.jsonl
          reports/legal_document_parse_report.csv

Key improvements over the original
-----------------------------------
- ``parse_status`` now includes ``"fetch_failed"`` and ``"restricted"``
  alongside ``"success"``/``"partial"`` so the report differentiates four
  distinct failure modes rather than lumping everything as partial.
- A ``requests.Session`` with retry logic replaces bare ``requests.get``.
- ``write_jsonl`` is atomic: it writes to a temp file then renames, so a
  mid-run crash cannot leave a truncated output file.
- The report includes ``content_length`` / ``public_preview_length`` as
  integers, plus an ``is_draft`` flag to make downstream filtering easier.
- A per-run summary printed at the end includes per-status counts.
"""

import json
import logging
import os
import time
from pathlib import Path
from typing import Any

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from parsers.legal_document_parser import parse_legal_document

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

INPUT_CSV = Path("data/sample_urls_filled.csv")
OUTPUT_JSONL = Path("data/legal_documents_parsed.jsonl")
REPORT_CSV = Path("reports/legal_document_parse_report.csv")

REQUEST_DELAY_SECONDS = 1.5
REQUEST_TIMEOUT_SECONDS = 25

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; LegalCrawlerPOC/1.0)"
}

# Columns written to the per-URL report CSV.
REPORT_COLUMNS = [
    "source_url",
    "title",
    "fetch_status_code",
    "parse_status",
    "content_access_status",
    "content_length",
    "public_preview_length",
    "missing_fields",
    "is_draft",
    "document_number",
    "issued_date",
    "effective_date",
    "expired_date",
    "status",
    "signer",
    "field",
    "attachment_count",
]


# ---------------------------------------------------------------------------
# HTTP helpers
# ---------------------------------------------------------------------------

def build_session() -> requests.Session:
    session = requests.Session()
    retry = Retry(
        total=3,
        backoff_factor=1.0,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
        raise_on_status=False,
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    session.headers.update(HEADERS)
    return session


def fetch_url(
    session: requests.Session, url: str
) -> tuple[str | None, int | str]:
    try:
        response = session.get(url, timeout=REQUEST_TIMEOUT_SECONDS)
        if response.status_code != 200:
            logger.warning("HTTP %s: %s", response.status_code, url)
            return None, response.status_code
        return response.text, response.status_code
    except requests.RequestException as exc:
        logger.error("Fetch error for %s: %s", url, exc)
        return None, "request_error"


# ---------------------------------------------------------------------------
# JSONL output (atomic write)
# ---------------------------------------------------------------------------

def write_jsonl(items: list[dict[str, Any]], path: Path) -> None:
    """Write *items* to *path* as newline-delimited JSON (atomic)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(".jsonl.tmp")
    try:
        with open(tmp_path, "w", encoding="utf-8") as f:
            for item in items:
                f.write(json.dumps(item, ensure_ascii=False) + "\n")
        os.replace(tmp_path, path)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise


# ---------------------------------------------------------------------------
# Report-row builder
# ---------------------------------------------------------------------------

def _build_fetch_failed_row(url: str, status_code: int | str) -> dict[str, Any]:
    return {
        "source_url": url,
        "title": "",
        "fetch_status_code": status_code,
        "parse_status": "fetch_failed",
        "content_access_status": "unknown",
        "content_length": 0,
        "public_preview_length": 0,
        "missing_fields": "n/a",
        "is_draft": False,
        "document_number": "",
        "issued_date": "",
        "effective_date": "",
        "expired_date": "",
        "status": "",
        "signer": "",
        "field": "",
        "attachment_count": 0,
    }


def _build_parsed_row(
    item: dict[str, Any], status_code: int | str
) -> dict[str, Any]:
    missing = item.get("missing_fields", [])
    return {
        "source_url": item.get("source_url", ""),
        "title": item.get("title", ""),
        "fetch_status_code": status_code,
        "parse_status": item.get("parse_status", ""),
        "content_access_status": item.get("content_access_status", ""),
        "content_length": len(item.get("content_text", "")),
        "public_preview_length": len(item.get("public_preview_text", "")),
        "missing_fields": ", ".join(missing) if missing else "",
        "is_draft": item.get("is_draft", False),
        "document_number": item.get("document_number", ""),
        "issued_date": item.get("issued_date", ""),
        "effective_date": item.get("effective_date", ""),
        "expired_date": item.get("expired_date", ""),
        "status": item.get("status", ""),
        "signer": item.get("signer", ""),
        "field": item.get("field", ""),
        "attachment_count": len(item.get("attachments", [])),
    }


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%H:%M:%S",
    )

    if not INPUT_CSV.exists():
        raise FileNotFoundError(
            f"Cannot find {INPUT_CSV}. Run crawl_legal_documents.py first."
        )

    df = pd.read_csv(INPUT_CSV, encoding="utf-8-sig")

    # Filter to legal documents only
    legal_df = df[
        (df["document_group"] == "legal_document")
        & (df["document_type"].isin(["law_document", "document"]))
    ].copy()
    legal_df = legal_df.dropna(subset=["detail_page_url"])
    legal_df = legal_df.drop_duplicates(subset=["detail_page_url"])

    logger.info("Legal document URLs to parse: %d", len(legal_df))

    session = build_session()
    parsed_items: list[dict[str, Any]] = []
    report_rows: list[dict[str, Any]] = []

    for _, row in legal_df.iterrows():
        url = str(row["detail_page_url"]).strip()
        if not url or url == "nan":
            continue

        logger.info("Parsing: %s", url)
        html_text, status_code = fetch_url(session, url)
        time.sleep(REQUEST_DELAY_SECONDS)

        if not html_text:
            report_rows.append(_build_fetch_failed_row(url, status_code))
            continue

        item = parse_legal_document(html_text, url)
        parsed_items.append(item)
        report_rows.append(_build_parsed_row(item, status_code))

    # Write outputs
    write_jsonl(parsed_items, OUTPUT_JSONL)

    report_df = pd.DataFrame(report_rows, columns=REPORT_COLUMNS)
    REPORT_CSV.parent.mkdir(parents=True, exist_ok=True)
    report_df.to_csv(REPORT_CSV, index=False, encoding="utf-8-sig")

    # Per-run summary
    status_counts = report_df["parse_status"].value_counts().to_dict()
    print("\n[DONE]")
    print(f"  URLs processed : {len(report_rows)}")
    for status, count in sorted(status_counts.items()):
        print(f"  {status:<28}: {count}")
    print(f"\nOutput  → {OUTPUT_JSONL}")
    print(f"Report  → {REPORT_CSV}")


if __name__ == "__main__":
    main()
