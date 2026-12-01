# Truyện AI

Ứng dụng Windows để chuyển truyện chữ thành video truyện tranh có lời đọc. Mỗi bộ có văn bản, tiến độ, thư viện bối cảnh và mẫu nhân vật riêng. Web Studio dùng Codex để đọc, viết, kiểm định, chuẩn bị prompt và tạo ảnh. Bạn cũng có thể xuất prompt cùng ảnh tham chiếu để dùng công cụ khác.

## Mở app

Từ PowerShell trong thư mục dự án:

```powershell
.\scripts\setup.ps1 -Voice -VieNeu
.\scripts\run.ps1
```

Máy đã chạy bước cài đặt có thể mở app bằng lệnh thứ hai. Tùy chọn `-VieNeu` thêm giọng Ngọc Huyền và Quỳnh Anh chạy trên máy. Tùy chọn `-Voice` cài Piper. Bạn cũng có thể nhập âm thanh từ Vbee hoặc tệp WAV, MP3 và M4A. Codex dùng tài khoản đăng nhập trong CLI. Kiểm tra bằng `codex login status` và đăng nhập bằng `codex login` khi cần.

## Web Studio

```powershell
.\scripts\run.ps1 web --open
```

Web Studio hiển thị hai flow, chạy toàn luồng hoặc từng bước, mở studio theo việc và xem các phiên bản MP4. Dùng nút ChatGPT để kết nối Codex. [Hướng dẫn Web Studio](docs/web-studio.md).

## Chạy bằng PowerShell

```powershell
.\scripts\flow-01-ca-bo.ps1 -Story hac-am-tay-du -LocalPrompts
.\scripts\flow-02-tung-chuong.ps1 -Story hac-am-tay-du -Chapter 1 -LocalPrompts
```

Lệnh đầu chọn chương cần tiếp tục theo bộ. Lệnh sau mở đúng chương được chỉ định. Hai script báo các bước chờ duyệt và xuất video ẩn nhãn trên hình khi ảnh và tiếng đã đủ. [Flow 1 và mục lục](flow-01-ca-bo.md) · [Flow 2 và lệnh cho từng bước](flow-02-tung-chuong.md).

## Dựng một chương

1. **Thêm bộ** và **Nhập chương** từ tệp UTF-8. Phong cách của bộ được dùng khi chuẩn bị prompt ảnh.
2. **Dựng và kiểm định kịch bản**. App tách chương thành các đoạn, gọi từng vai Codex rồi lưu kết quả. Xem ghi chú ở tab **Kịch bản**. Nếu cần sửa, mở `script.json`, chỉnh cảnh và bấm **Kiểm định lại**.
3. **Chuẩn bị và duyệt hình**. Duyệt mẫu nhân vật, dựng ảnh chuẩn theo cụm cảnh rồi tạo khung. Studio hiển thị ảnh tham chiếu, cảnh báo về hình và prompt sửa đề xuất.
4. Trong tab **Hình ảnh · Gemini**, chọn công việc, mở bộ tệp để lấy prompt và ảnh mẫu, rồi tạo ảnh trong Gemini Apps. Tải ảnh về và nhập, duyệt theo đúng mã khung. App lưu nguồn ảnh theo lượt nhập.
5. Trong tab **Giọng và video**, nghe thử và gán giọng cho cả bộ hoặc từng vai. Chọn tạo giọng trên máy hoặc dùng hàng **Vbee · HN-Ngọc Huyền** để xuất lời và nhập bộ âm thanh. Bấm **Xuất MP4**, sau đó **Xem video**.

## Bản thử Hắc Ám Tây Du

[Bản dựng lại Chương 1](docs/thu-nghiem-chuong-01.md) có 18 cảnh với nhãn **Hiện tại**, **Hồi tưởng** và **Suy nghĩ**, dùng giọng **Ngọc Huyền của VieNeu**. Nghe cùng một câu với [Ngọc Huyền](examples/hac-am-tay-du/voice-previews/vieneu-ngoc-huyen.wav) và [Quỳnh Anh](examples/hac-am-tay-du/voice-previews/vieneu-quynh-anh.wav).

## Dự án và tài liệu

| Đường dẫn | Nội dung |
| --- | --- |
| [flow-01-ca-bo.md](flow-01-ca-bo.md) | Điều phối nhiều bộ, hồ sơ chuẩn và bàn giao giữa các chương |
| [flow-02-tung-chuong.md](flow-02-tung-chuong.md) | Trình tự sản xuất một chương |
| [docs/huong-dan.md](docs/huong-dan.md) | Cài đặt, lệnh CLI, thao tác Gemini và xử lý lỗi |
| [docs/kien-truc.md](docs/kien-truc.md) | Bốn agent, schema, lưu trữ và cơ chế chạy tiếp |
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
