"""
Build a Markdown report from local LuatVietnam homepage source discovery.

Inputs:
  data/local_html_outputs/local_source_discovery_links.csv
  reports/local_source_discovery_summary.csv

Output:
  reports/local_source_discovery_report.md

No web requests are made.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pandas as pd


LINKS_CSV = Path("data/local_html_outputs/local_source_discovery_links.csv")
SUMMARY_CSV = Path("reports/local_source_discovery_summary.csv")
OUTPUT_MD = Path("reports/local_source_discovery_report.md")


SOURCE_TYPE_LABELS = {
    "legal_document": "Văn bản pháp luật",
    "standard": "Tiêu chuẩn",
    "technical_regulation": "Quy chuẩn kỹ thuật",
    "legal_news": "Tin pháp luật / tin văn bản mới",
    "legal_consulting_or_qna": "Tư vấn luật / hỏi đáp pháp luật",
    "other": "Nguồn khác",
}


def md_escape(value: object) -> str:
    text = str(value or "").replace("\n", " ").replace("\r", " ")
    text = text.replace("|", "\\|")
    return text.strip()


def main() -> None:
    if not LINKS_CSV.exists():
        raise SystemExit(f"Missing input: {LINKS_CSV}. Run build_local_source_discovery_report.py first.")

    links = pd.read_csv(LINKS_CSV, encoding="utf-8-sig")

    if SUMMARY_CSV.exists():
        summary = pd.read_csv(SUMMARY_CSV, encoding="utf-8-sig")
    else:
        summary = (
            links.groupby(["source_type_guess", "link_role_guess"])
            .size()
            .reset_index(name="count")
        )

    OUTPUT_MD.parent.mkdir(parents=True, exist_ok=True)

    lines: list[str] = []

    lines.append("# Local Source Discovery Report")
    lines.append("")
    lines.append(f"Generated at: `{datetime.now().isoformat(timespec='seconds')}`")
    lines.append("")
    lines.append("## Purpose")
    lines.append("")
    lines.append(
        "This report uses a locally saved LuatVietnam homepage HTML sample to identify "
        "the major source types available on the website. No live web requests are made "
        "during this stage. The goal is to support Task 1 by showing that the database "
        "model is designed for multiple legal content types, not only legal documents."
    )
    lines.append("")

    lines.append("## Input")
    lines.append("")
    lines.append("- Local HTML sample: `data/archive_reader_sample.html`")
    lines.append("- Extracted text: `data/local_html_outputs/archive_reader_sample.txt`")
    lines.append("- Extracted links: `data/local_html_outputs/archive_reader_sample_links.csv`")
    lines.append("- Classified links: `data/local_html_outputs/local_source_discovery_links.csv`")
    lines.append("")

    lines.append("## Overall counts")
    lines.append("")
    lines.append(f"- Unique links classified: **{len(links)}**")
    lines.append("")

    lines.append("## Source type coverage")
    lines.append("")
    counts = links["source_type_guess"].value_counts().reset_index()
    counts.columns = ["source_type", "count"]

    lines.append("| Source type | Label | Count |")
    lines.append("|---|---:|---:|")
    for _, row in counts.iterrows():
        source_type = row["source_type"]
        label = SOURCE_TYPE_LABELS.get(source_type, source_type)
        count = int(row["count"])
        lines.append(f"| `{md_escape(source_type)}` | {md_escape(label)} | {count} |")
    lines.append("")

    lines.append("## Link role summary")
    lines.append("")
    lines.append("| Source type | Link role | Count |")
    lines.append("|---|---|---:|")

    for _, row in summary.sort_values(["source_type_guess", "count"], ascending=[True, False]).iterrows():
        lines.append(
            f"| `{md_escape(row['source_type_guess'])}` "
            f"| `{md_escape(row['link_role_guess'])}` "
            f"| {int(row['count'])} |"
        )
    lines.append("")

    lines.append("## Sample links by source type")
    lines.append("")

    wanted_order = [
        "legal_document",
        "standard",
        "technical_regulation",
        "legal_news",
        "legal_consulting_or_qna",
    ]

    for source_type in wanted_order:
        subset = links[links["source_type_guess"] == source_type].head(10)
        label = SOURCE_TYPE_LABELS.get(source_type, source_type)

        lines.append(f"### `{source_type}` — {label}")
        lines.append("")

        if subset.empty:
            lines.append("_No links found in the local sample._")
            lines.append("")
            continue

        lines.append("| Text | URL | Role |")
        lines.append("|---|---|---|")

        for _, row in subset.iterrows():
            text = md_escape(row.get("text", ""))[:160]
            href = md_escape(row.get("href", ""))
            role = md_escape(row.get("link_role_guess", ""))
            lines.append(f"| {text} | {href} | `{role}` |")

        lines.append("")

    lines.append("## Interpretation")
    lines.append("")
    lines.append(
        "The local homepage sample confirms that LuatVietnam exposes multiple legal "
        "content groups relevant to the required database scope, including legal documents, "
        "standards, technical regulations, legal news, and legal consulting/Q&A-style sections. "
        "The current implemented parser covers `legal_document`; the unified schema and "
        "source type registry provide the extension path for the remaining source types."
    )
    lines.append("")

    OUTPUT_MD.write_text("\n".join(lines), encoding="utf-8")

    print("Markdown source discovery report complete")
    print(f"Output: {OUTPUT_MD}")


if __name__ == "__main__":
    main()
