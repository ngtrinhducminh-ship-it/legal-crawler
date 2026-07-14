"""
Run the offline LuatVietnam legal database pipeline.

This script intentionally does NOT crawl or fetch web pages.
It starts from existing parsed/processed data and regenerates:
- processed JSONL
- SQLite database
- FTS5 index
- data quality reports
- unified legal records
- Markdown export
- attachment manifest
- health check
- tests, optionally

Run:
  PYTHONPATH=. python3 scripts/run_offline_pipeline.py
  PYTHONPATH=. python3 scripts/run_offline_pipeline.py --skip-tests
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent


PIPELINE_STEPS = [
    {
        "name": "Process parsed legal documents",
        "command": ["python3", "scripts/process_legal_documents.py"],
    },
    {
        "name": "Build SQLite database",
        "command": ["python3", "scripts/build_database.py"],
    },
    {
        "name": "Build FTS5 search index",
        "command": ["python3", "scripts/build_search_index.py"],
    },
    {
        "name": "Generate data quality reports",
        "command": ["python3", "scripts/generate_data_quality_report.py"],
    },
    {
        "name": "Build unified legal records",
        "command": ["python3", "scripts/build_unified_legal_records.py"],
    },
    {
        "name": "Inspect source types",
        "command": ["python3", "scripts/inspect_source_types.py"],
    },
    {
        "name": "Export Markdown records",
        "command": ["python3", "scripts/export_legal_markdown.py"],
    },
    {
        "name": "Export attachment manifest",
        "command": ["python3", "scripts/export_attachment_manifest.py"],
    },
    {
        "name": "Check project status",
        "command": ["python3", "scripts/check_project_status.py"],
    },
]


TEST_STEP = {
    "name": "Run tests",
    "command": ["python3", "-m", "pytest", "tests/", "-v"],
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run the offline LuatVietnam legal database pipeline."
    )
    parser.add_argument(
        "--skip-tests",
        action="store_true",
        help="Skip pytest at the end.",
    )
    parser.add_argument(
        "--stop-on-failure",
        action="store_true",
        default=True,
        help="Stop immediately if a step fails.",
    )
    return parser.parse_args()


def run_step(step: dict, env: dict[str, str]) -> bool:
    name = step["name"]
    command = step["command"]

    print("\n" + "=" * 72)
    print(f"STEP: {name}")
    print("CMD :", " ".join(command))
    print("=" * 72)

    start = time.time()

    result = subprocess.run(
        command,
        cwd=PROJECT_ROOT,
        env=env,
        text=True,
    )

    elapsed = round(time.time() - start, 2)

    if result.returncode == 0:
        print(f"\nOK: {name} ({elapsed}s)")
        return True

    print(f"\nFAILED: {name} ({elapsed}s)")
    print(f"Exit code: {result.returncode}")
    return False


def main() -> None:
    args = parse_args()

    env = os.environ.copy()
    current_pythonpath = env.get("PYTHONPATH", "")
    root_str = str(PROJECT_ROOT)
    env["PYTHONPATH"] = root_str if not current_pythonpath else f"{root_str}:{current_pythonpath}"

    steps = list(PIPELINE_STEPS)
    if not args.skip_tests:
        steps.append(TEST_STEP)

    print("LuatVietnam offline pipeline runner")
    print(f"Project root: {PROJECT_ROOT}")
    print("Network/crawl steps: disabled")

    failed_steps: list[str] = []

    for step in steps:
        ok = run_step(step, env)
        if not ok:
            failed_steps.append(step["name"])
            if args.stop_on_failure:
                break

    print("\n" + "=" * 72)
    print("PIPELINE SUMMARY")
    print("=" * 72)
    print(f"Total steps planned : {len(steps)}")
    print(f"Failed steps        : {len(failed_steps)}")

    if failed_steps:
        for name in failed_steps:
            print(f"- {name}")
        sys.exit(1)

    print("All offline pipeline steps completed successfully.")


if __name__ == "__main__":
    main()
