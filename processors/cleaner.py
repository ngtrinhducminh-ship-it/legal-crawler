"""
processors/cleaner.py — Text cleaning for parsed legal document fields.

All functions are pure (input → output, no side effects) and can be tested
without any file I/O.

Main entry point: ``clean_item(item: dict) -> dict``
"""

import re
from typing import Any

# ---------------------------------------------------------------------------
# Boilerplate phrases that sometimes leak into content blocks
# ---------------------------------------------------------------------------

_BOILERPLATE_KEYWORDS: tuple[str, ...] = (
    "Tổng quan",
    "VB gốc",
    "Tiếng Anh",
    "VB liên quan",
    "Lược đồ",
    "Tính năng này",
    "Tải về",
    "Lưu",
    "Theo dõi VB",
    "Ghi chú",
    "Báo lỗi",
    "Gửi liên kết tới Email",
    "Chia sẻ:",
    "Đây là tiện ích dành cho tài khoản",
    "Tiêu chuẩn",
    "Nâng cao",
    "Vui lòng",
    "Đăng nhập",
    "Đăng ký",
    "tài khoản để xem chi tiết",
    "tài khoản thành viên",
    "Nếu chưa có tài",
    "để xem chi tiết",
    "tại đây",
)

_BOILERPLATE_LOWER: tuple[str, ...] = tuple(k.lower() for k in _BOILERPLATE_KEYWORDS)


# ---------------------------------------------------------------------------
# Low-level text helpers
# ---------------------------------------------------------------------------

def normalize_whitespace(text: str) -> str:
    """Collapse runs of spaces/tabs; normalise non-breaking spaces."""
    if not text:
        return ""
    text = text.replace("\xa0", " ")          # non-breaking space
    text = text.replace("\u200b", "")         # zero-width space
    text = re.sub(r"[ \t]+", " ", text)       # collapse horizontal whitespace
    return text


def normalize_newlines(text: str) -> str:
    """Replace Windows line endings and collapse 3+ blank lines into 2."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text


def remove_boilerplate_lines(text: str) -> str:
    """
    Drop lines that contain any known UI-chrome / boilerplate keyword.
    Operates line-by-line so surrounding real content is preserved.
    """
    if not text:
        return ""
    cleaned: list[str] = []
    for line in text.splitlines():
        line_stripped = line.strip()
        line_lower = line_stripped.lower()
        if any(kw in line_lower for kw in _BOILERPLATE_LOWER):
            continue
        cleaned.append(line)
    return "\n".join(cleaned)


def remove_duplicate_lines(text: str) -> str:
    """
    Remove *consecutive* duplicate lines (e.g. repeated headers or dividers).
    Non-consecutive duplicates are kept because legal text can legitimately
    repeat phrases such as "Điều 1" across sections.
    """
    if not text:
        return ""
    lines = text.splitlines()
    deduped: list[str] = []
    prev = object()          # sentinel — never equal to a real string
    for line in lines:
        if line != prev:
            deduped.append(line)
        prev = line
    return "\n".join(deduped)


def clean_text_field(text: Any) -> str:
    """
    Full cleaning pipeline for a single text field:
      1. Cast to str and guard empty/null-like values.
      2. Normalise whitespace.
      3. Normalise newlines.
      4. Strip boilerplate lines.
      5. Remove consecutive duplicate lines.
      6. Strip leading/trailing whitespace.
    """
    if text is None:
        return ""
    text = str(text).strip()
    if text.lower() in {"", "nan", "none", "null", "n/a"}:
        return ""

    text = normalize_whitespace(text)
    text = normalize_newlines(text)
    text = remove_boilerplate_lines(text)
    text = remove_duplicate_lines(text)
    return text.strip()


def clean_single_line_field(text: Any) -> str:
    """
    Lighter cleaning for short metadata fields (title, signer, etc.) that
    should never contain newlines.
    """
    if text is None:
        return ""
    text = str(text).strip()
    if text.lower() in {"", "nan", "none", "null", "n/a"}:
        return ""
    text = normalize_whitespace(text)
    # Collapse any accidental newlines into a single space
    text = re.sub(r"\s*\n\s*", " ", text)
    return text.strip()


# ---------------------------------------------------------------------------
# Item-level cleaner
# ---------------------------------------------------------------------------

# Fields cleaned with the full multi-line pipeline
_MULTILINE_FIELDS: tuple[str, ...] = (
    "content_text",
    "content_markdown",
    "public_preview_text",
    "summary",
)

# Fields cleaned with the single-line pipeline
_SINGLELINE_FIELDS: tuple[str, ...] = (
    "title",
    "document_number",
    "legal_doc_type",
    "issuing_authority",
    "status",
    "signer",
    "field",
)


def clean_item(item: dict) -> dict:
    """
    Return a new dict with all text fields cleaned.
    The original dict is not mutated.
    """
    result = dict(item)   # shallow copy — nested lists/dicts are shared but not mutated

    for field in _MULTILINE_FIELDS:
        result[field] = clean_text_field(result.get(field, ""))

    for field in _SINGLELINE_FIELDS:
        result[field] = clean_single_line_field(result.get(field, ""))

    return result