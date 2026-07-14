"""
Crawl LuatVietnam legal document detail pages from a persistent URL queue.

This is the scalable crawler stage:
- Reads data/legal_url_queue.csv
- Picks a small number of pending URLs
- Fetches and parses each detail page once
- Appends parsed records to data/legal_documents_parsed.jsonl
- Updates queue status so future runs can resume
- Stops immediately on HTTP 429 by default

No bypassing, no proxy, no CAPTCHA/login handling.
"""

from __future__ import annotations

import argparse
import json
import os
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from parsers.legal_document_parser import parse_legal_document


DEFAULT_QUEUE_CSV = Path("data/legal_url_queue.csv")
DEFAULT_PARSED_JSONL = Path("data/legal_documents_parsed.jsonl")
DEFAULT_REPORT_CSV = Path("reports/legal_queue_crawl_report.csv")

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; LegalCrawlerPOC/1.0)"
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Crawl legal detail pages from persistent queue.")
    parser.add_argument("--queue-csv", type=Path, default=DEFAULT_QUEUE_CSV)
    parser.add_argument("--parsed-jsonl", type=Path, default=DEFAULT_PARSED_JSONL)
    parser.add_argument("--report-csv", type=Path, default=DEFAULT_REPORT_CSV)
    parser.add_argument("--max-new-urls", type=int, default=1)
    parser.add_argument("--delay", type=float, default=120.0)
    parser.add_argument("--timeout", type=int, default=30)
    parser.add_argument("--stop-on-first-429", action="store_true", default=True)
    parser.add_argument("--include-rate-limited", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args()


def build_session() -> requests.Session:
    session = requests.Session()

    # Retry server errors, but not 429. 429 is handled manually.
    retry = Retry(
        total=2,
        backoff_factor=1.0,
        status_forcelist=[500, 502, 503, 504],
        allowed_methods=["GET"],
        raise_on_status=False,
    )

    adapter = HTTPAdapter(max_retries=retry)
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    session.headers.update(HEADERS)
    return session


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []

    records: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                print(f"[WARN] Invalid JSONL line skipped: {line_number}")

    return records


def write_jsonl_atomic(records: list[dict[str, Any]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(".jsonl.tmp")

    with tmp_path.open("w", encoding="utf-8") as file:
        for record in records:
            file.write(json.dumps(record, ensure_ascii=False) + "\n")

    os.replace(tmp_path, path)


def write_queue_atomic(queue: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(".csv.tmp")
    queue.to_csv(tmp_path, index=False, encoding="utf-8-sig")
    os.replace(tmp_path, path)


def ensure_queue_columns(queue: pd.DataFrame) -> pd.DataFrame:
    required_defaults = {
        "queue_status": "pending",
        "last_fetch_status": "",
        "attempt_count": 0,
        "last_attempt_at": "",
        "notes": "",
    }

    for column, default in required_defaults.items():
        if column not in queue.columns:
            queue[column] = default

    queue["queue_status"] = queue["queue_status"].fillna("pending")
    queue["attempt_count"] = pd.to_numeric(queue["attempt_count"], errors="coerce").fillna(0).astype(int)

    return queue


def select_queue_indices(queue: pd.DataFrame, max_new_urls: int, include_rate_limited: bool) -> list[int]:
    allowed_statuses = {"pending"}
    if include_rate_limited:
        allowed_statuses.add("rate_limited")

    mask = queue["queue_status"].isin(allowed_statuses)
    return list(queue[mask].head(max_new_urls).index)


def fetch_url(session: requests.Session, url: str, timeout: int) -> tuple[str, int | str]:
    try:
        response = session.get(url, timeout=timeout)
        if response.status_code != 200:
            return "", response.status_code
        return response.text, response.status_code
    except requests.RequestException as exc:
        return "", f"request_error:{exc.__class__.__name__}"


def main() -> None:
    args = parse_args()

    if not args.queue_csv.exists():
        raise SystemExit(f"Queue not found: {args.queue_csv}. Run discover_legal_url_queue.py first.")

    queue = pd.read_csv(args.queue_csv, encoding="utf-8-sig")
    queue = ensure_queue_columns(queue)

    parsed_records = read_jsonl(args.parsed_jsonl)
    already_parsed_urls = {
        str(record.get("source_url", "")).strip()
        for record in parsed_records
        if str(record.get("source_url", "")).strip()
    }

    # Mark already parsed URLs in queue, without fetching them again.
    if "detail_page_url" not in queue.columns:
        raise SystemExit("Queue CSV must contain column: detail_page_url")

    already_mask = queue["detail_page_url"].astype(str).isin(already_parsed_urls)
    queue.loc[already_mask, "queue_status"] = "already_collected"
    queue.loc[already_mask, "last_fetch_status"] = "200"
    queue.loc[already_mask, "notes"] = queue.loc[already_mask, "notes"].fillna("").astype(str)

    indices = select_queue_indices(queue, args.max_new_urls, args.include_rate_limited)

    print("Queue crawl starting")
    print(f"Queue rows: {len(queue)}")
    print(f"Already parsed URLs: {len(already_parsed_urls)}")
    print(f"Selected URLs this run: {len(indices)}")
    print(f"Dry run: {args.dry_run}")

    if not indices:
        print("No pending URLs selected.")
        write_queue_atomic(queue, args.queue_csv)
        return

    if args.dry_run:
        print("\nSelected URLs:")
        for idx in indices:
            print("-", queue.loc[idx, "detail_page_url"])
        return

    session = build_session()
    report_rows: list[dict[str, Any]] = []
    new_records: list[dict[str, Any]] = []
    stopped_due_to_429 = False

    for position, idx in enumerate(indices, start=1):
        url = str(queue.loc[idx, "detail_page_url"]).strip()
        now = datetime.now().isoformat(timespec="seconds")

        print("\n" + "=" * 72)
        print(f"[{position}/{len(indices)}] Fetching: {url}")
        print("=" * 72)

        queue.loc[idx, "attempt_count"] = int(queue.loc[idx, "attempt_count"]) + 1
        queue.loc[idx, "last_attempt_at"] = now

        html, status = fetch_url(session, url, args.timeout)
        queue.loc[idx, "last_fetch_status"] = str(status)

        row = {
            "detail_page_url": url,
            "fetch_status": status,
            "queue_status_before": queue.loc[idx, "queue_status"],
            "queue_status_after": "",
            "parse_status": "",
            "content_access_status": "",
            "title": "",
            "error": "",
            "attempted_at": now,
        }

        if status == 429:
            queue.loc[idx, "queue_status"] = "rate_limited"
            queue.loc[idx, "notes"] = "HTTP 429 rate limited; stopped early"
            row["queue_status_after"] = "rate_limited"
            row["error"] = "HTTP 429 rate limited"
            report_rows.append(row)
            stopped_due_to_429 = True
            print("HTTP 429 received. Stopping early.")
            break

        if status != 200 or not html:
            queue.loc[idx, "queue_status"] = "failed_fetch"
            queue.loc[idx, "notes"] = f"Fetch failed: {status}"
            row["queue_status_after"] = "failed_fetch"
            row["error"] = f"Fetch failed: {status}"
            report_rows.append(row)
            print(f"Fetch failed: {status}")
            time.sleep(args.delay)
            continue

        try:
            parsed = parse_legal_document(html, url)
            new_records.append(parsed)

            parse_status = parsed.get("parse_status", "")
            access_status = parsed.get("content_access_status", "")
            title = parsed.get("title", "")

            if access_status == "restricted_or_summary_only" or parse_status == "restricted":
                queue.loc[idx, "queue_status"] = "restricted"
            else:
                queue.loc[idx, "queue_status"] = "success"

            queue.loc[idx, "notes"] = "Fetched and parsed"

            row["queue_status_after"] = queue.loc[idx, "queue_status"]
            row["parse_status"] = parse_status
            row["content_access_status"] = access_status
            row["title"] = title

            print(f"Parsed: {title[:100]}")
            print(f"parse_status: {parse_status}")
            print(f"content_access_status: {access_status}")

        except Exception as exc:
            queue.loc[idx, "queue_status"] = "parse_error"
            queue.loc[idx, "notes"] = f"Parse error: {exc}"
            row["queue_status_after"] = "parse_error"
            row["error"] = str(exc)
            print(f"Parse error: {exc}")

        report_rows.append(row)

        if position < len(indices):
            print(f"Sleeping {args.delay:.0f}s before next URL...")
            time.sleep(args.delay)

    all_records = parsed_records + new_records
    write_jsonl_atomic(all_records, args.parsed_jsonl)
    write_queue_atomic(queue, args.queue_csv)

    args.report_csv.parent.mkdir(parents=True, exist_ok=True)
    report_df = pd.DataFrame(report_rows)
    if args.report_csv.exists():
        old = pd.read_csv(args.report_csv, encoding="utf-8-sig")
        report_df = pd.concat([old, report_df], ignore_index=True)
    report_df.to_csv(args.report_csv, index=False, encoding="utf-8-sig")

    print("\n" + "=" * 72)
    print("QUEUE CRAWL SUMMARY")
    print("=" * 72)
    print(f"Attempted this run: {len(report_rows)}")
    print(f"New parsed records: {len(new_records)}")
    print(f"Stopped due to 429: {'yes' if stopped_due_to_429 else 'no'}")
    print(f"Parsed JSONL: {args.parsed_jsonl}")
    print(f"Queue CSV: {args.queue_csv}")
    print(f"Report CSV: {args.report_csv}")
    print("\nQueue status:")
    print(queue["queue_status"].value_counts(dropna=False))

    if stopped_due_to_429:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
