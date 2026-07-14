"""
tests/test_processors.py — Unit tests for Day 3 processors.

Run with:  python -m pytest tests/ -v
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import pytest

from processors.cleaner import (
    clean_item,
    clean_single_line_field,
    clean_text_field,
    normalize_newlines,
    normalize_whitespace,
    remove_boilerplate_lines,
    remove_duplicate_lines,
)
from processors.deduplicator import deduplicate_items, quality_score
from processors.normalizer import (
    check_date_order,
    normalize_date,
    normalize_document_number,
    normalize_empty,
    normalize_field,
    normalize_item,
    normalize_status,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

def make_item(**overrides) -> dict:
    base = {
        "source": "luatvietnam.vn",
        "source_url": "https://luatvietnam.vn/test-892.html",
        "document_type": "legal_document",
        "title": "Quyết định 892/QĐ-TTg",
        "document_number": "892/QĐ-TTg",
        "legal_doc_type": "Quyết định",
        "issuing_authority": "Thủ tướng Chính phủ",
        "issued_date": "2026-05-20",
        "effective_date": "2026-05-20",
        "expired_date": "",
        "status": "Còn hiệu lực",
        "signer": "Phạm Minh Chính",
        "field": "Hành chính",
        "summary": "Phê duyệt đề án công tác cán bộ.",
        "content_text": "Căn cứ Luật Tổ chức Chính phủ.\nĐiều 1. Phê duyệt đề án.",
        "content_markdown": "Căn cứ Luật Tổ chức Chính phủ.\nĐiều 1. Phê duyệt đề án.",
        "public_preview_text": "",
        "content_access_status": "public",
        "is_draft": False,
        "attachments": [],
        "related_documents": [],
        "parse_status": "success",
        "missing_fields": [],
        "crawled_at": "2026-06-16T10:00:00",
    }
    base.update(overrides)
    return base


# ===========================================================================
# cleaner.py
# ===========================================================================

class TestNormalizeWhitespace:
    def test_replaces_nbsp(self):
        assert normalize_whitespace("a\xa0b") == "a b"

    def test_collapses_spaces_and_tabs(self):
        assert normalize_whitespace("a   b\t\tc") == "a b c"

    def test_removes_zero_width_space(self):
        assert normalize_whitespace("a\u200bb") == "ab"

    def test_empty(self):
        assert normalize_whitespace("") == ""


class TestNormalizeNewlines:
    def test_windows_line_endings(self):
        assert normalize_newlines("a\r\nb") == "a\nb"

    def test_collapses_triple_blank_lines(self):
        result = normalize_newlines("a\n\n\n\nb")
        assert "\n\n\n" not in result

    def test_two_blank_lines_preserved(self):
        result = normalize_newlines("a\n\nb")
        assert result == "a\n\nb"


class TestRemoveBoilerplateLines:
    def test_removes_dang_nhap_line(self):
        text = "Điều 1. Quy định chung.\nĐăng nhập để xem thêm.\nĐiều 2. Hiệu lực."
        result = remove_boilerplate_lines(text)
        assert "Điều 1" in result
        assert "Điều 2" in result
        assert "Đăng nhập" not in result

    def test_keeps_clean_content(self):
        text = "Căn cứ Luật Tổ chức Chính phủ.\nĐiều 1. Phê duyệt đề án."
        assert remove_boilerplate_lines(text) == text

    def test_empty_input(self):
        assert remove_boilerplate_lines("") == ""


class TestRemoveDuplicateLines:
    def test_removes_consecutive_duplicates(self):
        text = "Điều 1\nĐiều 1\nĐiều 2"
        result = remove_duplicate_lines(text)
        assert result == "Điều 1\nĐiều 2"

    def test_keeps_non_consecutive_duplicates(self):
        text = "Điều 1\nĐiều 2\nĐiều 1"
        result = remove_duplicate_lines(text)
        assert result == text

    def test_empty_input(self):
        assert remove_duplicate_lines("") == ""


class TestCleanTextField:
    def test_none_returns_empty(self):
        assert clean_text_field(None) == ""

    def test_nan_returns_empty(self):
        assert clean_text_field("nan") == ""

    def test_full_pipeline(self):
        text = "Điều 1. Phê duyệt.\nĐăng nhập\nĐiều 2. Hiệu lực."
        result = clean_text_field(text)
        assert "Điều 1" in result
        assert "Điều 2" in result
        assert "Đăng nhập" not in result

    def test_collapses_nbsp(self):
        result = clean_text_field("a\xa0b")
        assert result == "a b"


class TestCleanSingleLineField:
    def test_removes_newlines(self):
        assert clean_single_line_field("Phạm\nMinh Chính") == "Phạm Minh Chính"

    def test_nan_returns_empty(self):
        assert clean_single_line_field("nan") == ""

    def test_none_returns_empty(self):
        assert clean_single_line_field(None) == ""


class TestCleanItem:
    def test_returns_new_dict(self):
        item = make_item()
        result = clean_item(item)
        assert result is not item

    def test_does_not_mutate_original(self):
        item = make_item(content_text="Đăng nhập\nĐiều 1.")
        original_content = item["content_text"]
        clean_item(item)
        assert item["content_text"] == original_content

    def test_cleans_content_text(self):
        item = make_item(content_text="Điều 1.\nĐăng nhập\nĐiều 2.")
        result = clean_item(item)
        assert "Đăng nhập" not in result["content_text"]

    def test_cleans_title(self):
        item = make_item(title="  Quyết định\xa0892  ")
        result = clean_item(item)
        assert result["title"] == "Quyết định 892"


# ===========================================================================
# normalizer.py
# ===========================================================================

class TestNormalizeEmpty:
    @pytest.mark.parametrize("v", [None, "", "nan", "None", "null", "N/A", "-", "—"])
    def test_null_like_values(self, v):
        assert normalize_empty(v) == ""

    def test_real_value_preserved(self):
        assert normalize_empty("892/QĐ-TTg") == "892/QĐ-TTg"

    def test_strips_whitespace(self):
        assert normalize_empty("  hello  ") == "hello"


class TestNormalizeDate:
    def test_iso_passthrough(self):
        assert normalize_date("2026-05-20") == "2026-05-20"

    def test_dmy_slash(self):
        assert normalize_date("20/05/2026") == "2026-05-20"

    def test_dmy_dash(self):
        assert normalize_date("20-05-2026") == "2026-05-20"

    def test_vietnamese_format(self):
        assert normalize_date("ngày 03 tháng 8 năm 2020") == "2020-08-03"

    def test_date_embedded_in_text(self):
        assert normalize_date("Ngày ban hành: 20/05/2026") == "2026-05-20"

    def test_empty_returns_empty(self):
        assert normalize_date("") == ""

    def test_null_like_returns_empty(self):
        assert normalize_date("nan") == ""

    def test_invalid_calendar_date_returns_raw(self):
        # 32/13/2026 is not a valid date — returned as-is
        result = normalize_date("32/13/2026")
        assert result != ""   # not empty; raw text kept


class TestNormalizeDocumentNumber:
    def test_strips_spaces_around_slash(self):
        assert normalize_document_number("892 / QĐ-TTg") == "892/QĐ-TTg"

    def test_collapses_internal_spaces(self):
        assert normalize_document_number("892  /  QĐ-TTg") == "892/QĐ-TTg"

    def test_empty_returns_empty(self):
        assert normalize_document_number("") == ""

    def test_clean_value_unchanged(self):
        assert normalize_document_number("892/QĐ-TTg") == "892/QĐ-TTg"


class TestNormalizeStatus:
    def test_active(self):
        assert normalize_status("Còn hiệu lực") == "active"

    def test_expired(self):
        assert normalize_status("Hết hiệu lực") == "expired"

    def test_not_yet_effective(self):
        assert normalize_status("Chưa có hiệu lực") == "not_yet_effective"

    def test_amended(self):
        assert normalize_status("Đã được sửa đổi bổ sung") == "amended"

    def test_corrected(self):
        assert normalize_status("Đính chính") == "corrected"

    def test_empty_returns_unknown(self):
        assert normalize_status("") == "unknown"

    def test_unrecognised_returns_unknown(self):
        assert normalize_status("Trạng thái không xác định") == "unknown"


class TestNormalizeField:
    def test_lowercases(self):
        assert normalize_field("Hành Chính") == "hành chính"

    def test_strips_trailing_punctuation(self):
        assert normalize_field("Tài chính;") == "tài chính"

    def test_collapses_whitespace(self):
        assert normalize_field("Tài  chính") == "tài  chính".replace("  ", " ")

    def test_empty_returns_empty(self):
        assert normalize_field("") == ""


class TestCheckDateOrder:
    def test_valid_same_day(self):
        assert check_date_order("2026-05-20", "2026-05-20") is True

    def test_valid_effective_after_issued(self):
        assert check_date_order("2026-05-20", "2026-06-01") is True

    def test_invalid_effective_before_issued(self):
        assert check_date_order("2026-05-20", "2026-05-01") is False

    def test_missing_issued_is_valid(self):
        assert check_date_order("", "2026-05-20") is True

    def test_missing_effective_is_valid(self):
        assert check_date_order("2026-05-20", "") is True

    def test_both_missing_is_valid(self):
        assert check_date_order("", "") is True


class TestNormalizeItem:
    def test_returns_new_dict(self):
        item = make_item()
        assert normalize_item(item) is not item

    def test_adds_status_normalized(self):
        item = make_item(status="Còn hiệu lực")
        result = normalize_item(item)
        assert result["status_normalized"] == "active"

    def test_adds_field_normalized(self):
        item = make_item(field="Hành Chính")
        result = normalize_item(item)
        assert result["field_normalized"] == "hành chính"

    def test_date_order_valid_true(self):
        item = make_item(issued_date="2026-05-20", effective_date="2026-05-20")
        result = normalize_item(item)
        assert result["date_order_valid"] is True

    def test_date_order_valid_false(self):
        item = make_item(issued_date="2026-05-20", effective_date="2026-01-01")
        result = normalize_item(item)
        assert result["date_order_valid"] is False

    def test_nan_dates_become_empty(self):
        item = make_item(issued_date="nan", effective_date=None)
        result = normalize_item(item)
        assert result["issued_date"] == ""
        assert result["effective_date"] == ""

    def test_date_normalised_from_dmy(self):
        item = make_item(issued_date="20/05/2026")
        result = normalize_item(item)
        assert result["issued_date"] == "2026-05-20"


# ===========================================================================
# deduplicator.py
# ===========================================================================

class TestQualityScore:
    def test_success_public_scores_higher(self):
        good = make_item(parse_status="success", content_access_status="public")
        bad = make_item(parse_status="partial", content_access_status="restricted_or_summary_only")
        assert quality_score(good) > quality_score(bad)

    def test_longer_content_scores_higher(self):
        short = make_item(content_text="x" * 100)
        long_ = make_item(content_text="x" * 5000)
        assert quality_score(long_) > quality_score(short)

    def test_with_attachments_scores_higher(self):
        no_att = make_item(attachments=[])
        with_att = make_item(attachments=[{"title": "Doc", "url": "/doc.pdf"}])
        assert quality_score(with_att) > quality_score(no_att)

    def test_score_is_non_negative(self):
        empty_item: dict = {}
        assert quality_score(empty_item) >= 0


class TestDeduplicateItems:
    def test_no_duplicates_returns_all(self):
        items = [
            make_item(source_url="https://example.com/a", document_number="1/QĐ"),
            make_item(source_url="https://example.com/b", document_number="2/QĐ"),
        ]
        kept, dupes = deduplicate_items(items)
        assert len(kept) == 2
        assert len(dupes) == 0

    def test_deduplicates_by_document_number(self):
        item_a = make_item(
            source_url="https://example.com/a",
            document_number="1/QĐ",
            parse_status="success",
            content_access_status="public",
            content_text="x" * 1000,
        )
        item_b = make_item(
            source_url="https://example.com/b",
            document_number="1/QĐ",   # same doc number
            parse_status="partial",
            content_access_status="restricted_or_summary_only",
            content_text="",
        )
        kept, dupes = deduplicate_items([item_a, item_b])
        assert len(kept) == 1
        assert len(dupes) == 1
        assert kept[0]["source_url"] == "https://example.com/a"

    def test_deduplicates_by_url_when_no_doc_number(self):
        item_a = make_item(
            source_url="https://example.com/same",
            document_number="",
            parse_status="success",
        )
        item_b = make_item(
            source_url="https://example.com/same",
            document_number="",
            parse_status="partial",
        )
        kept, dupes = deduplicate_items([item_a, item_b])
        assert len(kept) == 1
        assert len(dupes) == 1

    def test_keeps_higher_quality_item(self):
        low = make_item(
            source_url="https://example.com/x",
            document_number="5/QĐ",
            parse_status="partial",
            content_text="",
        )
        high = make_item(
            source_url="https://example.com/y",
            document_number="5/QĐ",
            parse_status="success",
            content_text="x" * 2000,
        )
        kept, _ = deduplicate_items([low, high])
        assert kept[0]["source_url"] == "https://example.com/y"

    def test_duplicate_report_has_correct_fields(self):
        item_a = make_item(document_number="1/QĐ", parse_status="success",
                           content_text="x" * 500)
        item_b = make_item(document_number="1/QĐ", parse_status="partial",
                           content_text="")
        _, dupes = deduplicate_items([item_a, item_b])
        assert len(dupes) == 1
        row = dupes[0]
        assert "dedup_key" in row
        assert "source_url" in row
        assert "kept_url" in row
        assert "quality_score" in row

    def test_empty_list(self):
        kept, dupes = deduplicate_items([])
        assert kept == []
        assert dupes == []