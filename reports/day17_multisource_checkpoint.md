# Day 17 — Multisource Demo Checkpoint

## Summary

The project now supports a multisource demonstration dataset using the unified legal record model.

The stable production dataset remains unchanged:

- `legal_document`: 32 records
- Public records: 28
- Restricted/summary-only records: 4

A new offline-parsed `legal_news` sample was added only to a separate demo dataset, not the stable production dataset.

## Multisource demo output

Outputs generated:

- `data/legal_records_processed_multisource_demo.jsonl`
- `data/legal_records_multisource_demo_export.csv`
- `data/legal_records_multisource_demo_export.json`
- `data/exports/multisource_demo_markdown/`
- `reports/multisource_demo_report.csv`
- `reports/multisource_demo_export_report.csv`

## Demo record counts

| Metric | Value | Count |
|---|---|---:|
| source_type | legal_document | 32 |
| source_type | legal_news | 1 |
| content_access_status | public | 29 |
| content_access_status | restricted_or_summary_only | 4 |
| total_records | all | 33 |
| markdown_files | all | 33 |

## Legal news parser result

The offline `legal_news` parser successfully extracted:

- title
- published date
- author
- category
- content text
- parse status
- access status
- metadata
- quality fields

Sample parsed article:

- Title: LuatVietnam ra mắt tính năng Tìm kiếm văn bản thông minh
- Published date: 2026-05-05
- Author: LuatVietnam
- Category: Tin pháp luật
- Parse status: success

## Interpretation

This checkpoint confirms that the project is no longer limited to legal document pages. The unified model can represent both `legal_document` and `legal_news` records while preserving the stable production dataset.

The multisource expansion was developed using locally saved HTML samples and did not require additional live requests to LuatVietnam while the website was rate-limited.
