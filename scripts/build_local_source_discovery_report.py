"""
Classify links extracted from a local LuatVietnam homepage HTML sample.

Input:
  data/local_html_outputs/archive_reader_sample_links.csv

Outputs:
  data/local_html_outputs/local_source_discovery_links.csv
  reports/local_source_discovery_summary.csv

No web requests are made.
"""

from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import urlparse

import pandas as pd


INPUT_CSV = Path("data/local_html_outputs/archive_reader_sample_links.csv")
OUTPUT_LINKS_CSV = Path("data/local_html_outputs/local_source_discovery_links.csv")
OUTPUT_SUMMARY_CSV = Path("reports/local_source_discovery_summary.csv")


def clean_text(value: object) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def classify_source_type(text: str, href: str) -> str:
    combined = f"{text} {href}".lower()

    if any(k in combined for k in [
        "tieu-chuan-viet-nam",
        "tiêu chuẩn việt nam",
        "tieu-chuan",
        "tiêu chuẩn",
    ]):
        return "standard"

    if any(k in combined for k in [
        "quy-chuan-viet-nam",
        "quy chuẩn việt nam",
        "quy-chuan",
        "quy chuẩn",
    ]):
        return "technical_regulation"

    if any(k in combined for k in [
        "tin-phap-luat",
        "tin pháp luật",
        "tin-van-ban-moi",
        "tin văn bản mới",
        "article.html",
    ]):
        return "legal_news"

    if any(k in combined for k in [
        "luat-su-tu-van",
        "luật sư tư vấn",
        "dat-cau-hoi-tu-van",
        "đặt câu hỏi tư vấn",
        "hoi-dap",
        "hỏi đáp",
    ]):
        return "legal_consulting_or_qna"

    if any(k in combined for k in [
        "van-ban-moi",
        "văn bản mới",
        "van-ban-luat-viet-nam",
        "văn bản luật việt nam",
        "van-ban-uy-ban-nhan-dan",
        "văn bản ubnd",
        "cong-van",
        "công văn",
        "van-ban-hop-nhat",
        "văn bản hợp nhất",
        "du-thao",
        "dự thảo",
        "/van-ban/",
        "-d1",
    ]):
        return "legal_document"

    return "other"


def classify_link_role(href: str) -> str:
    path = urlparse(href).path.lower()

    if path.endswith(".html") and re.search(r"-\d+", path):
        return "detail_or_article_page"

    if path.endswith(".html"):
        return "listing_or_static_page"

    if path.endswith("/"):
        return "category_or_homepage"

    return "other"


def main() -> None:
    if not INPUT_CSV.exists():
        raise SystemExit(f"Input not found: {INPUT_CSV}")

    df = pd.read_csv(INPUT_CSV, encoding="utf-8-sig")
    df["text"] = df["text"].apply(clean_text)
    df["href"] = df["href"].apply(clean_text)

    df = df[df["href"] != ""].copy()
    df = df.drop_duplicates("href").copy()

    df["source_type_guess"] = df.apply(
        lambda row: classify_source_type(row["text"], row["href"]),
        axis=1,
    )
    df["link_role_guess"] = df["href"].apply(classify_link_role)

    OUTPUT_LINKS_CSV.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_SUMMARY_CSV.parent.mkdir(parents=True, exist_ok=True)

    df.to_csv(OUTPUT_LINKS_CSV, index=False, encoding="utf-8-sig")

    summary = (
        df.groupby(["source_type_guess", "link_role_guess"])
        .size()
        .reset_index(name="count")
        .sort_values(["source_type_guess", "count"], ascending=[True, False])
    )
    summary.to_csv(OUTPUT_SUMMARY_CSV, index=False, encoding="utf-8-sig")

    print("Local source discovery report complete")
    print(f"Input links      : {len(df)} unique links")
    print(f"Classified links : {OUTPUT_LINKS_CSV}")
    print(f"Summary report   : {OUTPUT_SUMMARY_CSV}")
    print()
    print("Source type counts:")
    print(df["source_type_guess"].value_counts())


if __name__ == "__main__":
    main()
