"""
scripts/crawl_legal_documents.py — Day 1: sitemap-based URL sampling and
field-availability survey for LuatVietnam.vn.

Safe defaults — output files are NEVER overwritten by a bad run:
  A run must pass quality checks (success rate, 429 rate, no early stop)
  before its results replace the main output files. Failed runs are always
  saved to *_partial files so you can inspect them without losing good data.

Common usage
------------
Small safe test (2 URLs per list page, generous delay):
    PYTHONPATH=. python3 scripts/crawl_legal_documents.py \\
        --max-detail-per-list-page 2 --delay 20 \\
        --cooldown-on-429 180 --max-consecutive-429 2 \\
        --only-legal-documents

Cautious scale test (skip already-collected URLs):
    PYTHONPATH=. python3 scripts/crawl_legal_documents.py \\
        --max-detail-per-list-page 5 --delay 10 \\
        --cooldown-on-429 180 --max-consecutive-429 3 \\
        --only-legal-documents --skip-already-successful

Aggressive run (works but will warn you):
    PYTHONPATH=. python3 scripts/crawl_legal_documents.py \\
        --max-detail-per-list-page 30 --delay 1.5 --only-legal-documents
"""

import argparse
import logging
import os
import time
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlparse

import pandas as pd
import requests
from bs4 import BeautifulSoup
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

DEFAULT_INPUT_CSV        = Path("data/sample_urls.csv")
DEFAULT_OUTPUT_CSV       = Path("data/sample_urls_filled.csv")
DEFAULT_FIELD_REPORT_CSV = Path("reports/field_availability_auto.csv")
DEFAULT_SUMMARY_CSV      = Path("reports/crawl_run_summary.csv")

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; LegalCrawlerPOC/1.0)"}

REQUIRED_INPUT_COLUMNS = [
    "document_group", "document_type", "subcategory",
    "list_page_url", "detail_page_url", "title_sample", "notes", "priority",
]

# Field → keywords to look for in page text / HTML
FIELD_KEYWORDS: dict[str, list[str]] = {
    "title":             ["h1"],
    "document_number":   ["Số hiệu", "Số văn bản"],
    "document_type":     ["Loại văn bản"],
    "issuing_authority": ["Cơ quan ban hành"],
    "issued_date":       ["Ngày ban hành"],
    "effective_date":    ["Ngày có hiệu lực"],
    "expired_date":      ["Ngày hết hiệu lực"],
    "status":            ["Tình trạng hiệu lực", "Hiệu lực"],
    "signer":            ["Người ký"],
    "field":             ["Lĩnh vực"],
    "summary":           ["Tóm tắt"],
    "content":           ["Điều 1", "Căn cứ", "Nội dung", "Toàn văn"],
    "attachments":       [".pdf", ".doc", ".docx"],
    "related_documents": ["Văn bản liên quan", "Văn bản được căn cứ", "Văn bản bị thay thế"],
    "author":            ["Tác giả", "Theo"],
    "published_date":    ["Ngày đăng", "Cập nhật"],
    "category":          ["Chuyên mục"],
    "images":            ["img"],
    "related_links":     ["Tin liên quan", "Bài viết liên quan"],
}

# Body-specific paywall phrases 

RESTRICTED_BODY_PHRASES: tuple[str, ...] = (
    "đây là tiện ích dành cho tài khoản",
    "tiêu chuẩn hoặc nâng cao. vui lòng đăng nhập",
    "nâng cao. vui lòng đăng nhập",
    "đăng nhập để xem chi tiết",
    "vui lòng đăng nhập để xem toàn bộ nội dung",
    "đăng nhập để xem toàn bộ nội dung",
    "tài khoản thành viên",
    "gói dịch vụ nâng cao",
)

FIELDS_BY_DOC_TYPE: dict[str, list[str]] = {
    "law_document": [
        "title", "document_number", "document_type", "issuing_authority",
        "issued_date", "effective_date", "expired_date", "status",
        "signer", "field", "summary", "content", "attachments", "related_documents",
    ],
    "document": [
        "title", "document_number", "document_type", "issuing_authority",
        "issued_date", "effective_date", "expired_date", "status",
        "signer", "field", "summary", "content", "attachments", "related_documents",
    ],
    "news":     ["title", "author", "published_date", "category", "summary", "content", "images", "related_links"],
    "article":  ["title", "author", "published_date", "category", "summary", "content", "images", "related_links"],
    "judgment": ["title", "published_date", "content", "attachments", "related_links"],
}
FIELDS_FALLBACK: list[str] = ["title", "content"]

LEGAL_DOC_TYPES: frozenset[str] = frozenset({"law_document", "document"})


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Day 1 — sitemap sampling and field survey for LuatVietnam.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )

    # Paths
    p.add_argument("--input-csv",         type=Path, default=DEFAULT_INPUT_CSV)
    p.add_argument("--output-csv",        type=Path, default=DEFAULT_OUTPUT_CSV)
    p.add_argument("--field-report-csv",  type=Path, default=DEFAULT_FIELD_REPORT_CSV)
    p.add_argument("--summary-report-csv",type=Path, default=DEFAULT_SUMMARY_CSV)

    # Crawl behaviour
    p.add_argument("--max-detail-per-list-page", type=int,   default=5,
                   help="Max detail URLs sampled per sitemap entry")
    p.add_argument("--delay",                    type=float, default=1.5,
                   help="Seconds between normal requests")
    p.add_argument("--timeout",                  type=int,   default=25,
                   help="HTTP request timeout in seconds")
    p.add_argument("--only-legal-documents",     action="store_true",
                   help="Skip news/article/judgment rows")
    p.add_argument("--skip-already-successful",  action="store_true",
                   help="Skip URLs already in the main output CSV with fetch_status_code 200")

    # 429 handling
    p.add_argument("--max-consecutive-429", type=int,   default=5,
                   help="Stop after this many consecutive 429 responses")
    p.add_argument("--cooldown-on-429",     type=float, default=60.0,
                   help="Seconds to wait after a 429 (overridden by Retry-After header)")

    # Quality / promotion thresholds
    p.add_argument("--min-success-rate",          type=float, default=0.5,
                   help="Minimum success rate required to promote output to main files")
    p.add_argument("--max-429-rate",              type=float, default=0.3,
                   help="Maximum 429 rate allowed before treating run as unsafe")
    p.add_argument("--allow-promote-on-early-stop", action="store_true",
                   help="Allow promoting output even when the run stopped early (not recommended)")

    return p.parse_args()


# ---------------------------------------------------------------------------
# HTTP session
# ---------------------------------------------------------------------------

def build_session(timeout: int) -> requests.Session:
    """
    Session with retry on server errors. 429 is excluded from auto-retry
    so we can handle it manually with cooldown and early-stop logic.
    """
    session = requests.Session()
    retry = Retry(
        total=3,
        backoff_factor=1.0,
        status_forcelist=[500, 502, 503, 504],  # 429 intentionally excluded
        allowed_methods=["GET"],
        raise_on_status=False,
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    session.headers.update(HEADERS)
    session._default_timeout = timeout
    return session


def _timeout(session: requests.Session) -> int:
    return getattr(session, "_default_timeout", 25)


def fetch_url(session: requests.Session, url: str) -> tuple[str | None, int | str]:
    """General fetch for sitemaps. Returns (html, status_code)."""
    try:
        r = session.get(url, timeout=_timeout(session))
        if r.status_code != 200:
            logger.warning("HTTP %s: %s", r.status_code, url)
            return None, r.status_code
        return r.text, r.status_code
    except requests.RequestException as exc:
        logger.error("Fetch error %s: %s", url, exc)
        return None, "request_error"


def fetch_detail_url(
    session: requests.Session, url: str
) -> tuple[str | None, int | str, int | None]:
    """
    Fetch a detail page. Returns (html, status_code, retry_after_seconds).
    retry_after is non-None only on 429 when the server provides the header.
    Does NOT sleep — the caller decides timing.
    """
    try:
        r = session.get(url, timeout=_timeout(session))
        if r.status_code == 429:
            retry_after: int | None = None
            raw = r.headers.get("Retry-After", "")
            if raw.isdigit():
                retry_after = int(raw)
            logger.warning("HTTP 429 (rate limited): %s", url)
            return None, 429, retry_after
        if r.status_code != 200:
            logger.warning("HTTP %s: %s", r.status_code, url)
            return None, r.status_code, None
        return r.text, r.status_code, None
    except requests.RequestException as exc:
        logger.error("Fetch error %s: %s", url, exc)
        return None, "request_error", None


# ---------------------------------------------------------------------------
# 429 rate-limit tracker
# ---------------------------------------------------------------------------

class RateLimitTracker:
    """Tracks consecutive and total 429 responses."""

    def __init__(self, max_consecutive: int, cooldown: float) -> None:
        self.max_consecutive = max_consecutive
        self.cooldown        = cooldown
        self.consecutive_429 = 0
        self.total_429       = 0
        self.max_seen        = 0   # highest consecutive count observed

    def record(self, status_code: int | str) -> None:
        if status_code == 429:
            self.consecutive_429 += 1
            self.total_429       += 1
            self.max_seen = max(self.max_seen, self.consecutive_429)
        else:
            self.consecutive_429 = 0

    def should_stop(self) -> bool:
        return self.consecutive_429 >= self.max_consecutive

    def sleep_duration(self, retry_after: int | None) -> float:
        """Return how long to sleep after a 429."""
        if retry_after and retry_after > 0:
            logger.info("Using server Retry-After: %d s", retry_after)
            return float(retry_after)
        return self.cooldown


# ---------------------------------------------------------------------------
# Sitemap helpers
# ---------------------------------------------------------------------------

def _is_xml(url: str) -> bool:
    return urlparse(url).path.endswith(".xml")


def _locs_from_xml(xml_text: str) -> list[str]:
    soup = BeautifulSoup(xml_text, "xml")
    return [t.get_text(strip=True) for t in soup.find_all("loc")]


def get_detail_urls_from_sitemap(
    session: requests.Session,
    sitemap_url: str,
    max_urls: int,
    delay: float,
) -> list[str]:
    """Return up to max_urls leaf (non-XML) URLs from a sitemap or sitemap index."""
    logger.info("Reading sitemap: %s", sitemap_url)
    xml, _ = fetch_url(session, sitemap_url)
    time.sleep(delay)
    if not xml:
        return []

    locs = _locs_from_xml(xml)
    detail_urls: list[str] = []
    child_sitemaps: list[str] = []

    for loc in locs:
        (_is_xml(loc) and child_sitemaps or detail_urls).append(loc)

    if detail_urls:
        return detail_urls[:max_urls]

    for child in child_sitemaps:
        if len(detail_urls) >= max_urls:
            break
        logger.info("Reading child sitemap: %s", child)
        child_xml, _ = fetch_url(session, child)
        time.sleep(delay)
        if not child_xml:
            continue
        for loc in _locs_from_xml(child_xml):
            if not _is_xml(loc):
                detail_urls.append(loc)
            if len(detail_urls) >= max_urls:
                break

    return detail_urls[:max_urls]


# ---------------------------------------------------------------------------
# HTML helpers
# ---------------------------------------------------------------------------

def extract_title(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    h1 = soup.find("h1")
    if h1 and h1.get_text(strip=True):
        return h1.get_text(" ", strip=True)
    og = soup.find("meta", property="og:title")
    if og and og.get("content"):
        return og["content"].strip()
    tag = soup.find("title")
    return tag.get_text(" ", strip=True) if tag else ""


def page_text_from_html(html: str) -> str:
    return BeautifulSoup(html, "html.parser").get_text("\n", strip=True)


def detect_access_status(page_text: str) -> str:
    """
    Return "Restricted" only when body-specific paywall phrases are present.
    Nav-bar words like "Đăng nhập" are intentionally ignored.
    """
    lower = page_text.lower()
    if any(phrase in lower for phrase in RESTRICTED_BODY_PHRASES):
        return "Restricted"
    return "Public"


# ---------------------------------------------------------------------------
# Field-presence checking
# ---------------------------------------------------------------------------

def check_field_presence(field_name: str, html: str, page_text: str) -> str:
    if field_name == "title":
        soup = BeautifulSoup(html, "html.parser")
        h1 = soup.find("h1")
        return "Yes" if h1 and h1.get_text(strip=True) else "No"
    if field_name == "images":
        return "Yes" if BeautifulSoup(html, "html.parser").find("img") else "No"
    if field_name == "attachments":
        lower_html = html.lower()
        return "Yes" if any(ext in lower_html for ext in [".pdf", ".doc", ".docx"]) else "No"
    lower_text = page_text.lower()
    for kw in FIELD_KEYWORDS.get(field_name, []):
        if kw.lower() in lower_text:
            return "Yes"
    return "No"


def fields_for_doc_type(document_type: str) -> list[str]:
    return FIELDS_BY_DOC_TYPE.get(document_type, FIELDS_FALLBACK)


# ---------------------------------------------------------------------------
# Per-list-page stats (feeds the summary CSV)
# ---------------------------------------------------------------------------

@dataclass
class ListPageStats:
    document_group:          str
    document_type:           str
    list_page_url:           str
    attempted_detail_urls:   int = 0
    successful_fetches:      int = 0
    restricted_or_summary_only: int = 0
    fetch_failed:            int = 0
    http_429_count:          int = 0
    max_consecutive_429_seen: int = 0
    output_rows:             int = 0
    stopped_early_reason:    str = ""
    # filled in by write_outputs()
    success_rate:            float = 0.0
    http_429_rate:           float = 0.0
    promoted_to_main_output: bool  = False
    output_path_used:        str   = ""

    def compute_rates(self) -> None:
        n = self.attempted_detail_urls
        self.success_rate  = round(self.successful_fetches / n, 3) if n else 0.0
        self.http_429_rate = round(self.http_429_count / n, 3)     if n else 0.0

    def to_dict(self) -> dict:
        return {
            "document_group":           self.document_group,
            "document_type":            self.document_type,
            "list_page_url":            self.list_page_url,
            "attempted_detail_urls":    self.attempted_detail_urls,
            "successful_fetches":       self.successful_fetches,
            "restricted_or_summary_only": self.restricted_or_summary_only,
            "fetch_failed":             self.fetch_failed,
            "http_429_count":           self.http_429_count,
            "max_consecutive_429_seen": self.max_consecutive_429_seen,
            "success_rate":             self.success_rate,
            "http_429_rate":            self.http_429_rate,
            "stopped_early_reason":     self.stopped_early_reason,
            "promoted_to_main_output":  self.promoted_to_main_output,
            "output_path_used":         self.output_path_used,
        }


# ---------------------------------------------------------------------------
# Quality check + output promotion
# ---------------------------------------------------------------------------

def is_run_safe_to_promote(
    filled_rows: list[dict],
    stopped_early: bool,
    rate_limiter: RateLimitTracker,
    args: argparse.Namespace,
) -> tuple[bool, str]:
    """
    Return (is_safe, reason).

    A run is considered unsafe if any of these are true:
    - no output rows
    - all rows are Fetch Failed
    - success rate < --min-success-rate
    - 429 rate > --max-429-rate
    - stopped early (unless --allow-promote-on-early-stop is set)
    """
    total = len(filled_rows)

    if total == 0:
        return False, "no output rows"

    all_failed = all(r.get("access_status") == "Fetch Failed" for r in filled_rows)
    if all_failed:
        return False, "all rows are Fetch Failed"

    successful = sum(1 for r in filled_rows if r.get("access_status") in ("Public", "Restricted"))
    success_rate = successful / total
    if success_rate < args.min_success_rate:
        return False, f"success rate {success_rate:.1%} < --min-success-rate {args.min_success_rate:.1%}"

    rate_429 = rate_limiter.total_429 / total
    if rate_429 > args.max_429_rate:
        return False, f"429 rate {rate_429:.1%} > --max-429-rate {args.max_429_rate:.1%}"

    if stopped_early and not args.allow_promote_on_early_stop:
        return False, "run stopped early due to repeated 429 (use --allow-promote-on-early-stop to override)"

    return True, ""


def _partial_path(path: Path) -> Path:
    """Return e.g. data/sample_urls_filled_partial.csv"""
    return path.with_stem(path.stem + "_partial")


# ---------------------------------------------------------------------------
# Atomic CSV write
# ---------------------------------------------------------------------------

def write_csv_atomic(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".csv.tmp")
    try:
        df.to_csv(tmp, index=False, encoding="utf-8-sig")
        os.replace(tmp, path)
    except Exception:
        tmp.unlink(missing_ok=True)
        raise


def write_outputs(
    filled_rows:      list[dict],
    field_rows:       list[dict],
    summary_stats:    list[ListPageStats],
    stopped_early:    bool,
    rate_limiter:     RateLimitTracker,
    args:             argparse.Namespace,
) -> tuple[bool, str]:
    """
    Decide whether to promote to main files or write to partial files.
    Updates each ListPageStats with rates and promotion info.
    Returns (promoted, reason_if_not).
    """
    safe, reason = is_run_safe_to_promote(filled_rows, stopped_early, rate_limiter, args)

    if safe:
        out_csv   = args.output_csv
        field_csv = args.field_report_csv
        sum_csv   = args.summary_report_csv
        logger.info("Run passed quality checks — promoting to main output files.")
    else:
        out_csv   = _partial_path(args.output_csv)
        field_csv = _partial_path(args.field_report_csv)
        sum_csv   = _partial_path(args.summary_report_csv)
        logger.warning("Run did NOT pass quality checks: %s", reason)
        logger.warning("Writing to partial files. Main output files are unchanged.")

    # Update stats with rates + promotion info
    for s in summary_stats:
        s.compute_rates()
        s.promoted_to_main_output = safe
        s.output_path_used        = str(out_csv)

    write_csv_atomic(pd.DataFrame(filled_rows),             out_csv)
    write_csv_atomic(pd.DataFrame(field_rows),              field_csv)
    write_csv_atomic(pd.DataFrame(s.to_dict() for s in summary_stats), sum_csv)

    return safe, reason


# ---------------------------------------------------------------------------
# Skip-already-successful helper
# ---------------------------------------------------------------------------

def load_already_successful_urls(output_csv: Path) -> set[str]:
    """
    Read the existing main output CSV and return URLs that had a successful
    fetch (fetch_status_code == 200). Returns an empty set if the file
    doesn't exist or the column is missing.
    """
    if not output_csv.exists():
        return set()
    try:
        df = pd.read_csv(output_csv, encoding="utf-8-sig")
        if "fetch_status_code" not in df.columns or "detail_page_url" not in df.columns:
            return set()
        successful = df[df["fetch_status_code"] == 200]["detail_page_url"]
        urls = set(successful.dropna().astype(str))
        logger.info("--skip-already-successful: %d URLs already collected", len(urls))
        return urls
    except Exception as exc:
        logger.warning("Could not read existing output CSV: %s", exc)
        return set()


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%H:%M:%S",
    )

    args = parse_args()

    # Warn on aggressive crawl settings
    if args.max_detail_per_list_page >= 20 and args.delay < 5:
        logger.warning(
            "Aggressive crawl settings detected (--max-detail-per-list-page=%d, --delay=%.1f). "
            "This may trigger HTTP 429. Consider a smaller batch size or a longer delay.",
            args.max_detail_per_list_page,
            args.delay,
        )

    if not args.input_csv.exists():
        raise FileNotFoundError(f"Cannot find input CSV: {args.input_csv}")

    df_input = pd.read_csv(args.input_csv, encoding="utf-8-sig")
    for col in REQUIRED_INPUT_COLUMNS:
        if col not in df_input.columns:
            raise ValueError(f"Missing required column: {col!r}")

    if args.only_legal_documents:
        df_input = df_input[df_input["document_type"].isin(LEGAL_DOC_TYPES)].copy()
        logger.info("--only-legal-documents: %d rows", len(df_input))

    already_done: set[str] = set()
    if args.skip_already_successful:
        already_done = load_already_successful_urls(args.output_csv)

    session      = build_session(args.timeout)
    rate_limiter = RateLimitTracker(
        max_consecutive=args.max_consecutive_429,
        cooldown=args.cooldown_on_429,
    )

    filled_rows:   list[dict]          = []
    field_rows:    list[dict]          = []
    summary_stats: list[ListPageStats] = []
    stopped_early  = False

    for _, row in df_input.iterrows():
        if stopped_early:
            break

        list_page_url = str(row["list_page_url"]).strip()
        if not list_page_url or list_page_url == "nan":
            continue

        stats = ListPageStats(
            document_group=str(row["document_group"]),
            document_type =str(row["document_type"]),
            list_page_url =list_page_url,
        )

        detail_urls = get_detail_urls_from_sitemap(
            session, list_page_url, args.max_detail_per_list_page, args.delay,
        )

        if not detail_urls:
            logger.warning("No detail URLs for %s", list_page_url)
            summary_stats.append(stats)
            continue

        stats.attempted_detail_urls = len(detail_urls)

        for detail_url in detail_urls:
            # Skip URLs already successfully collected
            if detail_url in already_done:
                logger.info("Skipping (already collected): %s", detail_url)
                continue

            logger.info("Fetching: %s", detail_url)
            html, status_code, retry_after = fetch_detail_url(session, detail_url)

            # ---- 429 branch ------------------------------------------------
            if status_code == 429:
                stats.fetch_failed   += 1
                stats.http_429_count += 1
                rate_limiter.record(429)
                stats.max_consecutive_429_seen = max(
                    stats.max_consecutive_429_seen, rate_limiter.consecutive_429
                )

                # Record the failed row
                failed_row = row.to_dict()
                failed_row.update({
                    "detail_page_url":  detail_url,
                    "title_sample":     "",
                    "fetch_status_code": 429,
                    "access_status":    "Fetch Failed",
                })
                filled_rows.append(failed_row)
                stats.output_rows += 1

                for f in fields_for_doc_type(str(row["document_type"]).strip()):
                    field_rows.append({
                        "source_url":       detail_url,
                        "document_group":   row["document_group"],
                        "document_type":    row["document_type"],
                        "field":            f,
                        "presence":         "Unknown",
                        "access_status":    "Fetch Failed",
                        "fetch_status_code": 429,
                    })

                # Stop early check — do NOT sleep if stopping
                if rate_limiter.should_stop():
                    logger.error(
                        "Stopping early: %d consecutive 429 responses "
                        "(--max-consecutive-429=%d).",
                        rate_limiter.consecutive_429, args.max_consecutive_429,
                    )
                    stats.stopped_early_reason = "repeated_http_429"
                    stopped_early = True
                    break

                # Sleep the cooldown and continue to next URL
                sleep_secs = rate_limiter.sleep_duration(retry_after)
                logger.warning("Sleeping %.0f s before next request...", sleep_secs)
                time.sleep(sleep_secs)
                continue

            # ---- non-429 branch --------------------------------------------
            rate_limiter.record(status_code)

            if not html:
                title_sample = ""
                page_text    = ""
                access_status = "Fetch Failed"
                stats.fetch_failed += 1
            else:
                title_sample  = extract_title(html)
                page_text     = page_text_from_html(html)
                access_status = detect_access_status(page_text)
                stats.successful_fetches += 1
                if access_status == "Restricted":
                    stats.restricted_or_summary_only += 1

            time.sleep(args.delay)

            new_row = row.to_dict()
            new_row.update({
                "detail_page_url":   detail_url,
                "title_sample":      title_sample,
                "fetch_status_code": status_code,
                "access_status":     access_status,
            })
            filled_rows.append(new_row)
            stats.output_rows += 1

            doc_type = str(row["document_type"]).strip()
            for f in fields_for_doc_type(doc_type):
                field_rows.append({
                    "source_url":        detail_url,
                    "document_group":    row["document_group"],
                    "document_type":     row["document_type"],
                    "field":             f,
                    "presence":          check_field_presence(f, html, page_text) if html else "Unknown",
                    "access_status":     access_status,
                    "fetch_status_code": status_code,
                })

        summary_stats.append(stats)

    # Write outputs and decide promotion
    promoted, not_promoted_reason = write_outputs(
        filled_rows, field_rows, summary_stats, stopped_early, rate_limiter, args
    )

    # Final summary
    total      = len(filled_rows)
    public     = sum(1 for r in filled_rows if r.get("access_status") == "Public")
    restricted = sum(1 for r in filled_rows if r.get("access_status") == "Restricted")
    failed     = sum(1 for r in filled_rows if r.get("access_status") == "Fetch Failed")
    total_429  = rate_limiter.total_429
    success_rate = (public + restricted) / total if total else 0.0
    rate_429     = total_429 / total if total else 0.0

    out_csv   = args.output_csv        if promoted else _partial_path(args.output_csv)
    field_csv = args.field_report_csv  if promoted else _partial_path(args.field_report_csv)
    sum_csv   = args.summary_report_csv if promoted else _partial_path(args.summary_report_csv)

    status_line = "✓  DONE" if not stopped_early else "⚠  STOPPED EARLY (repeated HTTP 429)"
    promoted_line = "✓  Promoted to main output files" if promoted else f"✗  Saved as partial output  ({not_promoted_reason})"

    print(f"""
{'=' * 56}
  {status_line}
{'=' * 56}
  URLs attempted      : {total}
  Public              : {public}
  Restricted          : {restricted}
  Fetch failed        : {failed}
  HTTP 429 responses  : {total_429}
  Success rate        : {success_rate:.1%}
  429 rate            : {rate_429:.1%}
  Stopped early       : {'yes' if stopped_early else 'no'}

  {promoted_line}

  Output CSV    → {out_csv}
  Field report  → {field_csv}
  Run summary   → {sum_csv}
{'=' * 56}""")

    if not promoted:
        print("  ➜  Main output files were NOT changed.")
        print("  ➜  Inspect the partial files to see what happened.")
        if stopped_early or total_429 > 0:
            print("  ➜  To retry safely:")
            print("       --delay 10 --cooldown-on-429 180 --max-consecutive-429 2")


if __name__ == "__main__":
    main()