"""
Build a legal_news URL queue from locally extracted LuatVietnam homepage links.

Input:
  data/local_html_outputs/local_source_discovery_links.csv

Outputs:
  data/legal_news_url_queue.csv
  reports/legal_news_queue_report.csv

No web requests are made.
"""

from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import urlparse

import pandas as pd


INPUT_CSV = Path("data/local_html_outputs/local_source_discovery_links.csv")
OUTPUT_QUEUE_CSV = Path("data/legal_news_url_queue.csv")
OUTPUT_REPORT_CSV = Path("reports/legal_news_queue_report.csv")


def is_legal_news_detail_url(url: str) -> bool:
    url = str(url or "").strip()
    path = urlparse(url).path.lower()

    if not url.startswith("https://luatvietnam.vn/"):
        return False

    if not path.endswith("-article.html"):
        return False

    news_patterns = [
        "/tin-phap-luat/",
        "/tin-van-ban-moi/",
        "/ban-tin-luatvietnam/",
        "/su-kien-luatvietnam/",
        "/lao-dong-tien-luong/",
        "/thue-phi-le-phi/",
        "/dat-dai-nha-o/",
        "/bao-hiem/",
        "/hanh-chinh/",
        "/dan-su/",
        "/giao-thong/",
        "/linh-vuc-khac/",
    ]

    return any(pattern in path for pattern in news_patterns)


def guess_news_category(url: str, text: str) -> str:
    path = urlparse(url).path.lower()
    text_l = str(text or "").lower()

    mapping = {
        "tin-van-ban-moi": "tin_van_ban_moi",
        "tin-phap-luat": "tin_phap_luat",
        "ban-tin-luatvietnam": "ban_tin_luatvietnam",
        "su-kien-luatvietnam": "su_kien_luatvietnam",
        "lao-dong-tien-luong": "lao_dong_tien_luong",
        "thue-phi-le-phi": "thue_phi_le_phi",
        "dat-dai-nha-o": "dat_dai_nha_o",
        "bao-hiem": "bao_hiem",
        "hanh-chinh": "hanh_chinh",
        "dan-su": "dan_su",
        "giao-thong": "giao_thong",
        "linh-vuc-khac": "linh_vuc_khac",
    }

    combined = f"{path} {text_l}"
    for key, value in mapping.items():
        if key in combined:
            return value

    return "unknown"


def main() -> None:
    if not INPUT_CSV.exists():
        raise SystemExit(
            f"Missing input: {INPUT_CSV}. "
            "Run build_local_source_discovery_report.py first."
        )

    df = pd.read_csv(INPUT_CSV, encoding="utf-8-sig")

    df["text"] = df["text"].fillna("").astype(str).str.strip()
    df["href"] = df["href"].fillna("").astype(str).str.strip()

    if "source_type_guess" not in df.columns:
        raise SystemExit("Input CSV must contain source_type_guess column.")

    news = df[
        (df["source_type_guess"] == "legal_news")
        & (df["href"].apply(is_legal_news_detail_url))
    ].copy()

    news = news.drop_duplicates("href").copy()

    queue = pd.DataFrame({
        "source_url": news["href"],
        "title_guess": news["text"],
        "source_name": "LuatVietnam",
        "source_type": "legal_news",
        "news_category_guess": [
            guess_news_category(url, text)
            for url, text in zip(news["href"], news["text"])
        ],
        "queue_status": "pending",
        "last_fetch_status": "",
        "attempt_count": 0,
        "last_attempt_at": "",
        "notes": "Discovered from local saved homepage HTML",
    })

    OUTPUT_QUEUE_CSV.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_REPORT_CSV.parent.mkdir(parents=True, exist_ok=True)

    queue.to_csv(OUTPUT_QUEUE_CSV, index=False, encoding="utf-8-sig")

    report = (
        queue.groupby(["source_type", "news_category_guess", "queue_status"])
        .size()
        .reset_index(name="count")
        .sort_values(["source_type", "news_category_guess"])
    )

    report.to_csv(OUTPUT_REPORT_CSV, index=False, encoding="utf-8-sig")

    print("Legal news queue build complete")
    print(f"Input links       : {len(df)}")
    print(f"News detail URLs  : {len(queue)}")
    print(f"Queue CSV         : {OUTPUT_QUEUE_CSV}")
    print(f"Report CSV        : {OUTPUT_REPORT_CSV}")
    print()
    print("Category counts:")
    print(queue["news_category_guess"].value_counts())


if __name__ == "__main__":
    main()
