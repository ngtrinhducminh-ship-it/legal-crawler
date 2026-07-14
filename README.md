# LuatVietnam Legal Document Crawler & Parser

A respectful, **public-only** pipeline for collecting, parsing, cleaning, storing, searching, and reporting legal documents from LuatVietnam.vn.

> **Scope note:** This is a **sample-scale** pipeline built for learning, validation, and small controlled batches. It is not a full production crawler. The project prioritizes correctness, safe crawling behavior, clear reporting, and reproducibility over crawl volume.

---

## Overview

This project builds an end-to-end legal document processing pipeline:

```text
crawl → parse → clean/normalize/deduplicate → SQLite database → search → data quality reports/export → full-text search
```

The pipeline currently supports:

1. Collecting legal-document URLs from sitemap/list pages.
2. Parsing public metadata and public document content.
3. Safely handling restricted pages without bypassing login/paywall.
4. Cleaning, normalizing, validating, and deduplicating records.
5. Storing processed records in SQLite.
6. Searching documents through basic SQL search and SQLite FTS5 full-text search.
7. Generating data quality reports and CSV/JSON exports.
8. Running health checks and lightweight demos.

---

## Ethical crawling policy

This project is deliberately conservative and public-only.

**The crawler does NOT:**

* bypass logins
* bypass CAPTCHAs
* rotate proxies, VPNs, or IP addresses
* bypass paywalls
* use browser-evasion techniques to avoid bot detection

**The crawler DOES:**

* use configurable delays between requests
* cool down when the server returns HTTP 429
* stop early after repeated rate-limit responses
* respect `Retry-After` headers when available
* write unsafe runs to partial files instead of overwriting good data
* preserve restricted pages as restricted/summary-only records

**Restricted content handling:**

* Restricted pages are marked as `restricted_or_summary_only`.
* `content_text` is kept empty for restricted pages.
* Only public metadata and public preview text are stored.
* The parser does not attempt to access hidden or paid content.

---

## Project structure

```text
.
├── data/
│   ├── sample_urls.csv
│   ├── sample_urls_filled.csv
│   ├── legal_documents_parsed.jsonl
│   ├── legal_documents_processed.jsonl
│   ├── legal_documents.sqlite
│   ├── legal_documents_export.csv
│   ├── legal_documents_export.json
│   ├── search_results_thue.csv
│   └── search_results_thue.json
│
├── parsers/
│   └── legal_document_parser.py
│
├── processors/
│   ├── cleaner.py
│   ├── normalizer.py
│   └── deduplicator.py
│
├── scripts/
│   ├── crawl_legal_documents.py
│   ├── crawl_legal_documents.py
│   ├── parse_legal_documents.py
│   ├── process_legal_documents.py
│   ├── build_database.py
│   ├── search_database.py
│   ├── build_search_index.py
│   ├── search_fts.py
│   ├── generate_data_quality_report.py
│   ├── check_project_status.py
│   └── demo_project.py
│
├── reports/
│   ├── field_availability_auto.csv
│   ├── crawl_run_summary.csv
│   ├── legal_document_parse_report.csv
│   ├── legal_document_processing_report.csv
│   ├── database_build_report.csv
│   ├── data_quality_summary.csv
│   ├── missing_fields_summary.csv
│   ├── document_type_summary.csv
│   ├── content_quality_summary.csv
│   └── search_index_report.csv
│
├── schemas/
│   └── legal_document.schema.json
│
├── tests/
│   ├── test_parser.py
│   └── test_processors.py
│
├── requirements.txt
└── README.md
```

---

## Pipeline overview

| Stage | Purpose                           | Main script                                               | Main output                            |
| ----- | --------------------------------- | --------------------------------------------------------- | -------------------------------------- |
| Day 1 | Crawl/sample collection           | `scripts/crawl_legal_documents.py`                        | `data/sample_urls_filled.csv`          |
| Day 2 | Parse legal pages                 | `scripts/parse_legal_documents.py`                        | `data/legal_documents_parsed.jsonl`    |
| Day 3 | Clean, normalize, deduplicate     | `scripts/process_legal_documents.py`                      | `data/legal_documents_processed.jsonl` |
| Day 4 | Rate-limit safety and safe-write  | `scripts/crawl_legal_documents.py`                        | safe main/partial outputs              |
| Day 5 | SQLite database + basic search    | `scripts/build_database.py`, `scripts/search_database.py` | `data/legal_documents.sqlite`          |
| Day 6 | Documentation, health check, demo | `README.md`, `check_project_status.py`, `demo_project.py` | reproducible project demo              |
| Day 8 | Data quality reports + export     | `scripts/generate_data_quality_report.py`                 | reports + CSV/JSON exports             |
| Day 9 | SQLite FTS5 full-text search      | `scripts/build_search_index.py`, `scripts/search_fts.py`  | `legal_documents_fts` index            |

---

## Main scripts

### Crawler

The current main crawler entrypoint is:

```text
scripts/crawl_legal_documents.py
```

This is the professional-name version of the original crawler logic.

The older file:

```text
scripts/crawl_legal_documents.py
```

is kept as a legacy/earlier sampling script name. Functionally, this was the original crawler implementation and was later upgraded with rate-limit handling and safe-write behavior.

---

## Setup

Create and activate a virtual environment:

```bash
python3 -m venv venv
source venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

If needed, install directly:

```bash
pip install pandas beautifulsoup4 lxml requests urllib3 pytest
```

All project commands should be run from the project root with:

```bash
PYTHONPATH=.
```

---

## Run the pipeline

### 1. Crawl legal document URLs

Small safe test:

```bash
PYTHONPATH=. python3 scripts/crawl_legal_documents.py \
  --max-detail-per-list-page 2 \
  --delay 20 \
  --cooldown-on-429 180 \
  --max-consecutive-429 2 \
  --only-legal-documents
```

Cautious scaled run:

```bash
PYTHONPATH=. python3 scripts/crawl_legal_documents.py \
  --max-detail-per-list-page 5 \
  --delay 10 \
  --cooldown-on-429 180 \
  --max-consecutive-429 3 \
  --only-legal-documents \
  --skip-already-successful
```

If the server returns too many HTTP 429 responses, the crawler stops early and writes partial files instead of overwriting the last good output.

---

### 2. Parse detail pages

```bash
PYTHONPATH=. python3 scripts/parse_legal_documents.py
```

Output:

```text
data/legal_documents_parsed.jsonl
reports/legal_document_parse_report.csv
```

---

### 3. Process records

```bash
PYTHONPATH=. python3 scripts/process_legal_documents.py
```

Output:

```text
data/legal_documents_processed.jsonl
reports/legal_document_processing_report.csv
```

---

### 4. Build SQLite database

```bash
PYTHONPATH=. python3 scripts/build_database.py
```

Output:

```text
data/legal_documents.sqlite
reports/database_build_report.csv
```

---

### 5. Basic database search

```bash
PYTHONPATH=. python3 scripts/search_database.py --query "thuế"
```

Filter examples:

```bash
PYTHONPATH=. python3 scripts/search_database.py --content-access-status public
PYTHONPATH=. python3 scripts/search_database.py --parse-status success --limit 20
```

---

## SQLite FTS5 full-text search

The project also supports full-text search using SQLite FTS5.

### Build FTS index

```bash
PYTHONPATH=. python3 scripts/build_search_index.py
```

Output:

```text
reports/search_index_report.csv
```

The FTS table is stored inside the SQLite database:

```text
legal_documents_fts
```

### Search with FTS

```bash
PYTHONPATH=. python3 scripts/search_fts.py --query "thuế"
```

The FTS search supports:

* BM25 ranking
* best-match ordering
* snippets/highlights
* metadata join with the main `legal_documents` table
* CSV/JSON export

Example:

```bash
PYTHONPATH=. python3 scripts/search_fts.py --query "hải quan" --limit 5
```

Export FTS results:

```bash
PYTHONPATH=. python3 scripts/search_fts.py \
  --query "thuế" \
  --export-csv data/search_results_thue.csv \
  --export-json data/search_results_thue.json
```

---

## Data quality reports and export

Generate data quality reports:

```bash
PYTHONPATH=. python3 scripts/generate_data_quality_report.py
```

Outputs:

```text
reports/data_quality_summary.csv
reports/missing_fields_summary.csv
reports/document_type_summary.csv
reports/content_quality_summary.csv
data/legal_documents_export.csv
data/legal_documents_export.json
```

Current data quality result:

| Metric                          | Value |
| ------------------------------- | ----: |
| Total records                   |    32 |
| Invalid JSON lines              |     0 |
| Public records                  |    28 |
| Restricted/summary-only records |     4 |
| Date-order invalid records      |     0 |

Missing field highlights:

| Field               | Present |
| ------------------- | ------: |
| title               |   32/32 |
| document_number     |   30/32 |
| issued_date         |   30/32 |
| effective_date      |    7/32 |
| content_text        |   28/32 |
| public_preview_text |    4/32 |

The low `effective_date` count is expected because many Công văn documents do not have a clear effective date.

---

## Health check and demo

Run project health check:

```bash
PYTHONPATH=. python3 scripts/check_project_status.py
```

The health check verifies:

* expected files exist
* processed report is valid
* SQLite database exists and has expected row counts
* FTS index exists
* sample FTS query works

Expected current result:

```text
Processed records: 32
Public: 28
Restricted/summary-only: 4
Date-order invalid: 0
SQLite rows: 32
FTS rows: 32
Sample FTS query: OK
```

Run lightweight demo:

```bash
PYTHONPATH=. python3 scripts/demo_project.py
```

The demo prints:

* database summary
* public/restricted split
* parse status split
* sample search results for `"thuế"`

---

## Tests

Run parser tests:

```bash
python3 -m pytest tests/test_parser.py -v
```

Run all tests:

```bash
python3 -m pytest tests/ -v
```

Current parser tests include the `effective_date` bug-fix cases and currently pass.

---

## Current validated dataset status

Most recent validated status:

| Metric                          | Value |
| ------------------------------- | ----: |
| Processed records               |    32 |
| Public records                  |    28 |
| Restricted/summary-only records |     4 |
| Date-order invalid rows         |     0 |
| SQLite rows                     |    32 |
| FTS rows                        |    32 |
| Invalid JSON lines              |     0 |

Document type summary:

| Document type | Count |
| ------------- | ----: |
| Quyết định    |    16 |
| Công văn      |     9 |
| Hướng dẫn     |     2 |
| Nghị quyết    |     2 |
| Thông tư      |     1 |
| Missing       |     2 |

---

## Important bug fix: effective_date extraction

The parser previously extracted `effective_date` too broadly from page body text.

Example problematic document:

```text
Công văn 6289/TCHQ-TXNK của Tổng cục Hải quan về việc thuế giá trị gia tăng máy móc, thiết bị chuyên dùng cho nông nghiệp
```

Incorrect earlier output:

```text
issued_date = 2015-07-09
effective_date = 2014-11-26
```

The `2014-11-26` value came from body text such as:

```text
áp dụng từ ngày 26/11/2014
```

This was not official effective-date metadata.

The fix:

* `effective_date` is now extracted only from scoped metadata labels:

  * `Ngày có hiệu lực`
  * `Hiệu lực từ`
  * `Có hiệu lực từ`
* body phrases such as `Áp dụng từ ngày` are ignored
* broad body scanning is avoided
* for Công văn documents, if `effective_date < issued_date`, the parser clears `effective_date`

Result:

```text
issued_date = 2015-07-09
effective_date = ""
date_order_valid = True
```

---

## Known limitations

* This is a sample-scale pipeline, not a full-site production crawler.
* Large crawl runs may trigger HTTP 429 rate limits.
* The parser depends on current LuatVietnam HTML structure.
* Restricted content is not retrieved by design.
* Field extraction is heuristic and may need updates if the website layout changes.
* FTS5 improves local search but does not replace a full legal search platform.
* Incremental scheduling and change detection are not yet implemented.

---

## Recommended next improvements

Possible next steps:

1. Update `demo_project.py` to use FTS search instead of basic LIKE search.
2. Add a final handoff file such as `FINAL_PROJECT_SUMMARY.md`.
3. Add `RUNBOOK.md` with exact commands for rerunning the project.
4. Add SQLite FTS export examples to the demo.
5. Add more parser tests for additional document types and metadata layouts.
6. Add CI so tests run automatically on every change.
7. Add incremental crawl tracking for future larger-scale runs.

---

## Quick final verification

Run these commands before demo or handoff:

```bash
PYTHONPATH=. python3 scripts/check_project_status.py
PYTHONPATH=. python3 scripts/demo_project.py
PYTHONPATH=. python3 scripts/generate_data_quality_report.py
PYTHONPATH=. python3 scripts/search_fts.py --query "thuế" --limit 5
```

Expected high-level result:

```text
Health check: OK
Demo: OK
Data quality reports: OK
FTS search: OK
Processed records: 32
Date-order invalid: 0
SQLite rows: 32
FTS rows: 32
```

---

*This project accesses only publicly visible information and is intended for learning, research, and small-scale data processing. Always respect the website's terms of use and rate limits.*

## Multisource demo checkpoint

The stable production dataset currently contains 32 `legal_document` records. In addition, the project includes a separate multisource demo dataset showing that the unified legal record model can support multiple LuatVietnam source types.

The demo combines:

- 32 `legal_document` records
- 1 offline-parsed `legal_news` record

Demo outputs:

- `data/legal_records_processed_multisource_demo.jsonl`
- `data/legal_records_multisource_demo_export.csv`
- `data/legal_records_multisource_demo_export.json`
- `data/exports/multisource_demo_markdown/`
- `reports/multisource_demo_export_report.csv`

This demo does not overwrite the stable production dataset. It is used to prove extensibility toward the Task 1 requirement for multiple document/content types.
