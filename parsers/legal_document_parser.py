"""
Parser for LuatVietnam.vn legal document detail pages.

Design principles
-----------------
- Every extraction function is pure (soup/text in → value out). No global
  state, no side effects beyond logging.
- Restricted-content detection errs on the side of false-negative (treat as
  public) rather than silently discarding real content. A dedicated heuristic
  guards against nav-bar keyword false positives.
- All date parsing is centralised in one place and tested against the two
  formats found on the site.
- Field-presence checking in collect_samples is kept separate from the parser
  so both can evolve independently.
"""

import logging
import re
from datetime import date, datetime
from typing import Any

from bs4 import BeautifulSoup, Tag

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Text utilities
# ---------------------------------------------------------------------------

# Characters that should be treated as "no value present"
_INVALID_SENTINELS: frozenset[str] = frozenset({
    "", ":", "-", "--", "—", "...", "N/A", "nan", "None", "n/a",
    "đang cập nhật", "chưa xác định",
})

# Boilerplate UI fragments to strip from extracted content
_BOILERPLATE_KEYWORDS: tuple[str, ...] = (
    "Tổng quan", "VB gốc", "Tiếng Anh", "VB liên quan", "Lược đồ",
    "Tính năng này", "Nội dung", "Tải về", "Lưu", "Theo dõi VB",
    "Ghi chú", "Báo lỗi", "In", "Gửi liên kết tới Email", "Chia sẻ:",
    "Đây là tiện ích dành cho tài khoản", "Tiêu chuẩn", "Nâng cao",
    "Vui lòng", "Đăng nhập", "Đăng ký", "tài khoản để xem chi tiết",
    "tài khoản thành viên", "Nếu chưa có tài", "để xem chi tiết", "tại đây",
)

# Legal text markers that confirm a page exposes the actual document body
_LEGAL_CONTENT_MARKERS: tuple[str, ...] = (
    "Căn cứ", "Điều 1", "Điều 2", "QUYẾT ĐỊNH", "Luật này",
    "Nghị định này", "Thông tư này", "Ban hành kèm theo", "Chánh Văn phòng",
    "Bộ trưởng", "Tổng cục trưởng", "Kính gửi", "Trả lời",
    "Ủy ban nhân dân", "CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM",
)

# Phrases that appear ONLY inside the main body of a paywall/login prompt —
# not in navigation or generic site chrome. Used to detect restricted pages
# WITHOUT being fooled by the nav-bar "Đăng nhập" link that appears on every
# page regardless of content access.
_RESTRICTED_BODY_PHRASES: tuple[str, ...] = (
    "đây là tiện ích dành cho tài khoản",
    "tiêu chuẩn hoặc nâng cao. vui lòng đăng nhập",
    "nâng cao. vui lòng đăng nhập",
    "đăng nhập để xem chi tiết",
    "vui lòng đăng nhập để xem toàn bộ nội dung",
    "tài khoản thành viên",
    "đăng ký tại đây",
    "gói dịch vụ nâng cao",
)

# Phrases to skip when scanning lines for dates (they match date labels but
# are not actual date values)
_DATE_SKIP_PHRASES: tuple[str, ...] = (
    "là ngày, tháng, năm",
    "văn bản được thông qua",
    "ký ban hành",
    "đang cập nhật",
)


def clean_text(text: Any) -> str:
    """Normalise whitespace and strip non-breaking spaces."""
    if not text:
        return ""
    text = str(text).replace("\xa0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def soup_to_text(soup: BeautifulSoup) -> str:
    """Return visible text from a page, stripping script/style nodes."""
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    return clean_text(soup.get_text("\n", strip=True))


def is_invalid_value(value: str) -> bool:
    """Return True when a string represents a missing / placeholder value."""
    if not value:
        return True
    return clean_text(value).strip(" :：-") in _INVALID_SENTINELS


# ---------------------------------------------------------------------------
# Title and meta
# ---------------------------------------------------------------------------

def extract_title(soup: BeautifulSoup) -> str:
    h1 = soup.find("h1")
    if h1:
        title = clean_text(h1.get_text(" ", strip=True))
        if title:
            return title

    for meta_attr, meta_key in [
        ({"property": "og:title"}, "content"),
        ({"name": "title"}, "content"),
    ]:
        tag = soup.find("meta", attrs=meta_attr)
        if tag and tag.get(meta_key):
            return clean_text(tag[meta_key])

    title_tag = soup.find("title")
    if title_tag:
        return clean_text(title_tag.get_text(" ", strip=True))

    return ""


def extract_meta_description(soup: BeautifulSoup) -> str:
    for meta_attr in [
        {"name": "description"},
        {"property": "og:description"},
    ]:
        tag = soup.find("meta", attrs=meta_attr)
        if tag and tag.get("content"):
            return clean_text(tag["content"])
    return ""


# ---------------------------------------------------------------------------
# Date helpers
# ---------------------------------------------------------------------------

# Compiled once; order matters — prefer the unambiguous ISO form first.
_DATE_PATTERNS: list[tuple[re.Pattern, str]] = [
    (re.compile(r"(\d{4})-(\d{1,2})-(\d{1,2})"), "iso"),
    (re.compile(r"(\d{1,2})[/-](\d{1,2})[/-](\d{4})"), "dmy"),
    # Spelled-out Vietnamese: "ngày 03 tháng 8 năm 2020"
    (re.compile(r"ngày\s+(\d{1,2})\s+tháng\s+(\d{1,2})\s+năm\s+(\d{4})", re.IGNORECASE), "vn"),
]


def _parse_date_match(match: re.Match, fmt: str) -> str:
    """Convert a regex match into a YYYY-MM-DD string."""
    g = match.groups()
    if fmt == "iso":
        year, month, day = g
    elif fmt == "dmy":
        day, month, year = g
    else:  # "vn"
        day, month, year = g
    try:
        return f"{int(year):04d}-{int(month):02d}-{int(day):02d}"
    except ValueError:
        return ""


def normalize_date(value: str) -> str:
    """Extract and normalise the first recognisable date in a string."""
    if not value:
        return ""
    value = clean_text(value)
    for pattern, fmt in _DATE_PATTERNS:
        match = pattern.search(value)
        if match:
            result = _parse_date_match(match, fmt)
            if result:
                return result
    return value  # return the raw text rather than silently discarding it


def contains_date(value: str) -> bool:
    if not value:
        return False
    value = clean_text(value)
    return any(p.search(value) for p, _ in _DATE_PATTERNS)


def find_date_after_label(text: str, labels: list[str]) -> str:
    """
    Scan *text* line-by-line for each label and return the first date
    found on the same line or within the next five lines.
    """
    lines = [clean_text(line) for line in text.splitlines() if clean_text(line)]
    skip_lower = {p.lower() for p in _DATE_SKIP_PHRASES}

    for i, line in enumerate(lines):
        line_lower = line.lower()
        for label in labels:
            if label.lower() not in line_lower:
                continue

            # Date on the same line as the label
            if contains_date(line):
                return normalize_date(line)

            # Date on the next few lines
            for j in range(i + 1, min(i + 6, len(lines))):
                candidate = clean_text(lines[j])
                if any(skip in candidate.lower() for skip in skip_lower):
                    continue
                if contains_date(candidate):
                    return normalize_date(candidate)

    return ""


# ---------------------------------------------------------------------------
# Effective-date extraction (metadata-scoped, deliberately narrow)
# ---------------------------------------------------------------------------
#
# Why this is separate from find_date_after_label:
# A Công văn (official letter) usually has NO formal effective date, yet its
# body may mention older dates ("...áp dụng từ ngày 26/11/2014..."). Scanning
# the whole page with broad labels like "Áp dụng" wrongly captured those body
# dates as effective_date. effective_date is therefore extracted ONLY from a
# metadata region (table row / definition list) or from a tight label-adjacent
# text match — never from a broad body scan.

# Strict labels that genuinely denote an effective-date field. Broad labels
# such as "Áp dụng", "Áp dụng từ ngày", or "Thực hiện từ" are intentionally
# excluded because they appear in document bodies referencing other dates.
_EFFECTIVE_DATE_LABELS: tuple[str, ...] = (
    "Ngày có hiệu lực",
    "Có hiệu lực từ",
    "Hiệu lực từ",
)

# When scanning text, these labels mark the start of a *different* metadata
# field. Hitting one means we have left the effective-date region, so the
# lookahead stops rather than wandering into the next field or the body.
_OTHER_METADATA_LABELS: tuple[str, ...] = (
    "số hiệu", "số văn bản", "loại văn bản", "cơ quan ban hành",
    "ngày ban hành", "ngày hết hiệu lực", "hết hiệu lực", "người ký",
    "tình trạng", "lĩnh vực", "số công báo", "ngày đăng công báo",
)


def _extract_metadata_pairs(soup: BeautifulSoup) -> list[tuple[str, str]]:
    """
    Return (label, value) pairs from structured metadata regions only:
    table rows (<tr> with >= 2 cells) and definition lists (<dt>/<dd>).

    The document body is plain prose, not label/value cells, so this
    structurally excludes body dates.
    """
    pairs: list[tuple[str, str]] = []

    # Table rows: first cell = label, second cell = value
    for tr in soup.find_all("tr"):
        cells = tr.find_all(["td", "th"])
        if len(cells) >= 2:
            label = clean_text(cells[0].get_text(" ", strip=True))
            value = clean_text(cells[1].get_text(" ", strip=True))
            if label:
                pairs.append((label, value))

    # Definition lists: <dt> = label, following <dd> = value
    for dt in soup.find_all("dt"):
        label = clean_text(dt.get_text(" ", strip=True))
        dd = dt.find_next_sibling("dd")
        value = clean_text(dd.get_text(" ", strip=True)) if dd else ""
        if label:
            pairs.append((label, value))

    return pairs


def _find_effective_date_in_pairs(pairs: list[tuple[str, str]]) -> str:
    """Return an effective date from structured (label, value) pairs."""
    for label, value in pairs:
        label_lower = label.lower()
        if any(strict.lower() in label_lower for strict in _EFFECTIVE_DATE_LABELS):
            if contains_date(value):
                return normalize_date(value)
    return ""


def _find_date_after_strict_label(
    text: str, labels: tuple[str, ...], max_lookahead: int = 2
) -> str:
    """
    Tight text fallback for pages whose metadata is not in a table/dl.

    Differs from find_date_after_label in two safety-critical ways:
    - Only a short lookahead (default 2 lines), not 5.
    - Stops the lookahead as soon as a *different* metadata label appears,
      so it cannot drift from the metadata block into the body.
    """
    lines = [clean_text(line) for line in text.splitlines() if clean_text(line)]
    skip_lower = {p.lower() for p in _DATE_SKIP_PHRASES}
    label_lowers = [lab.lower() for lab in labels]

    for i, line in enumerate(lines):
        line_lower = line.lower()
        for label_lower in label_lowers:
            if label_lower not in line_lower:
                continue

            # Date on the same line as the label
            if contains_date(line):
                return normalize_date(line)

            # A few adjacent lines only, stopping at the next metadata label
            for j in range(i + 1, min(i + 1 + max_lookahead, len(lines))):
                candidate = lines[j]
                candidate_lower = candidate.lower()

                if any(skip in candidate_lower for skip in skip_lower):
                    continue

                if not contains_date(candidate) and any(
                    other in candidate_lower for other in _OTHER_METADATA_LABELS
                ):
                    break  # reached a different field — stop looking

                if contains_date(candidate):
                    return normalize_date(candidate)

    return ""


def find_effective_date(soup: BeautifulSoup, page_text: str = "") -> str:
    """
    Extract effective_date from metadata only.

    Order of attempts:
    1. Structured metadata pairs (table rows, definition lists).
    2. Tight label-adjacent text match with strict labels.

    ``page_text`` is optional; when omitted it is derived from ``soup`` so
    the function works standalone (e.g. find_effective_date(soup)).

    Returns an empty string when no reliable metadata effective date exists.
    """
    from_pairs = _find_effective_date_in_pairs(_extract_metadata_pairs(soup))
    if from_pairs:
        return from_pairs

    if not page_text:
        page_text = soup.get_text("\n", strip=True)

    return _find_date_after_strict_label(page_text, _EFFECTIVE_DATE_LABELS)


def _iso_or_none(value: str) -> date | None:
    """Parse a strict YYYY-MM-DD string into a date, else None."""
    if not value:
        return None
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", value.strip())
    if not m:
        return None
    try:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def is_cong_van(title: str, legal_doc_type: str) -> bool:
    """True if the document looks like a Công văn (by title or doc type)."""
    haystack = f"{title} {legal_doc_type}".lower()
    return "công văn" in haystack


# ---------------------------------------------------------------------------
# Generic label-value extraction
# ---------------------------------------------------------------------------

def find_value_after_label(text: str, labels: list[str]) -> str:
    """
    Scan *text* line-by-line and return the value that follows a label.

    Three strategies per label, in order:
      1. "Label: value" on the same line (colon or Vietnamese colon separator).
      2. "Label value" on the same line (space separator, no colon).
      3. Label alone on one line → value on the next 1–3 lines.
    """
    lines = [clean_text(line) for line in text.splitlines() if clean_text(line)]

    for i, line in enumerate(lines):
        for label in labels:
            label_lower = label.lower()
            line_lower = line.lower()

            # Strategy 1 — "Label: value"
            pattern = rf"^{re.escape(label)}\s*[:：-]\s*(.+)$"
            m = re.search(pattern, line, re.IGNORECASE)
            if m:
                value = clean_text(m.group(1))
                if not is_invalid_value(value):
                    return value

            # Strategy 2 — "Label value" (no separator)
            pattern2 = rf"^{re.escape(label)}\s+(.+)$"
            m2 = re.search(pattern2, line, re.IGNORECASE)
            if m2:
                value = clean_text(m2.group(1))
                if not is_invalid_value(value):
                    return value

            # Strategy 3 — label fills the whole line, value is next
            if line_lower.strip(" :：-") == label_lower.strip(" :：-"):
                for j in range(i + 1, min(i + 4, len(lines))):
                    candidate = clean_text(lines[j])
                    if not is_invalid_value(candidate):
                        return candidate

    return ""


# ---------------------------------------------------------------------------
# Document-number inference from URL / title
# ---------------------------------------------------------------------------

# Patterns ordered from most-specific to least-specific
_DOC_NUMBER_PATTERNS: list[re.Pattern] = [
    re.compile(r"(Nghị định\s+\d+/\d{4}/[A-ZĐ\-]+)", re.IGNORECASE),
    re.compile(r"(Thông tư\s+\d+/\d{4}/[A-ZĐ\-]+)", re.IGNORECASE),
    re.compile(r"(Quyết định\s+\d+/[A-ZĐ\-]+)", re.IGNORECASE),
    re.compile(r"(Luật\s+số\s+\d+/\d{4}/[A-ZĐ\-]+)", re.IGNORECASE),
    re.compile(r"(\d+/\d{4}/[A-ZĐ\-]+)"),
    re.compile(r"(\d+/[A-ZĐ\-]+)"),
]

# LuatVietnam URL slug pattern: numeric-id at the end of the path segment
# e.g. .../quyet-dinh-892-qd-ttg-2026-...-435177-d1.html → 892/QĐ-TTg/2026
_URL_SLUG_PATTERN = re.compile(
    r"/(?:[a-z0-9-]+-)?(\d+)-([a-z0-9]+(?:-[a-z0-9]+)*)-(\d{4})-[^/]+-\d+-d\d+\.html$",
    re.IGNORECASE,
)


def infer_document_number_from_title(title: str) -> str:
    if not title:
        return ""
    for pattern in _DOC_NUMBER_PATTERNS:
        m = pattern.search(title)
        if m:
            return clean_text(m.group(1))
    return ""


# ---------------------------------------------------------------------------
# Attachments
# ---------------------------------------------------------------------------

_ATTACHMENT_EXTENSIONS: tuple[str, ...] = (".pdf", ".doc", ".docx")


def extract_attachments(soup: BeautifulSoup) -> list[dict[str, str]]:
    attachments = []
    seen_hrefs: set[str] = set()
    for a in soup.find_all("a", href=True):
        href: str = a["href"]
        if href in seen_hrefs:
            continue
        if any(href.lower().endswith(ext) for ext in _ATTACHMENT_EXTENSIONS):
            seen_hrefs.add(href)
            attachments.append({
                "title": clean_text(a.get_text(" ", strip=True)),
                "url": href,
            })
    return attachments


# ---------------------------------------------------------------------------
# Content area extraction
# ---------------------------------------------------------------------------

_CONTENT_SELECTORS: tuple[str, ...] = (
    "article",
    ".content",
    ".content-detail",
    ".detail-content",
    ".entry-content",
    ".article-content",
    ".news-content",
    "#content",
)

_MIN_CONTENT_LENGTH = 300
_MIN_CONTENT_LENGTH_DIV = 500


def _remove_boilerplate_lines(text: str) -> str:
    """Strip UI-chrome lines that leak into content extraction."""
    if not text:
        return ""
    keywords_lower = [kw.lower() for kw in _BOILERPLATE_KEYWORDS]
    cleaned: list[str] = []
    for line in text.splitlines():
        line = clean_text(line)
        if not line:
            continue
        line_lower = line.lower()
        if any(kw in line_lower for kw in keywords_lower):
            continue
        cleaned.append(line)
    return clean_text("\n".join(cleaned))


def extract_main_content(soup: BeautifulSoup) -> str:
    """
    Return the longest candidate content block found via CSS selectors,
    falling back to the longest <div>.  Boilerplate lines are stripped
    from the winner.
    """
    candidates: list[str] = []

    for selector in _CONTENT_SELECTORS:
        for element in soup.select(selector):
            text = clean_text(element.get_text("\n", strip=True))
            if len(text) > _MIN_CONTENT_LENGTH:
                candidates.append(text)

    if candidates:
        return _remove_boilerplate_lines(max(candidates, key=len))

    div_texts: list[str] = []
    for div in soup.find_all("div"):
        text = clean_text(div.get_text("\n", strip=True))
        if len(text) > _MIN_CONTENT_LENGTH_DIV:
            div_texts.append(text)

    if div_texts:
        return _remove_boilerplate_lines(max(div_texts, key=len))

    return ""


# ---------------------------------------------------------------------------
# Content-access classification
# ---------------------------------------------------------------------------

def _detect_restricted_content(text: str) -> bool:
    """
    Detect paywall / login prompts using only phrases that appear inside
    the *body* of the restriction notice, NOT in navigation chrome.

    The key distinction from the previous implementation: the site-wide
    navigation always contains "Đăng nhập" and "tài khoản", so those
    surface-level keywords must NOT be used alone.  We require the
    longer, body-specific phrases below.
    """
    text_lower = text.lower()
    return any(phrase in text_lower for phrase in _RESTRICTED_BODY_PHRASES)


def _has_legal_content_markers(text: str) -> bool:
    text_lower = text.lower()
    return any(marker.lower() in text_lower for marker in _LEGAL_CONTENT_MARKERS)


def classify_content_status(page_text: str, content_text: str) -> str:
    """
    Four possible statuses:

    - ``public``                  Full document body is visible.
    - ``restricted_or_summary_only``  Login/paywall wall detected and no
                                  legal-body content found.
    - ``public_or_metadata``      Content exists but is shorter than
                                  expected and shows no clear legal markers;
                                  likely a summary page or a very short decree.
    - ``missing``                 No content text at all.

    Thresholds
    ----------
    800 chars for ``public`` (a short decree can be ~600 chars after
    boilerplate removal, but 800 gives a comfortable margin without
    misclassifying genuine summaries).
    """
    restricted_on_page = _detect_restricted_content(page_text)
    has_legal_markers = _has_legal_content_markers(content_text)

    # Check for restriction first — a paywall page may produce no extractable
    # content at all, so we cannot rely on content_text being non-empty.
    if restricted_on_page and not has_legal_markers:
        return "restricted_or_summary_only"

    if not content_text:
        return "missing"

    if len(content_text) >= 800 and has_legal_markers:
        return "public"

    if len(content_text) < _MIN_CONTENT_LENGTH:
        return "missing"

    return "public_or_metadata"


# ---------------------------------------------------------------------------
# Missing-field detection
# ---------------------------------------------------------------------------

def detect_missing_fields(item: dict[str, Any], required_fields: list[str]) -> list[str]:
    missing: list[str] = []
    for field in required_fields:
        value = item.get(field)
        if value is None:
            missing.append(field)
        elif isinstance(value, str) and not value.strip():
            missing.append(field)
        elif isinstance(value, list) and len(value) == 0 and field in ("attachments",):
            # lists are allowed to be empty for optional fields; only flag
            # if we explicitly required a non-empty list (none currently)
            pass
    return missing


# ---------------------------------------------------------------------------
# Top-level parser
# ---------------------------------------------------------------------------

#: Required fields for each document category
_REQUIRED_FIELDS_RESTRICTED = ["source_url", "title"]
_REQUIRED_FIELDS_DRAFT = ["source_url", "title", "content_text"]
_REQUIRED_FIELDS_FULL = [
    "source_url", "title", "document_number", "issued_date", "content_text",
]


def parse_legal_document(html_text: str, source_url: str) -> dict[str, Any]:
    """
    Parse a LuatVietnam.vn legal-document detail page.

    Returns a dict matching the legal_document schema (see
    legal_document_schema.json).  The ``parse_status`` field summarises
    the result:

    - ``success``     All required fields are present.
    - ``partial``     Some required fields are missing.
    - ``restricted``  Page is behind a paywall/login wall.
    - ``fetch_failed`` (set by the caller, not here).
    """
    soup = BeautifulSoup(html_text, "html.parser")
    page_text = soup_to_text(soup)

    title = extract_title(soup)
    summary = extract_meta_description(soup)

    raw_content_text = extract_main_content(soup)
    content_access_status = classify_content_status(page_text, raw_content_text)

    if content_access_status == "restricted_or_summary_only":
        public_preview_text = raw_content_text
        content_text = ""
    else:
        public_preview_text = ""
        content_text = raw_content_text

    # Document number: try metadata first, then infer from title
    document_number = find_value_after_label(page_text, ["Số hiệu", "Số văn bản"])
    if not document_number:
        document_number = infer_document_number_from_title(title)

    is_draft = title.lower().startswith("dự thảo")

    legal_doc_type = find_value_after_label(page_text, ["Loại văn bản", "Loại Văn bản"])

    issued_date = find_date_after_label(page_text, ["Ngày ban hành"])

    # effective_date is extracted from metadata only (see find_effective_date).
    effective_date = find_effective_date(soup, page_text)

    # Defensive rule: a Công văn should never have effective_date earlier than
    # issued_date. Such a value almost always comes from a date mentioned in
    # the body rather than a real effective-date field, so clear it.
    if effective_date and issued_date and is_cong_van(title, legal_doc_type):
        eff = _iso_or_none(effective_date)
        iss = _iso_or_none(issued_date)
        if eff and iss and eff < iss:
            logger.info(
                "Clearing invalid effective_date %s (< issued_date %s) for "
                "Công văn: %s",
                effective_date, issued_date, source_url,
            )
            effective_date = ""

    item: dict[str, Any] = {
        "source": "luatvietnam.vn",
        "source_url": source_url,
        "document_type": "legal_document",
        "title": title,
        "document_number": document_number,
        "legal_doc_type": legal_doc_type,
        "issuing_authority": find_value_after_label(page_text, ["Cơ quan ban hành"]),
        "issued_date": issued_date,
        "effective_date": effective_date,
        "expired_date": find_date_after_label(
            page_text, ["Ngày hết hiệu lực", "Hết hiệu lực từ"]
        ),
        "status": find_value_after_label(
            page_text, ["Tình trạng hiệu lực", "Hiệu lực", "Tình trạng"]
        ),
        "signer": find_value_after_label(page_text, ["Người ký"]),
        "field": find_value_after_label(page_text, ["Lĩnh vực"]),
        "summary": summary,
        "content_text": content_text,
        "content_markdown": content_text,   # populated by a markdown converter in future
        "public_preview_text": public_preview_text,
        "content_access_status": content_access_status,
        "is_draft": is_draft,
        "attachments": extract_attachments(soup),
        "related_documents": [],
        "crawled_at": datetime.now().isoformat(timespec="seconds"),
    }

    # Choose required-field set based on document category
    if content_access_status == "restricted_or_summary_only":
        required_fields = _REQUIRED_FIELDS_RESTRICTED
    elif is_draft:
        required_fields = _REQUIRED_FIELDS_DRAFT
    else:
        required_fields = _REQUIRED_FIELDS_FULL

    missing_fields = detect_missing_fields(item, required_fields)
    item["missing_fields"] = missing_fields

    if content_access_status == "restricted_or_summary_only":
        item["parse_status"] = "restricted"
    else:
        item["parse_status"] = "success" if not missing_fields else "partial"

    if missing_fields:
        logger.debug("Missing fields %s for %s", missing_fields, source_url)

    return item