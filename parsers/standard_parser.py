from __future__ import annotations

import re
from datetime import datetime
from typing import Any

from bs4 import BeautifulSoup


def clean_text(text: str | None) -> str:
    if not text:
        return ""
    return re.sub(r"\s+", " ", text).strip()


def first_text(soup: BeautifulSoup, selectors: list[str]) -> str:
    for selector in selectors:
        tag = soup.select_one(selector)
        text = clean_text(tag.get_text(" ", strip=True)) if tag else ""
        if text:
            return text
    return ""


def meta(soup: BeautifulSoup, name: str) -> str:
    tag = soup.find("meta", attrs={"name": name}) or soup.find("meta", attrs={"property": name})
    if tag and tag.get("content"):
        return clean_text(tag.get("content"))
    return ""


def extract_date(text: str) -> str:
    text = clean_text(text)
    m = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})", text)
    if not m:
        return ""
    day, month, year = m.groups()
    return datetime(int(year), int(month), int(day)).date().isoformat()


def extract_standard_number(title: str, body_text: str) -> str:
    combined = f"{title} {body_text}"

    patterns = [
        r"\bTCVN\s*[\d:/.-]+(?:\s*[-:]\s*\d{4})?\b",
        r"\bQCVN\s*[\d:/.-]+(?:\s*[-:]\s*\d{4})?\b",
        r"\bISO\s*[\d:/.-]+(?:\s*:\s*\d{4})?\b",
    ]

    for pattern in patterns:
        m = re.search(pattern, combined, flags=re.I)
        if m:
            return clean_text(m.group(0))

    return ""


def find_near_label(text: str, labels: list[str]) -> str:
    text = clean_text(text)

    for label in labels:
        pattern = rf"{re.escape(label)}\s*[:：]?\s*(.{0,120})"
        m = re.search(pattern, text, flags=re.I)
        if m:
            return clean_text(m.group(1))

    return ""


def parse_standard(html: str, source_url: str) -> dict[str, Any]:
    soup = BeautifulSoup(html, "html.parser")

    for tag in soup(["script", "style", "noscript", "svg", "iframe"]):
        tag.decompose()

    title = first_text(soup, ["h1", ".title", ".detail-title", ".article-title"])
    if not title:
        title = meta(soup, "og:title")
    if not title and soup.title:
        title = clean_text(soup.title.get_text())

    summary = first_text(soup, [".sapo", ".summary", ".description", "h2"])
    if not summary:
        summary = meta(soup, "description") or meta(soup, "og:description")

    page_text = clean_text(soup.get_text(" ", strip=True))

    content_candidates = []
    for selector in [
        ".detail-content",
        ".article-content",
        ".content-detail",
        ".entry-content",
        "[class*=detail-content]",
        "[class*=article-content]",
        "[class*=content]",
    ]:
        for tag in soup.select(selector):
            text = clean_text(tag.get_text(" ", strip=True))
            if len(text) > 300:
                content_candidates.append(text)

    content_text = max(content_candidates, key=len) if content_candidates else page_text

    standard_number = extract_standard_number(title, page_text)

    issued_raw = find_near_label(page_text, ["Ngày ban hành", "Ngày công bố", "Ban hành"])
    effective_raw = find_near_label(page_text, ["Ngày hiệu lực", "Có hiệu lực", "Hiệu lực"])
    field_raw = find_near_label(page_text, ["Lĩnh vực", "Chủ đề", "Ngành"])

    issued_date = extract_date(issued_raw)
    effective_date = extract_date(effective_raw)

    parse_status = "success" if title and len(content_text) > 300 else "partial"

    return {
        "source_name": "LuatVietnam",
        "source_type": "standard",
        "source_url": source_url,
        "title": title,
        "summary": summary,
        "content_text": content_text,
        "public_preview_text": "",
        "standard_number": standard_number,
        "issued_date": issued_date,
        "effective_date": effective_date,
        "field": field_raw,
        "category": "Tiêu chuẩn Việt Nam",
        "crawl_time": datetime.now().isoformat(timespec="seconds"),
        "parse_status": parse_status,
        "content_access_status": "public" if parse_status == "success" else "unknown_or_partial",
        "metadata": {
            "standard_number": standard_number,
            "issued_date_raw": issued_raw,
            "effective_date_raw": effective_raw,
            "field_raw": field_raw,
        },
        "quality": {
            "content_length": len(content_text),
            "has_title": bool(title),
            "has_standard_number": bool(standard_number),
            "has_issued_date": bool(issued_date),
            "has_effective_date": bool(effective_date),
            "has_field": bool(field_raw),
        },
    }
