from __future__ import annotations

import re
from dataclasses import dataclass


STRONG_BLOCK_PATTERNS = [
    "Thông báo tạm chặn chức năng xem và tải dữ liệu văn bản",
    "hoạt động truy cập/tải dữ liệu bất thường",
    "vượt giới hạn cho phép",
    "Chức năng xem và tải dữ liệu văn bản tạm thời bị chặn",
    "tạm thời bị chặn để xác minh",
]

WEAK_PATTERNS = [
    "Quy ước sử dụng",
]


@dataclass
class HtmlAccessStatus:
    status: str
    matched_patterns: list[str]

    @property
    def is_blocked(self) -> bool:
        return self.status == "blocked_or_restricted"


def clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def detect_html_access_status(html: str) -> HtmlAccessStatus:
    text = clean_text(html)
    lower = text.lower()

    strong_matches = [p for p in STRONG_BLOCK_PATTERNS if p.lower() in lower]
    weak_matches = [p for p in WEAK_PATTERNS if p.lower() in lower]

    if strong_matches:
        return HtmlAccessStatus(
            status="blocked_or_restricted",
            matched_patterns=strong_matches + weak_matches,
        )

    return HtmlAccessStatus(
        status="unknown_or_public",
        matched_patterns=[],
    )
