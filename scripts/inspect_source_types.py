"""
inspect_source_types.py — Day 10 (Task 1 alignment):
print a concise summary of the unified legal records, grouped by source_type.

Offline only. No web requests.

Run:
    PYTHONPATH=. python3 scripts/inspect_source_types.py
"""

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any

DEFAULT_INPUT = Path("data/legal_records_processed.jsonl")

# Common fields whose coverage we report per source_type
COVERAGE_FIELDS = [
    "title",
    "summary",
    "content_text",
    "public_preview_text",
    "field",
    "category",
    "published_date",
]


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Inspect unified legal records by source_type.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    p.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    return p.parse_args()


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    with open(path, encoding="utf-8") as f:
        for line_no, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                items.append(json.loads(line))
            except json.JSONDecodeError as exc:
                print(f"[WARN] Skipping malformed JSON on line {line_no}: {exc}")
    return items


def _is_nonempty(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return value.strip() != ""
    if isinstance(value, (list, dict)):
        return len(value) > 0
    return True


def main() -> None:
    args = parse_args()

    if not args.input.exists():
        print(f"MISSING {args.input}")
        print("Run: PYTHONPATH=. python3 scripts/build_unified_legal_records.py")
        return

    records = read_jsonl(args.input)

    source_type_counts = Counter(r.get("source_type", "unknown") for r in records)
    access_counts = Counter(r.get("content_access_status", "") or "(empty)" for r in records)
    parse_counts = Counter(r.get("parse_status", "") or "(empty)" for r in records)

    print("=== Source type summary ===")
    if source_type_counts:
        for st, c in sorted(source_type_counts.items()):
            print(f"{st}: {c}")
    else:
        print("(no records)")

    print("\n=== Access status ===")
    for status, c in sorted(access_counts.items()):
        print(f"{status}: {c}")

    print("\n=== Parse status ===")
    for status, c in sorted(parse_counts.items()):
        print(f"{status}: {c}")

    print("\n=== Field coverage by source_type ===")
    if not records:
        print("(no records)")
    else:
        for st in sorted(source_type_counts):
            group = [r for r in records if r.get("source_type", "unknown") == st]
            total = len(group)
            print(f"\n{st} ({total} record(s)):")
            for field in COVERAGE_FIELDS:
                present = sum(1 for r in group if _is_nonempty(r.get(field)))
                pct = round(100 * present / total) if total else 0
                print(f"  {field:<22}: {present}/{total} ({pct}%)")

    print("\nTotal unified records:", len(records))


if __name__ == "__main__":
    main()