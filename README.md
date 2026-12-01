# Truyện AI

Ứng dụng Windows để chuyển truyện chữ thành video truyện tranh có lời đọc. Mỗi bộ có văn bản, tiến độ, thư viện bối cảnh và mẫu nhân vật riêng. Web Studio dùng Codex để đọc, viết, kiểm định, chuẩn bị prompt và tạo ảnh. Bạn cũng có thể xuất prompt cùng ảnh tham chiếu để dùng công cụ khác.

**Tiếp quản dự án** · [Bắt đầu từ tài liệu bàn giao](docs/ban-giao.md). Để mở lại công việc đang làm trên máy khác, chuyển bản sao `data/` cùng mã nguồn. [Cách sao lưu và khôi phục](docs/van-hanh.md#sao-lưu-và-khôi-phục-dữ-liệu).

## Mở app

Chạy từ PowerShell trong thư mục dự án.

```powershell
.\scripts\setup.ps1
.\scripts\run.ps1 doctor
.\scripts\run.ps1 web --open
```

Tùy chọn `-VieNeu` thêm giọng Ngọc Huyền và Quỳnh Anh chạy trên máy. Tùy chọn `-Voice` cài Piper. Bạn cũng có thể nhập WAV, MP3 hoặc M4A đã tạo bên ngoài. Ứng dụng desktop mở bằng `.\scripts\run.ps1 gui`. [Cài đặt và khởi chạy](docs/van-hanh.md#cài-đặt-và-khởi-chạy).

## Web Studio

Mở `http://127.0.0.1:8765/` trên máy chạy app. Studio hiển thị hai flow, cho phép chạy toàn luồng hoặc từng bước, chỉnh kịch bản, prompt và xem các phiên bản MP4. Dùng nút **ChatGPT** để kết nối Codex. [Hướng dẫn Web Studio](docs/web-studio.md).

## Chạy bằng PowerShell

```powershell
.\scripts\flow-01-ca-bo.ps1 -Story hac-am-tay-du -LocalPrompts
.\scripts\flow-02-tung-chuong.ps1 -Story hac-am-tay-du -Chapter 1 -LocalPrompts
```

Lệnh đầu chọn chương cần tiếp tục theo bộ. Lệnh sau mở đúng chương được chỉ định. Hai script báo các bước chờ duyệt và xuất video ẩn nhãn trên hình khi ảnh và tiếng đã đủ. [Flow 1 và mục lục](flow-01-ca-bo.md) · [Flow 2 và lệnh cho từng bước](flow-02-tung-chuong.md).

## Dựng một chương

1. **Thêm bộ** và **Nhập chương** từ tệp UTF-8. Phong cách của bộ được dùng khi chuẩn bị prompt ảnh.
2. **Dựng và kiểm định kịch bản**. App tách chương thành các đoạn, gọi từng vai Codex rồi lưu kết quả. Sửa lời hoặc cảnh ở panel **Kịch bản**. Xem báo cáo ở bước **Kiểm định** trước khi duyệt.
3. **Chuẩn bị và duyệt hình**. Duyệt mẫu nhân vật, dựng ảnh chuẩn theo cụm cảnh rồi tạo khung. Studio hiển thị ảnh tham chiếu, cảnh báo về hình và prompt sửa đề xuất.
4. Trong bước ảnh, chọn **Tạo trong Studio** hoặc **Dùng AI khác** để tải prompt và ảnh tham chiếu rồi nhập kết quả. Duyệt theo đúng mã khung.
5. Ở **Giọng đọc**, chọn và nghe thử giọng cho bộ hoặc từng vai. Dùng chế độ **Chờ nhập tệp** nếu làm tiếng bằng Vbee. Chạy **Dựng video**, xem bản dựng rồi bấm **Duyệt bản dựng và bàn giao**.

## Bản thử Hắc Ám Tây Du

[Bản dựng lại Chương 1](docs/thu-nghiem-chuong-01.md) có 18 cảnh với nhãn **Hiện tại**, **Hồi tưởng** và **Suy nghĩ**, dùng giọng **Ngọc Huyền của VieNeu**. Nghe cùng một câu với [Ngọc Huyền](examples/hac-am-tay-du/voice-previews/vieneu-ngoc-huyen.wav) và [Quỳnh Anh](examples/hac-am-tay-du/voice-previews/vieneu-quynh-anh.wav).

## Dự án và tài liệu

| Đường dẫn | Nội dung |
| --- | --- |
| [flow-01-ca-bo.md](flow-01-ca-bo.md) | Điều phối nhiều bộ, hồ sơ chuẩn và bàn giao giữa các chương |
| [flow-02-tung-chuong.md](flow-02-tung-chuong.md) | Trình tự sản xuất một chương |
| [docs/ban-giao.md](docs/ban-giao.md) | Hạng mục bàn giao và kiểm tra khi nhận |
| [docs/van-hanh.md](docs/van-hanh.md) | Cài đặt, Git bundle, sao lưu, khôi phục và chẩn đoán |
| [docs/huong-dan.md](docs/huong-dan.md) | Lệnh CLI, ảnh, giọng và xuất video |
| [docs/kien-truc.md](docs/kien-truc.md) | Agent, giao diện, schema, lưu trữ và hướng dẫn sửa mã |
| [docs/thu-nghiem-chuong-01.md](docs/thu-nghiem-chuong-01.md) | Đầu vào, ảnh mẫu và kết quả chạy Chương 1 |
| `src/truyen_ai/` | Mã app, CLI, điều phối, dữ liệu và xử lý media |
| `.agents/skills/` | Bốn skill theo vai của Codex |
| `examples/hac-am-tay-du/` | Văn bản diễn ý và tranh mẫu dùng cho phép thử |
| `data/` | SQLite, kịch bản, công việc, ảnh, giọng và các bản xuất |
| `.runtime/` | Python và phụ thuộc được cài trong dự án |

## Kiểm tra

```powershell
.\scripts\run.ps1 doctor
.\.runtime\venv\Scripts\python.exe -m unittest discover -s tests -v
```

Bộ kiểm thử dùng dữ liệu mẫu trong thư mục tạm. Chạy Codex thật và xuất chương thử được ghi riêng trong tài liệu thử nghiệm.
