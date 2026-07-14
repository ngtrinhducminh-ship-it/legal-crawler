from __future__ import annotations

import argparse
from pathlib import Path

from utils.html_access_status import detect_html_access_status


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Check whether local HTML is a blocked/restricted LuatVietnam page."
    )
    parser.add_argument("--input-html", type=Path, required=True)
    args = parser.parse_args()

    if not args.input_html.exists():
        raise SystemExit(f"Input not found: {args.input_html}")

    html = args.input_html.read_text(encoding="utf-8", errors="ignore")
    result = detect_html_access_status(html)

    print(f"Input : {args.input_html}")
    print(f"Status: {result.status}")

    if result.matched_patterns:
        print("Matched restriction patterns:")
        for item in result.matched_patterns:
            print(f"- {item}")

    if result.is_blocked:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
