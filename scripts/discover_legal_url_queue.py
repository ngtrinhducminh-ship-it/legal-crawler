"""
Discover LuatVietnam legal document URLs from sitemap/list sources.

This script only reads sitemap URLs and extracts candidate detail URLs.
It does NOT fetch legal detail pages, so it avoids consuming detail-page
request budget before the parser/crawler stage.

Input:
  data/sample_urls.csv

Outputs:
  data/legal_url_queue.csv
  reports/legal_url_queue_report.csv

Run:
  PYTHONPATH=. python3 scripts/discover_legal_url_queue.py
"""

from __future__ import annotations

import argparse
import csv
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urlparse

import pandas as pd
import requests


DEFAULT_INPUT_CSV = Path("data/sample_urls.csv")
DEFAULT_QUEUE_CSV = Path("data/legal_url_queue.csv")
DEFAULT_REPORT_CSV = Path("reports/legal_url_queue_report.csv")

LEGAL_DOC_TYPES = {"law_document", "document"}

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; LegalCrawlerPOC/1.0)"
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Discover legal document URL queue from LuatVietnam sitemaps.")
    parser.add_argument("--input-csv", type=Path, default=DEFAULT_INPUT_CSV)
    parser.add_argument("--output-csv", type=Path, default=DEFAULT_QUEUE_CSV)
    parser.add_argument("--report-csv", type=Path, default=DEFAULT_REPORT_CSV)
    parser.add_argument("--delay", type=float, default=5.0)
    parser.add_argument("--only-legal-documents", action="store_true", default=True)
    parser.add_argument("--max-sitemap-urls", type=int, default=None)
    return parser.parse_args()


def is_xml_url(url: str) -> bool:
    return urlparse(url).path.lower().endswith(".xml")


def fetch_text(session: requests.Session, url: str, timeout: int = 30) -> tuple[str, int | str]:
    try:
        response = session.get(url, timeout=timeout)
        if response.status_code != 200:
            return "", response.status_code
        return response.text, response.status_code
    except requests.RequestException as exc:
        return "", f"request_error:{exc.__class__.__name__}"


def extract_locs(xml_text: str) -> list[str]:
    if not xml_text.strip():
        return []

    try:
        root = ET.fromstring(xml_text.encode("utf-8"))
    except ET.ParseError:
        return []

    locs: list[str] = []
    for elem in root.iter():
        if elem.tag.endswith("loc") and elem.text:
            locs.append(elem.text.strip())

    return locs


def discover_from_sitemap(
    session: requests.Session,
    sitemap_url: str,
    delay: float,
    max_urls: int | None,
) -> tuple[list[str], list[dict]]:
    queue: list[str] = []
    report_rows: list[dict] = []

    xml_text, status = fetch_text(session, sitemap_url)
    time.sleep(delay)

    report_rows.append({
        "sitemap_url": sitemap_url,
        "fetch_status": status,
        "loc_count": 0,
        "detail_url_count": 0,
        "child_sitemap_count": 0,
    })

    if not xml_text:
        return queue, report_rows

    locs = extract_locs(xml_text)
    child_sitemaps = [loc for loc in locs if is_xml_url(loc)]
    detail_urls = [loc for loc in locs if not is_xml_url(loc)]

    if detail_urls:
        if max_urls is not None:
            detail_urls = detail_urls[:max_urls]
        queue.extend(detail_urls)
        report_rows[-1]["loc_count"] = len(locs)
        report_rows[-1]["detail_url_count"] = len(detail_urls)
        report_rows[-1]["child_sitemap_count"] = 0
        return queue, report_rows

    report_rows[-1]["loc_count"] = len(locs)
    report_rows[-1]["child_sitemap_count"] = len(child_sitemaps)

    for child in child_sitemaps:
        if max_urls is not None and len(queue) >= max_urls:
            break

        child_xml, child_status = fetch_text(session, child)
        time.sleep(delay)

        child_locs = extract_locs(child_xml) if child_xml else []
        child_detail_urls = [loc for loc in child_locs if not is_xml_url(loc)]

        remaining = None if max_urls is None else max_urls - len(queue)
        if remaining is not None:
            child_detail_urls = child_detail_urls[:remaining]

        queue.extend(child_detail_urls)

        report_rows.append({
            "sitemap_url": child,
            "fetch_status": child_status,
            "loc_count": len(child_locs),
            "detail_url_count": len(child_detail_urls),
            "child_sitemap_count": 0,
        })

    return queue, report_rows


def main() -> None:
    args = parse_args()

    if not args.input_csv.exists():
        raise SystemExit(f"Input not found: {args.input_csv}")

    df = pd.read_csv(args.input_csv, encoding="utf-8-sig")

    if args.only_legal_documents:
        df = df[df["document_type"].isin(LEGAL_DOC_TYPES)].copy()

    session = requests.Session()
    session.headers.update(HEADERS)

    all_urls: list[dict] = []
    all_reports: list[dict] = []
    seen: set[str] = set()

    for _, row in df.iterrows():
        list_page_url = str(row.get("list_page_url", "")).strip()
        if not list_page_url or list_page_url == "nan":
            continue

        urls, reports = discover_from_sitemap(
            session=session,
            sitemap_url=list_page_url,
            delay=args.delay,
            max_urls=args.max_sitemap_urls,
        )

        all_reports.extend(reports)

        for url in urls:
            if url in seen:
                continue
            seen.add(url)
            all_urls.append({
                "detail_page_url": url,
                "document_group": row.get("document_group", "legal_document"),
                "document_type": row.get("document_type", "law_document"),
                "subcategory": row.get("subcategory", ""),
                "queue_status": "pending",
                "last_fetch_status": "",
                "attempt_count": 0,
                "last_attempt_at": "",
                "notes": "",
            })

    args.output_csv.parent.mkdir(parents=True, exist_ok=True)
    args.report_csv.parent.mkdir(parents=True, exist_ok=True)

    pd.DataFrame(all_urls).to_csv(args.output_csv, index=False, encoding="utf-8-sig")
    pd.DataFrame(all_reports).to_csv(args.report_csv, index=False, encoding="utf-8-sig")

    print("Legal URL queue discovery complete")
    print(f"Input rows: {len(df)}")
    print(f"Unique detail URLs discovered: {len(all_urls)}")
    print(f"Queue CSV: {args.output_csv}")
    print(f"Report CSV: {args.report_csv}")


if __name__ == "__main__":
    main()
