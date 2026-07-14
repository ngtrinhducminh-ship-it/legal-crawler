from __future__ import annotations

from utils.html_access_status import detect_html_access_status


def test_footer_usage_terms_alone_is_not_blocked():
    html = """
    <html>
      <body>
        <footer>Quy ước sử dụng</footer>
      </body>
    </html>
    """

    result = detect_html_access_status(html)

    assert result.status == "unknown_or_public"
    assert result.is_blocked is False


def test_strong_blocked_phrase_is_blocked():
    html = """
    <html>
      <body>
        <h1>Thông báo tạm chặn chức năng xem và tải dữ liệu văn bản</h1>
        <p>hoạt động truy cập/tải dữ liệu bất thường vượt giới hạn cho phép</p>
      </body>
    </html>
    """

    result = detect_html_access_status(html)

    assert result.status == "blocked_or_restricted"
    assert result.is_blocked is True
    assert result.matched_patterns
