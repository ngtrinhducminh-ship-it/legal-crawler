from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import pandas as pd


OUTPUT = Path("reports/baseline_snapshot.json")


def count_jsonl(path: Path) -> int:
    if not path.exists():
        return 0
    return sum(1 for line in path.read_text(encoding="utf-8").splitlines() if line.strip())


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def source_type_counts(records: list[dict]) -> dict[str, int]:
    counts = {}
    for r in records:
        source_type = r.get("source_type", "unknown")
        counts[source_type] = counts.get(source_type, 0) + 1
    return counts


def access_status_counts(records: list[dict]) -> dict[str, int]:
    counts = {}
    for r in records:
        status = r.get("content_access_status", "unknown")
        counts[status] = counts.get(status, 0) + 1
    return counts


def count_csv_rows(path: Path) -> int:
    if not path.exists():
        return 0
    return len(pd.read_csv(path, encoding="utf-8-sig"))


def main() -> None:
    production_records = read_jsonl(Path("data/legal_records_processed.jsonl"))
    multisource_records = read_jsonl(Path("data/legal_records_processed_multisource_demo.jsonl"))

    snapshot = {
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "production": {
            "jsonl_path": "data/legal_records_processed.jsonl",
            "record_count": len(production_records),
            "source_type_counts": source_type_counts(production_records),
            "access_status_counts": access_status_counts(production_records),
        },
        "multisource_demo": {
            "jsonl_path": "data/legal_records_processed_multisource_demo.jsonl",
            "record_count": len(multisource_records),
            "source_type_counts": source_type_counts(multisource_records),
            "access_status_counts": access_status_counts(multisource_records),
        },
        "queues": {
            "legal_url_queue_rows": count_csv_rows(Path("data/legal_url_queue.csv")),
            "legal_news_url_queue_rows": count_csv_rows(Path("data/legal_news_url_queue.csv")),
            "standard_url_queue_rows": count_csv_rows(Path("data/standard_url_queue.csv")),
        },
        "key_files": {
            "sqlite_db_exists": Path("data/legal_documents.db").exists(),
            "fts_db_exists": Path("data/legal_documents_fts.db").exists(),
            "readme_exists": Path("README.md").exists(),
            "source_type_registry_exists": Path("configs/source_type_registry.json").exists(),
        },
    }

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8")

    print("Baseline snapshot created")
    print(f"Output: {OUTPUT}")
    print(json.dumps(snapshot, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
