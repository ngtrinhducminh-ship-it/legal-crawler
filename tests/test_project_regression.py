from __future__ import annotations

import json
from pathlib import Path

import pytest


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []

    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def count_by_key(records: list[dict], key: str) -> dict[str, int]:
    counts = {}
    for record in records:
        value = record.get(key, "unknown")
        counts[value] = counts.get(value, 0) + 1
    return counts


def test_production_dataset_still_has_32_records():
    records = read_jsonl(Path("data/legal_records_processed.jsonl"))

    assert len(records) == 32

    counts = count_by_key(records, "source_type")
    assert counts.get("legal_document") == 32


def test_production_access_status_counts_are_stable():
    records = read_jsonl(Path("data/legal_records_processed.jsonl"))

    counts = count_by_key(records, "content_access_status")

    assert counts.get("public") == 28
    assert counts.get("restricted_or_summary_only") == 4


def test_multisource_demo_contains_legal_news_if_present():
    path = Path("data/legal_records_processed_multisource_demo.jsonl")

    if not path.exists():
        pytest.skip("Multisource demo dataset not generated yet.")

    records = read_jsonl(path)
    counts = count_by_key(records, "source_type")

    assert counts.get("legal_document") == 32
    assert counts.get("legal_news") == 1
    assert len(records) == 33


def test_legal_news_sample_parse_output_if_present():
    path = Path("data/local_html_outputs/legal_news_sample_parsed.json")

    if not path.exists():
        pytest.skip("Legal news parsed sample not generated yet.")

    record = json.loads(path.read_text(encoding="utf-8"))

    assert record.get("source_type") == "legal_news"
    assert record.get("parse_status") == "success"
    assert record.get("title")
    assert record.get("content_text")
    assert record.get("quality", {}).get("content_length", 0) > 300


def test_required_project_files_exist():
    required = [
        "README.md",
        "scripts/run_offline_pipeline.py",
        "scripts/check_project_status.py",
        "scripts/build_database.py",
        "scripts/build_search_index.py",
        "scripts/search_fts.py",
        "data/legal_records_processed.jsonl",
    ]

    missing = [path for path in required if not Path(path).exists()]

    assert not missing, f"Missing required files: {missing}"
