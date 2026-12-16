# Bàn giao Truyện AI Studio v8.0

**Bản ứng dụng 8.0.0 · 16/12/2026 · mã ứng dụng `f1bb2ea` · nhánh nhận `studio-v8`**

Studio chuyển văn bản tiếng Việt thành kịch bản, tranh theo lời đọc, giọng và video có phụ đề. Bản bàn giao dành cho người vận hành Windows, biên tập viên, người quản trị dữ liệu, lập trình viên và người duyệt đầu ra. Đây là điểm vào cho mã v8. Các bài thử nghiệm v2, hướng dẫn máy GPU của nhánh cũ và ảnh minh họa giao diện cũ chỉ còn giá trị đối chiếu lịch sử.

## Trong 15 phút đầu

1. Ghi lại commit vừa nhận, thư mục mã, thư mục dữ liệu và người giữ bản sao sạch. Kiểm tra `git merge-base --is-ancestor f1bb2ea HEAD` trả mã 0 khi có đầy đủ lịch sử. Commit tài liệu nằm sau commit ứng dụng.
2. Đối chiếu [release notes](../../RELEASE_NOTES.md). Cần đúng nhánh `studio-v8`. Tên phiên bản hiển thị vẫn là 8.0.0 ở nhiều commit khác nhau. Không lấy tên thư mục hoặc tên sản phẩm làm bằng chứng.
3. Mở [cài đặt](01-cai-dat.md) và chạy trên dữ liệu thử rỗng. Nếu nhận lại bộ đang làm, đọc [sao lưu và phục hồi](06-du-lieu-va-khoi-phuc.md) trước khi trỏ tới bản sao. Tuyệt đối tránh mở hai máy chủ cùng ghi vào một cây dữ liệu.
4. Xác nhận ba việc độc lập. Có mã nguồn đủ, có dữ liệu được cấp quyền và có quyền sử dụng dịch vụ. Clone Git chỉ đáp ứng phần mã.
5. Kiểm tra [bảng nghiệm thu](09-nghiem-thu.md). Người giao và người nhận ký trên bản riêng. Không đưa khóa, đường dẫn tài khoản cá nhân, bản thảo hay danh sách liên hệ vào Git.

## Đường đọc theo nhiệm vụ

| Người nhận | Đọc trước | Kết quả cần làm được |
|---|---|---|
| Chủ dự án | [Release notes](../../RELEASE_NOTES.md), [nghiệm thu](09-nghiem-thu.md) | Nắm phạm vi, rủi ro, chốt ai duyệt hình và xuất bản |
| Vận hành | [Máy mới](01-cai-dat.md), [quy trình](02-van-hanh.md), [xử lý sự cố](08-su-co.md) | Khởi động, dừng an toàn, tiếp tục đúng bước |
| Biên tập | [Biên kịch và World Bible](03-bien-kich-world-bible.md), [hình và tiếng](04-hinh-va-tieng.md) | Phân biệt nguồn, sửa một lỗi, xem lại trước voice |
| Kỹ thuật | [Kiến trúc](05-kien-truc.md), [dữ liệu](06-du-lieu-va-khoi-phuc.md), [API và tích hợp](07-api.md) | Lần theo một lần bấm đến tệp lưu và kiểm tra phiên bản |
| QA và phát hành | [Nghiệm thu](09-nghiem-thu.md), [bảo trì](10-bao-tri.md), [mốc phát hành](../../RELEASE_NOTES.md) | Tái hiện lỗi trên bản sao, đánh giá ảnh hưởng, khôi phục |
| Người phụ trách ca kế tiếp | Phiếu hiện trạng chuyển riêng và [mẫu giao ca](11-giao-ca.md) | Nhận diện chương đang chạy, điểm tiếp tục, giới hạn ngân sách |

## Tra cứu triển khai

- [Danh mục mã và prompt](12-ma-nguon.md) xác định tệp, đầu mối gọi và mẫu lệnh.
- [Danh mục API](13-bang-api.md) liệt kê từng đường dẫn và vị trí xử lý. [Các lệnh CLI](14-cli.md) lấy trực tiếp từ bộ phân tích tham số.
- [Lược đồ SQLite](15-sqlite.md) tách dữ liệu dự án, nhật ký, bộ nhớ và chỉ mục sách.
- [Danh mục kiểm thử](16-kiem-thu.md) tra theo tệp, lớp và tên ca. [Công cụ kiểm tra bản sao](kiem_tra_ban_sao.py) chạy bằng Python chuẩn trên bản sao đã dừng.
- [Tài liệu Web](../web-studio.md) và [World Bible](../world-bible.md) bổ sung các thao tác chi tiết. Khi tài liệu cũ mô tả batch song song, cần xác định đang dùng nút nào và kế hoạch có `continuity` hay chưa.

## Phạm vi chuyển giao

| Thành phần | Git | Bàn giao ngoài Git |
|---|---|---|
| Mã ứng dụng, web, prompt, bộ kỹ năng chạy lúc tạo nội dung, scripts, kiểm thử, cấu hình phụ thuộc | Có | Có thể chuyển bằng Git bundle nếu máy đích ngoại tuyến |
| Truyện, chương, bản duyệt, lịch sử, world bible, hình, voice, video, nhật ký sử dụng | Không | Chuyển cả `data` sau khi ngừng ghi và xác minh bản sao |
| Bản tự xuất, báo cáo và tệp chuyển thủ công | Không | Kiểm kê `outputs` và nơi lưu bổ sung. Tách bản cần bàn giao khỏi tệp thử |
| Python, model giọng, DLL, công cụ, cache, trạng thái đăng nhập | Không | Cài lại phụ thuộc. Chỉ chuyển tài sản được phép. Đăng nhập lại |
| Tài khoản, API key, token, ngân sách | Không | Người nhận tự cấu hình bằng tài khoản được cấp quyền |
| EPUB gốc, giấy phép, quyền với tranh và giọng | Không mặc định | Chủ sở hữu giao riêng và xác nhận phạm vi sử dụng |

**Khi tài liệu khác hiện trạng**, đối chiếu đúng commit, `GET /api/active-jobs`, `GET /api/view` và bản đã lưu. Một file còn trên đĩa có thể thuộc phiên bản cũ. Không ép đổi cờ duyệt trong JSON. Các tên tệp trong bộ tài liệu tính từ gốc checkout hoặc từ thư mục chương được nêu rõ. Các ví dụ mã dùng tên truyện giả `bo-mau`. Thay giá trị trước khi thực thi.

## Tạo lại sổ tay ngoại tuyến

Bản Markdown trên Git là bản để chỉnh sửa. Để ghép thành một tệp HTML, dùng Python 3.12 và `markdown-it-py==4.3.0` trong **môi trường tài liệu riêng**. Ví dụ sau chạy ở gốc repo với Python Launcher trên Windows. Nếu máy có sẵn interpreter phù hợp, có thể dùng đường dẫn đó thay `py -3.12`. Chỉ bước cài thư viện cần tải gói. Trình tạo chỉ đọc tài liệu và mã công cụ kiểm tra bản sao, không mở Studio.

```powershell
py -3.12 -m venv .runtime\doc-tools
$DocsPython = '.\.runtime\doc-tools\Scripts\python.exe'
& $DocsPython -m pip install markdown-it-py==4.3.0
& $DocsPython -B .\docs\ban-giao-v8\tao_so_tay.py .\outputs\So-tay-ban-giao-v8.html
```

Chọn tên đầu ra mới cho mỗi lần tạo vì lệnh không ghi đè. Mở bằng trình duyệt cục bộ. Ô tìm kiếm lọc mục theo nội dung tiếng Việt có dấu hoặc không dấu. Chọn mục rồi dùng Ctrl+F để đến từ cụ thể. Tệp chứa cả tài liệu đối chiếu Web và World Bible, các tham chiếu cũ ngoài bộ này cần tra trong repo. Khi cập nhật mã, kiểm lại các danh mục 12–16 và kết quả kiểm thử trước khi ghép vì lệnh chỉ dựng HTML từ tệp hiện có.
