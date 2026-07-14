"""
processors/normalizer.py — Value normalisation for parsed legal document fields.

All functions are pure and can be tested without file I/O.

Main entry point: ``normalize_item(item: dict) -> dict``

Added fields
------------
``status_normalized``   Simplified legal status: active | expired |
                        not_yet_effective | amended | corrected | unknown
``field_normalized``    Lowercase, whitespace-collapsed version of ``field``.
``date_order_valid``    False when ``effective_date < issued_date``; True
                        otherwise (including when either date is missing).
"""

import re
import unicodedata
from datetime import date
from typing import Any

# ---------------------------------------------------------------------------
# Null-like value normalisation
# ---------------------------------------------------------------------------

_NULL_VALUES: frozenset[str] = frozenset({
    "", "nan", "none", "null", "n/a", "na", "-", "--", "—", "...",
    "đang cập nhật", "chưa xác định",
})


def normalize_empty(value: Any) -> str:
    """Return empty string for any null-like value; otherwise str(value)."""
    if value is None:
        return ""
    text = str(value).strip()
    if text.lower() in _NULL_VALUES:
        return ""
    return text


# ---------------------------------------------------------------------------
# Date normalisation
# ---------------------------------------------------------------------------

# Ordered: try the most specific patterns first.
_DATE_PATTERNS: list[tuple[re.Pattern, str]] = [
    # ISO: 2026-05-20
    (re.compile(r"(\d{4})-(\d{1,2})-(\d{1,2})"), "ymd"),
    # DMY with slash or dash: 20/05/2026 or 20-05-2026
    (re.compile(r"(\d{1,2})[/\-](\d{1,2})[/\-](\d{4})"), "dmy"),
    # Vietnamese spelled-out: ngày 03 tháng 8 năm 2020
    (re.compile(
        r"ngày\s+(\d{1,2})\s+tháng\s+(\d{1,2})\s+năm\s+(\d{4})",
        re.IGNORECASE,
    ), "dmy_vn"),
]


def normalize_date(value: Any) -> str:
    """
    Return a ``YYYY-MM-DD`` string or empty string if no date is found.

    Supports:
    - ``YYYY-MM-DD``
    - ``dd/mm/yyyy`` and ``dd-mm-yyyy``
    - Vietnamese ``ngày DD tháng MM năm YYYY``
    """
    text = normalize_empty(value)
    if not text:
        return ""

    for pattern, fmt in _DATE_PATTERNS:
        m = pattern.search(text)
        if not m:
            continue
        g = m.groups()
        try:
            if fmt == "ymd":
                year, month, day = int(g[0]), int(g[1]), int(g[2])
            else:                         # dmy or dmy_vn
                day, month, year = int(g[0]), int(g[1]), int(g[2])
            # Validate by constructing a real date object
            date(year, month, day)
            return f"{year:04d}-{month:02d}-{day:02d}"
        except ValueError:
            continue   # invalid calendar date — try next pattern

    return text   # return raw text rather than silently discarding it


def _parse_iso_date(value: str) -> date | None:
    """Parse a ``YYYY-MM-DD`` string into a ``date`` object, or None."""
    if not value:
        return None
    try:
        parts = value.split("-")
        if len(parts) != 3:
            return None
        return date(int(parts[0]), int(parts[1]), int(parts[2]))
    except (ValueError, IndexError):
        return None


# ---------------------------------------------------------------------------
# Document-number normalisation
# ---------------------------------------------------------------------------

def normalize_document_number(value: Any) -> str:
    """Strip extra whitespace and normalise slashes in document numbers."""
    text = normalize_empty(value)
    if not text:
        return ""
    # Collapse whitespace around slashes: "892 / QĐ-TTg" → "892/QĐ-TTg"
    text = re.sub(r"\s*/\s*", "/", text)
    # Collapse internal whitespace runs
    text = re.sub(r"[ \t]+", " ", text)
    return text.strip()


# ---------------------------------------------------------------------------
# Legal-status normalisation
# ---------------------------------------------------------------------------

# Mapping from Vietnamese status keywords → normalised value.
# Checked in order; first match wins.
_STATUS_MAP: list[tuple[tuple[str, ...], str]] = [
    (("hết hiệu lực", "hết hiệu lực toàn bộ", "không còn hiệu lực"), "expired"),
    (("chưa có hiệu lực", "chưa có hiệu lực pháp lý", "chưa áp dụng"), "not_yet_effective"),
    (("còn hiệu lực", "đang có hiệu lực", "hiệu lực"), "active"),
    (("sửa đổi", "bổ sung", "được sửa đổi"), "amended"),
    (("đính chính",), "corrected"),
]


def normalize_status(value: Any) -> str:
    """
    Map a Vietnamese legal-status string to one of:
    ``active`` | ``expired`` | ``not_yet_effective`` | ``amended`` |
    ``corrected`` | ``unknown``
    """
    text = normalize_empty(value)
    if not text:
        return "unknown"

    lower = text.lower()
    for keywords, normalized in _STATUS_MAP:
        if any(kw in lower for kw in keywords):
            return normalized

    return "unknown"


# ---------------------------------------------------------------------------
# Field (legal domain) normalisation
# ---------------------------------------------------------------------------

def _remove_vietnamese_diacritics(text: str) -> str:
    """Return ASCII-folded version of a Vietnamese string for comparison."""
    return "".join(
        c for c in unicodedata.normalize("NFD", text)
        if unicodedata.category(c) != "Mn"
    )


def normalize_field(value: Any) -> str:
    """
    Return a clean, lowercase, whitespace-normalised version of the legal
    field/domain string.  Diacritics and case are preserved because the
    downstream consumer is Vietnamese-language aware; only whitespace and
    punctuation are normalised.
    """
    text = normalize_empty(value)
    if not text:
        return ""
    # Collapse whitespace
    text = re.sub(r"[ \t]+", " ", text)
    # Remove trailing punctuation
    text = text.strip(" ,;.:")
    return text.lower()


# ---------------------------------------------------------------------------
# Date-order validation
# ---------------------------------------------------------------------------

def check_date_order(issued_date: str, effective_date: str) -> bool:
    """
    Return False if ``effective_date`` is strictly before ``issued_date``.
    Return True when either date is missing or the order is valid.

    A decree can be effective on the same day it is issued, so
    ``effective_date == issued_date`` is valid.
    """
    issued = _parse_iso_date(issued_date)
    effective = _parse_iso_date(effective_date)

    if issued is None or effective is None:
        return True   # cannot validate — treat as valid

    return effective >= issued


# ---------------------------------------------------------------------------
# Item-level normaliser
# ---------------------------------------------------------------------------

def normalize_item(item: dict) -> dict:
    """
    Return a new dict with all fields normalised.
    The original dict is not mutated.

    Normalisation steps
    -------------------
    1. All string fields: null-like → empty string.
    2. Date fields: parsed into ``YYYY-MM-DD``.
    3. ``document_number``: whitespace and slash normalisation.
    4. ``status_normalized``: simplified legal status.
    5. ``field_normalized``: lowercase clean text.
    6. ``date_order_valid``: False if effective_date < issued_date.
    """
    result = dict(item)

    # 1. Null normalisation for all string fields
    string_fields = (
        "source", "source_url", "document_type", "title", "document_number",
        "legal_doc_type", "issuing_authority", "issued_date", "effective_date",
        "expired_date", "status", "signer", "field", "summary",
        "content_text", "content_markdown", "public_preview_text",
        "content_access_status", "parse_status",
    )
    for f in string_fields:
        result[f] = normalize_empty(result.get(f, ""))

    # 2. Date normalisation
    for date_field in ("issued_date", "effective_date", "expired_date"):
        result[date_field] = normalize_date(result[date_field])

    # 3. Document number
    result["document_number"] = normalize_document_number(result["document_number"])

    # 4–5. Derived normalised fields
    result["status_normalized"] = normalize_status(result["status"])
    result["field_normalized"] = normalize_field(result["field"])

    # 6. Date order check
    result["date_order_valid"] = check_date_order(
        result["issued_date"], result["effective_date"]
    )

    return result