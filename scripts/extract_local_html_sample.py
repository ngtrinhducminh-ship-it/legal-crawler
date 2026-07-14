"""
Extract readable text and links from a local HTML sample.

Use case:
- Browser Reader Mode / Archive snapshot saved manually as HTML
- Offline parser testing
- No request to original website
"""

from __future__ import annotations

import argparse
import csv
import re
from pathlib import Path

from bs4 import BeautifulSoup


DEFAULT_INPUT = Path("data/raw_html_samples/archive_reader_sample.html")
DEFAULT_OUTPUT_DIR = Path("data/local_html_outputs")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Extract text and links from local HTML sample.")
    parser.add_argument("--input-html", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    return parser.parse_args()


def clean_text(text: str) -> str:
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def main() -> None:
    args = parse_args()

    if not args.input_html.exists():
        raise SystemExit(f"Input HTML not found: {args.input_html}")

    args.output_dir.mkdir(parents=True, exist_ok=True)

    html = args.input_html.read_text(encoding="utf-8", errors="ignore")
    soup = BeautifulSoup(html, "html.parser")

    for tag in soup(["script", "style", "noscript", "svg"]):
        tag.decompose()

    title = clean_text(soup.title.get_text(" ", strip=True)) if soup.title else ""

    body_text = clean_text(soup.get_text(" ", strip=True))

    links = []
    for a in soup.find_all("a", href=True):
        text = clean_text(a.get_text(" ", strip=True))
        href = a["href"].strip()
        if href:
            links.append({"text": text, "href": href})

    stem = args.input_html.stem

    text_path = args.output_dir / f"{stem}.txt"
    md_path = args.output_dir / f"{stem}.md"
    links_path = args.output_dir / f"{stem}_links.csv"

    text_path.write_text(body_text, encoding="utf-8")

    md = [
        f"# {title or stem}",
        "",
        "## Source file",
        f"`{args.input_html}`",
        "",
        "## Extracted text",
        "",
        body_text,
        "",
    ]
    md_path.write_text("\n".join(md), encoding="utf-8")

    with links_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["text", "href"])
        writer.writeheader()
        writer.writerows(links)

    print("Local HTML extraction complete")
    print(f"Input HTML : {args.input_html}")
    print(f"Title      : {title}")
    print(f"Text chars : {len(body_text)}")
    print(f"Links      : {len(links)}")
    print(f"Text file  : {text_path}")
    print(f"Markdown   : {md_path}")
    print(f"Links CSV  : {links_path}")


if __name__ == "__main__":
    main()
