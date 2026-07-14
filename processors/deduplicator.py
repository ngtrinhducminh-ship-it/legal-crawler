"""
processors/deduplicator.py — Deduplication for processed legal documents.

Deduplication key (in priority order)
--------------------------------------
1. ``document_number`` — if present, two items with the same document number
   are considered duplicates regardless of URL.
2. ``source_url`` — fallback when document_number is absent.

When duplicates exist, the item with the highest ``quality_score`` is kept.
All losers are collected into a duplicate report.

Main entry points
-----------------
``quality_score(item: dict) -> int``
``deduplicate_items(items: list[dict]) -> tuple[list[dict], list[dict]]``
"""


def quality_score(item: dict) -> int:
    """
    Return an integer quality score for *item*.  Higher is better.

    Scoring criteria
    ----------------
    +30   parse_status == "success"
    +20   content_access_status == "public"
    +10   has document_number
    +10   has issued_date
    + 5   has effective_date
    + 5   has signer
    + 5   has attachments (non-empty list)
    + 0…20 content_text length (capped at 20 points: 1 pt per 500 chars)
    """
    score = 0

    if item.get("parse_status") == "success":
        score += 30

    if item.get("content_access_status") == "public":
        score += 20

    if item.get("document_number", "").strip():
        score += 10

    if item.get("issued_date", "").strip():
        score += 10

    if item.get("effective_date", "").strip():
        score += 5

    if item.get("signer", "").strip():
        score += 5

    if item.get("attachments"):          # non-empty list
        score += 5

    content_len = len(item.get("content_text", "") or "")
    score += min(20, content_len // 500)

    return score


def _dedup_key(item: dict) -> str:
    """Return the deduplication key for *item*."""
    doc_num = (item.get("document_number") or "").strip()
    if doc_num:
        return f"docnum:{doc_num}"
    return f"url:{item.get('source_url', '').strip()}"


def deduplicate_items(
    items: list[dict],
) -> tuple[list[dict], list[dict]]:
    """
    Deduplicate *items* and return ``(kept, duplicate_report_rows)``.

    ``kept``
        One item per unique deduplication key — the one with the highest
        quality score.  Insertion order of first-seen keys is preserved.

    ``duplicate_report_rows``
        One row per *discarded* duplicate, with fields:
        ``dedup_key``, ``source_url``, ``title``, ``document_number``,
        ``parse_status``, ``quality_score``, ``kept_url``.
    """
    # key → best item seen so far
    best: dict[str, dict] = {}
    # key → list of all items (to build the report)
    all_by_key: dict[str, list[dict]] = {}

    for item in items:
        key = _dedup_key(item)
        all_by_key.setdefault(key, []).append(item)

        current_best = best.get(key)
        if current_best is None or quality_score(item) > quality_score(current_best):
            best[key] = item

    # Build outputs
    kept: list[dict] = list(best.values())

    duplicate_report_rows: list[dict] = []
    for key, group in all_by_key.items():
        if len(group) <= 1:
            continue                      # no duplicates for this key
        winner = best[key]
        for item in group:
            if item is winner:
                continue
            duplicate_report_rows.append({
                "dedup_key": key,
                "source_url": item.get("source_url", ""),
                "title": item.get("title", ""),
                "document_number": item.get("document_number", ""),
                "parse_status": item.get("parse_status", ""),
                "quality_score": quality_score(item),
                "kept_url": winner.get("source_url", ""),
            })

    return kept, duplicate_report_rows