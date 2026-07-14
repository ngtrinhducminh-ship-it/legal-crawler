from __future__ import annotations

import argparse
import json
from pathlib import Path

from parsers.legal_news_parser import parse_legal_news
from utils.html_access_status import detect_html_access_status


def main() -> None:
    parser = argparse.ArgumentParser(description="Parse local LuatVietnam legal_news HTML sample.")
    parser.add_argument("--input-html", type=Path, default=Path("data/raw_html_samples/legal_news_sample.html"))
    parser.add_argument("--source-url", default="")
    parser.add_argument("--output-json", type=Path, default=Path("data/local_html_outputs/legal_news_sample_parsed.json"))
    parser.add_argument("--allow-blocked", action="store_true")
    args = parser.parse_args()

    if not args.input_html.exists():
        raise SystemExit(f"Input HTML not found: {args.input_html}")

    html = args.input_html.read_text(encoding="utf-8", errors="ignore")

    access = detect_html_access_status(html)
    if access.is_blocked and not args.allow_blocked:
        print("Input HTML appears to be blocked/restricted.")
        print(f"Input HTML: {args.input_html}")
        print("Matched patterns:")
        for pattern in access.matched_patterns:
            print(f"- {pattern}")
        print("Parsing stopped to avoid creating an invalid legal_news record.")
        raise SystemExit(2)

    source_url = args.source_url or f"local://{args.input_html}"

    record = parse_legal_news(html, source_url)
    record["html_access_status"] = access.status

    args.output_json.parent.mkdir(parents=True, exist_ok=True)
    args.output_json.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")

    print("Local legal_news parse complete")
    print(f"Input HTML     : {args.input_html}")
    print(f"Output JSON    : {args.output_json}")
    print(f"HTML access    : {record.get('html_access_status')}")
    print(f"Title          : {record.get('title')}")
    print(f"Published date : {record.get('published_date')}")
    print(f"Author         : {record.get('metadata', {}).get('author')}")
    print(f"Category       : {record.get('category')}")
    print(f"Parse status   : {record.get('parse_status')}")
    print(f"Content length : {record.get('quality', {}).get('content_length')}")


if __name__ == "__main__":
    main()
