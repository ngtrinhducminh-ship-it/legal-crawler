# Local Source Discovery Report

Generated at: `2026-07-02T10:02:19`

## Purpose

This report uses a locally saved LuatVietnam homepage HTML sample to identify the major source types available on the website. No live web requests are made during this stage. The goal is to support Task 1 by showing that the database model is designed for multiple legal content types, not only legal documents.

## Input

- Local HTML sample: `data/archive_reader_sample.html`
- Extracted text: `data/local_html_outputs/archive_reader_sample.txt`
- Extracted links: `data/local_html_outputs/archive_reader_sample_links.csv`
- Classified links: `data/local_html_outputs/local_source_discovery_links.csv`

## Overall counts

- Unique links classified: **342**

## Source type coverage

| Source type | Label | Count |
|---|---:|---:|
| `other` | Nguồn khác | 135 |
| `legal_document` | Văn bản pháp luật | 122 |
| `legal_news` | Tin pháp luật / tin văn bản mới | 52 |
| `standard` | Tiêu chuẩn | 16 |
| `technical_regulation` | Quy chuẩn kỹ thuật | 15 |
| `legal_consulting_or_qna` | Tư vấn luật / hỏi đáp pháp luật | 2 |

## Link role summary

| Source type | Link role | Count |
|---|---|---:|
| `legal_consulting_or_qna` | `listing_or_static_page` | 2 |
| `legal_document` | `detail_or_article_page` | 113 |
| `legal_document` | `listing_or_static_page` | 9 |
| `legal_news` | `detail_or_article_page` | 33 |
| `legal_news` | `listing_or_static_page` | 19 |
| `other` | `detail_or_article_page` | 75 |
| `other` | `listing_or_static_page` | 39 |
| `other` | `other` | 14 |
| `other` | `category_or_homepage` | 7 |
| `standard` | `detail_or_article_page` | 14 |
| `standard` | `listing_or_static_page` | 2 |
| `technical_regulation` | `detail_or_article_page` | 14 |
| `technical_regulation` | `listing_or_static_page` | 1 |

## Sample links by source type

### `legal_document` — Văn bản pháp luật

| Text | URL | Role |
|---|---|---|
| Văn bản mới | https://luatvietnam.vn/van-ban-moi.html | `listing_or_static_page` |
| Tra cứu văn bản | https://luatvietnam.vn/van-ban/tim-van-ban.html | `listing_or_static_page` |
| Văn bản luật Việt Nam | https://luatvietnam.vn/van-ban-luat-viet-nam.html | `listing_or_static_page` |
| Văn bản UBND | https://luatvietnam.vn/van-ban-uy-ban-nhan-dan.html | `listing_or_static_page` |
| Công văn | https://luatvietnam.vn/cong-van.html | `listing_or_static_page` |
| Văn bản hợp nhất | https://luatvietnam.vn/van-ban-hop-nhat.html | `listing_or_static_page` |
| Dự thảo | https://luatvietnam.vn/du-thao.html | `listing_or_static_page` |
| Tìm nâng cao | https://luatvietnam.vn/van-ban/tim-van-ban.html?AdvancedSearch=1 | `listing_or_static_page` |
| 👉 Trải nghiệm: Tìm kiếm văn bản thông minh (Beta) NEW | https://luatvietnam.vn/van-ban/tim-kiem.html | `listing_or_static_page` |
| Thông tư 29/2026/TT-NHNN của Ngân hàng Nhà nước Việt Nam sửa đổi, bổ sung một số điều của Thông tư 39/2016/TT-NHNN quy định về hoạt động cho vay của tổ chức tín | https://luatvietnam.vn/tai-chinh/thong-tu-29-2026-tt-nhnn-sua-doi-thong-tu-39-2016-ve-cho-vay-cua-to-chuc-tin-dung-439082-d1.html | `detail_or_article_page` |

### `standard` — Tiêu chuẩn

| Text | URL | Role |
|---|---|---|
| Tiêu chuẩn Việt Nam | https://luatvietnam.vn/tieu-chuan-viet-nam.html | `listing_or_static_page` |
| Tiêu chuẩn | https://luatvietnam.vn/goi-dich-vu/goi-tra-cuu-tieu-chuan.html | `listing_or_static_page` |
| Thông tư 25/2026/TT-BYT của Bộ Y tế sửa đổi, bổ sung một số điều của Thông tư 01/2013/TT-BYT hướng dẫn thực hiện quản lý chất lượng xét nghiệm tại cơ sở khám bệ | https://luatvietnam.vn/y-te/thong-tu-25-2026-tt-byt-sua-doi-bo-sung-quan-ly-chat-luong-xet-nghiem-va-tieu-chuan-suc-khoe-439192-d1.html | `detail_or_article_page` |
| Tổng quan | https://luatvietnam.vn/y-te/thong-tu-25-2026-tt-byt-sua-doi-bo-sung-quan-ly-chat-luong-xet-nghiem-va-tieu-chuan-suc-khoe-439192-d1.html#tomtat | `detail_or_article_page` |
| VB liên quan | https://luatvietnam.vn/y-te/thong-tu-25-2026-tt-byt-sua-doi-bo-sung-quan-ly-chat-luong-xet-nghiem-va-tieu-chuan-suc-khoe-439192-d1.html#lienquan | `detail_or_article_page` |
| Hiệu lực | https://luatvietnam.vn/y-te/thong-tu-25-2026-tt-byt-sua-doi-bo-sung-quan-ly-chat-luong-xet-nghiem-va-tieu-chuan-suc-khoe-439192-d1.html#hieuluc | `detail_or_article_page` |
| Lược đồ | https://luatvietnam.vn/y-te/thong-tu-25-2026-tt-byt-sua-doi-bo-sung-quan-ly-chat-luong-xet-nghiem-va-tieu-chuan-suc-khoe-439192-d1.html#luocdo | `detail_or_article_page` |
| Tiếng Anh | https://luatvietnam.vn/y-te/thong-tu-25-2026-tt-byt-sua-doi-bo-sung-quan-ly-chat-luong-xet-nghiem-va-tieu-chuan-suc-khoe-439192-d1.html#tienganh | `detail_or_article_page` |
| Tải về | https://luatvietnam.vn/y-te/thong-tu-25-2026-tt-byt-sua-doi-bo-sung-quan-ly-chat-luong-xet-nghiem-va-tieu-chuan-suc-khoe-439192-d1.html#taive | `detail_or_article_page` |
| Thông tư 41/2026/TT-BGDĐT của Bộ Giáo dục và Đào tạo quy định tiêu chuẩn, quy trình biên soạn, chỉnh sửa và thẩm định tài liệu giáo dục địa phương | https://luatvietnam.vn/giao-duc/thong-tu-41-2026-tt-bgddt-tieu-chuan-va-quy-trinh-bien-soan-tai-lieu-giao-duc-dia-phuong-435174-d1.html | `detail_or_article_page` |

### `technical_regulation` — Quy chuẩn kỹ thuật

| Text | URL | Role |
|---|---|---|
| Quy chuẩn Việt Nam | https://luatvietnam.vn/quy-chuan-viet-nam.html | `listing_or_static_page` |
| Quy chuẩn kỹ thuật quốc gia sửa đổi 01:2026 QCVN 04:2021/BXD Nhà chung cư | https://luatvietnam.vn/dat-dai/qcvn-042021-bxd-sd12026-quy-chuan-ky-thuat-quoc-gia-sua-doi-nha-chung-cu-437975-d3.html | `detail_or_article_page` |
| Tổng quan | https://luatvietnam.vn/dat-dai/qcvn-042021-bxd-sd12026-quy-chuan-ky-thuat-quoc-gia-sua-doi-nha-chung-cu-437975-d3.html#tomtat | `detail_or_article_page` |
| Nội dung | https://luatvietnam.vn/dat-dai/qcvn-042021-bxd-sd12026-quy-chuan-ky-thuat-quoc-gia-sua-doi-nha-chung-cu-437975-d3.html#noidung | `detail_or_article_page` |
| Lược đồ | https://luatvietnam.vn/dat-dai/qcvn-042021-bxd-sd12026-quy-chuan-ky-thuat-quoc-gia-sua-doi-nha-chung-cu-437975-d3.html#luocdo | `detail_or_article_page` |
| Quy chuẩn liên quan | https://luatvietnam.vn/dat-dai/qcvn-042021-bxd-sd12026-quy-chuan-ky-thuat-quoc-gia-sua-doi-nha-chung-cu-437975-d3.html#lienquan | `detail_or_article_page` |
| Tải về | https://luatvietnam.vn/dat-dai/qcvn-042021-bxd-sd12026-quy-chuan-ky-thuat-quoc-gia-sua-doi-nha-chung-cu-437975-d3.html#taive | `detail_or_article_page` |
| Quy chuẩn kỹ thuật quốc gia QCVN 11:2026/BCA Thiết bị camera giám sát sử dụng giao thức Internet - Các yêu cầu an ninh mạng cơ bản | https://luatvietnam.vn/an-ninh-quoc-gia/qcvn-112026-bca-thiet-bi-camera-giam-sat-yeu-cau-an-ninh-mang-434447-d3.html | `detail_or_article_page` |
| Quy chuẩn liên quan | https://luatvietnam.vn/an-ninh-quoc-gia/qcvn-112026-bca-thiet-bi-camera-giam-sat-yeu-cau-an-ninh-mang-434447-d3.html#lienquan | `detail_or_article_page` |
| Quy chuẩn kỹ thuật quốc gia QCVN 12:2026/BCA An ninh mạng cho hệ thống thông tin lưu trữ tài liệu điện tử trong các cơ quan đảng, Nhà nước | https://luatvietnam.vn/hanh-chinh/qcvn-122026-bca-an-ninh-mang-cho-he-thong-thong-tin-luu-tru-tai-lieu-dien-tu-434444-d3.html | `detail_or_article_page` |

### `legal_news` — Tin pháp luật / tin văn bản mới

| Text | URL | Role |
|---|---|---|
| Tin văn bản mới | https://luatvietnam.vn/tin-van-ban-moi-c186-article.html | `listing_or_static_page` |
| Tin pháp luật | https://luatvietnam.vn/tin-phap-luat.html | `listing_or_static_page` |
| Hành chính | https://luatvietnam.vn/tin-phap-luat/quy-dinh-moi-nhat-ve-hanh-chinh-c570-article.html | `listing_or_static_page` |
| Thuế - Phí | https://luatvietnam.vn/tin-phap-luat/thue-phi-le-phi-c565-article.html | `listing_or_static_page` |
| Đất đai - Nhà ở | https://luatvietnam.vn/tin-phap-luat/dat-dai-nha-o-c567-article.html | `listing_or_static_page` |
| Bảo hiểm | https://luatvietnam.vn/tin-phap-luat/quy-dinh-ve-bao-hiem-c563-article.html | `listing_or_static_page` |
| Cán bộ - Công chức | https://luatvietnam.vn/tin-phap-luat/quy-dinh-moi-nhat-ve-can-bo-cong-chuc-c566-article.html | `listing_or_static_page` |
| Lao động | https://luatvietnam.vn/tin-phap-luat/lao-dong-tien-luong-c562-article.html | `listing_or_static_page` |
| Dân sự | https://luatvietnam.vn/tin-phap-luat/quy-dinh-moi-nhat-ve-dan-su-c568-article.html | `listing_or_static_page` |
| Giao thông | https://luatvietnam.vn/tin-phap-luat/giao-thong-c863-article.html | `listing_or_static_page` |

### `legal_consulting_or_qna` — Tư vấn luật / hỏi đáp pháp luật

| Text | URL | Role |
|---|---|---|
| Luật sư tư vấn | https://luatvietnam.vn/luat-su-tu-van.html | `listing_or_static_page` |
| Hỏi đáp cùng chuyên gia | https://luatvietnam.vn/dat-cau-hoi-tu-van.html | `listing_or_static_page` |

## Interpretation

The local homepage sample confirms that LuatVietnam exposes multiple legal content groups relevant to the required database scope, including legal documents, standards, technical regulations, legal news, and legal consulting/Q&A-style sections. The current implemented parser covers `legal_document`; the unified schema and source type registry provide the extension path for the remaining source types.
