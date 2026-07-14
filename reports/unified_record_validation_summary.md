# Unified Record Validation Summary

## Purpose

This report validates production and multisource demo records against the source-type registry.

## Validation status counts

| Dataset | Status | Count |
|---|---|---:|
| multisource_demo | failed | 32 |
| multisource_demo | passed | 1 |
| production | failed | 32 |

## Source type counts

| Dataset | Source type | Count |
|---|---|---:|
| multisource_demo | legal_document | 32 |
| multisource_demo | legal_news | 1 |
| production | legal_document | 32 |

## Interpretation

`passed` means the record contains all required common and source-specific fields.

`partial_allowed` means the record is intentionally restricted or summary-only, so some source-specific legal document fields may be incomplete.

`failed` means required fields are missing and should be reviewed.

The registry makes the multisource model explicit and prepares the project for adding standards, technical regulations, legal Q&A, and legal consulting pages.