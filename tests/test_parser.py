"""
tests/test_parser.py — Parser tests for legal_document_parser.py

Focused on the effective_date extraction bug fix:
a date that appears only in the document body (e.g. "áp dụng từ ngày 26/11/2014")
must never be used as the document's effective_date. effective_date is taken
only from scoped metadata (table rows or definition lists), and a Công văn must
never keep an effective_date earlier than its issued_date.

No network calls, no filesystem access. Run with:
    python3 -m pytest tests/test_parser.py -v
"""

import sys
from pathlib import Path

# Allow running from the project root without installing the package
sys.path.insert(0, str(Path(__file__).parent.parent))

from bs4 import BeautifulSoup

from parsers.legal_document_parser import (
    find_effective_date,
    is_cong_van,
    parse_legal_document,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_soup(html: str) -> BeautifulSoup:
    return BeautifulSoup(html, "html.parser")


# A long, realistic legal body so pages classify as public rather than
# too-short. It deliberately contains an OLD date inside a broad
# "áp dụng từ ngày ..." phrase that must NOT be picked up as effective_date.
def cong_van_body(old_date: str = "26/11/2014") -> str:
    return (
        "Kính gửi: Cục Hải quan các tỉnh, thành phố. "
        "Trả lời về thuế giá trị gia tăng máy móc, thiết bị nông nghiệp. "
        f"Theo hướng dẫn cũ, mặt hàng được áp dụng từ ngày {old_date} "
        "theo quy định trước đây. Nay Tổng cục Hải quan hướng dẫn như sau. "
    ) * 6


def cong_van_html(
    *,
    issued: str = "09/07/2015",
    effective_metadata: str = "Đang cập nhật",
    old_body_date: str = "26/11/2014",
    title: str = (
        "Công văn 6289/TCHQ-TXNK của Tổng cục Hải quan về việc thuế giá trị "
        "gia tăng máy móc, thiết bị chuyên dùng cho nông nghiệp"
    ),
) -> str:
    """Build a Công văn detail page with metadata in a table plus a body date."""
    return f"""
    <html><head><title>Công văn</title></head><body>
      <h1>{title}</h1>
      <table>
        <tr><td>Số hiệu:</td><td>6289/TCHQ-TXNK</td></tr>
        <tr><td>Loại văn bản:</td><td>Công văn</td></tr>
        <tr><td>Cơ quan ban hành:</td><td>Tổng cục Hải quan</td></tr>
        <tr><td>Ngày ban hành:</td><td>{issued}</td></tr>
        <tr><td>Ngày có hiệu lực:</td><td>{effective_metadata}</td></tr>
        <tr><td>Tình trạng hiệu lực:</td><td>Không xác định</td></tr>
      </table>
      <div class="content">{cong_van_body(old_body_date)}</div>
    </body></html>
    """


# ===========================================================================
# 1. is_cong_van
# ===========================================================================

class TestIsCongVan:
    def test_true_when_title_contains_cong_van(self):
        assert is_cong_van("Công văn 6289/TCHQ-TXNK", "") is True

    def test_true_when_doc_type_contains_cong_van(self):
        assert is_cong_van("Some title", "Công văn") is True

    def test_false_for_nghi_dinh(self):
        assert is_cong_van("Nghị định 15/2026/NĐ-CP", "Nghị định") is False


# ===========================================================================
# 2. find_effective_date
# ===========================================================================

class TestFindEffectiveDate:
    def test_extracts_from_table_metadata(self):
        html = (
            "<table>"
            "<tr><td>Ngày có hiệu lực:</td><td>15/03/2026</td></tr>"
            "</table>"
        )
        soup = make_soup(html)
        assert find_effective_date(soup, soup.get_text("\n")) == "2026-03-15"

    def test_extracts_from_definition_list_metadata(self):
        html = (
            "<dl>"
            "<dt>Ngày có hiệu lực</dt><dd>20/01/2026</dd>"
            "</dl>"
        )
        soup = make_soup(html)
        assert find_effective_date(soup, soup.get_text("\n")) == "2026-01-20"

    def test_returns_empty_when_no_metadata(self):
        html = "<html><body><p>Không có thông tin hiệu lực.</p></body></html>"
        soup = make_soup(html)
        assert find_effective_date(soup, soup.get_text("\n")) == ""


# ===========================================================================
# 3. parse_legal_document integration tests
# ===========================================================================

class TestParseLegalDocumentEffectiveDate:
    def test_cong_van_never_keeps_invalid_effective_date(self):
        """
        A Công văn must end up with effective_date == "" in both situations:
        (a) the older date is only in the body ('áp dụng từ ngày 26/11/2014',
            metadata = 'Đang cập nhật'); and
        (b) metadata itself wrongly gives an effective date earlier than issued.
        """
        # (a) body date, metadata says "Đang cập nhật"
        html_a = cong_van_html(issued="09/07/2015", effective_metadata="Đang cập nhật")
        item_a = parse_legal_document(html_a, "https://luatvietnam.vn/cong-van-6289.html")
        assert item_a["issued_date"] == "2015-07-09"
        assert item_a["effective_date"] == ""

        # (b) metadata effective date predates issued date → must be cleared
        html_b = cong_van_html(issued="09/07/2015", effective_metadata="26/11/2014")
        item_b = parse_legal_document(html_b, "https://luatvietnam.vn/cong-van-bad.html")
        assert item_b["effective_date"] == ""

    def test_non_cong_van_keeps_valid_effective_metadata(self):
        """A Nghị định with explicit metadata keeps its effective_date."""
        html = f"""
        <html><head><title>ND</title></head><body>
          <h1>Nghị định 15/2026/NĐ-CP về đất đai</h1>
          <table>
            <tr><td>Số hiệu:</td><td>15/2026/NĐ-CP</td></tr>
            <tr><td>Loại văn bản:</td><td>Nghị định</td></tr>
            <tr><td>Ngày ban hành:</td><td>01/03/2026</td></tr>
            <tr><td>Ngày có hiệu lực:</td><td>15/03/2026</td></tr>
          </table>
          <div class="content">Căn cứ Luật Đất đai. Điều 1. Quy định chung. {"x" * 800}</div>
        </body></html>
        """
        item = parse_legal_document(html, "https://luatvietnam.vn/nghi-dinh-15.html")
        assert item["issued_date"] == "2026-03-01"
        assert item["effective_date"] == "2026-03-15"

    def test_broad_ap_dung_body_phrase_is_ignored(self):
        """'áp dụng từ ngày 01/01/2019' in the body, no metadata → effective_date empty."""
        html = """
        <html><head><title>TT</title></head><body>
          <h1>Thông tư 10/2020/TT-BTC</h1>
          <table>
            <tr><td>Số hiệu:</td><td>10/2020/TT-BTC</td></tr>
            <tr><td>Loại văn bản:</td><td>Thông tư</td></tr>
            <tr><td>Ngày ban hành:</td><td>01/02/2020</td></tr>
          </table>
          <div class="content">Căn cứ Luật. Điều 1. Thông tư này áp dụng từ ngày 01/01/2019
          cho các đối tượng cũ. """ + ("Nội dung chi tiết. " * 60) + """</div>
        </body></html>
        """
        item = parse_legal_document(html, "https://luatvietnam.vn/thong-tu-10.html")
        assert item["effective_date"] == ""