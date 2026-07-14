from __future__ import annotations

import re
from datetime import datetime
from typing import Any

from bs4 import BeautifulSoup


def clean_text(text: str | None) -> str:
    if not text:
        return ""
    return re.sub(r"\s+", " ", text).strip()


def meta(soup: BeautifulSoup, name: str) -> str:
    tag = soup.find("meta", attrs={"name": name}) or soup.find("meta", attrs={"property": name})
    return clean_text(tag.get("content")) if tag and tag.get("content") else ""


def first_text(soup: BeautifulSoup, selectors: list[str]) -> str:
    for selector in selectors:
        tag = soup.select_one(selector)
        text = clean_text(tag.get_text(" ", strip=True)) if tag else ""
        if text:
            return text
    return ""


def extract_date(text: str) -> str:
    text = clean_text(text)
    m = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})(?:\s+(\d{1,2}):(\d{2}))?", text)
    if not m:
        return ""
    day, month, year, hour, minute = m.groups()
    if hour and minute:
        return datetime(int(year), int(month), int(day), int(hour), int(minute)).isoformat(timespec="minutes")
    return datetime(int(year), int(month), int(day)).date().isoformat()


def parse_legal_news(html: str, source_url: str) -> dict[str, Any]:
    soup = BeautifulSoup(html, "html.parser")

    for tag in soup(["script", "style", "noscript", "svg", "iframe"]):
        tag.decompose()

    title = first_text(soup, ["h1", ".title", ".article-title", ".detail-title", ".news-title"])
    if not title:
        title = meta(soup, "og:title") or (clean_text(soup.title.get_text()) if soup.title else "")

    summary = first_text(soup, [".sapo", ".summary", ".article-summary", ".detail-summary", "h2"])
    if not summary:
        summary = meta(soup, "description") or meta(soup, "og:description")

    author = first_text(soup, [".author", ".article-author", ".detail-author", "[class*=author]"])
    author = re.sub(r"^(Tác giả|Theo)\s*[:：-]?\s*", "", author, flags=re.I).strip()

    date_text = first_text(soup, [".date", ".time", ".article-date", ".detail-date", "[class*=date]", "[class*=time]"])
    published_date = meta(soup, "article:published_time") or extract_date(date_text or soup.get_text(" ", strip=True))

    category = first_text(soup, [".breadcrumb", ".breadcrumbs", "[class*=breadcrumb]"])

    content_candidates = []
    for selector in [
        ".article-content",
        ".detail-content",
        ".news-content",
        ".content-detail",
        ".entry-content",
        "[class*=article-content]",
        "[class*=detail-content]",
    ]:
        for tag in soup.select(selector):
            text = clean_text(tag.get_text(" ", strip=True))
            if len(text) > 300:
                content_candidates.append(text)

    content_text = max(content_candidates, key=len) if content_candidates else clean_text(soup.body.get_text(" ", strip=True) if soup.body else soup.get_text(" ", strip=True))

    parse_status = "success" if title and len(content_text) > 300 else "partial"

    return {
        "source_name": "LuatVietnam",
        "source_type": "legal_news",
        "source_url": source_url,
        "title": title,
        "summary": summary,
        "content_text": content_text,
        "public_preview_text": "",
        "field": category,
        "category": category,
        "published_date": published_date,
        "crawl_time": datetime.now().isoformat(timespec="seconds"),
        "parse_status": parse_status,
        "content_access_status": "public" if parse_status == "success" else "unknown_or_partial",
        "metadata": {
            "author": author,
            "news_category": category,
        },
        "quality": {
            "content_length": len(content_text),
            "has_title": bool(title),
            "has_summary": bool(summary),
            "has_published_date": bool(published_date),
            "has_author": bool(author),
        },
    }
