# Truyện AI Studio v3

Ứng dụng Windows để chuyển truyện chữ thành video truyện tranh có lời đọc. Mỗi bộ có văn bản, tiến độ, thư viện bối cảnh và mẫu nhân vật riêng. Web Studio có thể giao đọc hiểu cho Gemini qua Antigravity, giao viết và kiểm định cho Codex, rồi tạo ảnh với Vast.ai và ComfyUI. Có thể dùng Codex ImageGen hoặc xuất prompt và ảnh tham chiếu để làm bên ngoài.

**Tiếp quản dự án** · [Bắt đầu từ tài liệu bàn giao v3](docs/v3.md). Để mở lại công việc đang làm trên máy khác, chuyển bản sao `data/` cùng mã nguồn. [Cách sao lưu và khôi phục](docs/van-hanh.md#sao-lưu-và-khôi-phục-dữ-liệu).

**Tạo hình và vận hành v2** · [Hồ sơ có nguồn, storyboard, đề xuất model và nhật ký token](docs/v2.md).

## Mở app

Chạy từ PowerShell trong thư mục dự án.

```powershell
.\scripts\setup.ps1
.\scripts\run.ps1 doctor
.\scripts\run.ps1 web --port 8767 --open
```

Tùy chọn `-VieNeu` thêm giọng Ngọc Huyền và Quỳnh Anh chạy trên máy. Tùy chọn `-Voice` cài Piper. Bạn cũng có thể nhập WAV, MP3 hoặc M4A đã tạo bên ngoài. Ứng dụng desktop mở bằng `.\scripts\run.ps1 gui`. [Cài đặt và khởi chạy](docs/van-hanh.md#cài-đặt-và-khởi-chạy).

## Web Studio

Mở `http://127.0.0.1:8767/` theo lệnh trên để dùng v3 song song với v2. Studio hiển thị hai flow, cho phép chạy toàn luồng hoặc từng bước, chỉnh kịch bản, prompt và xem các phiên bản MP4. Dùng nút **ChatGPT** để kết nối Codex và nút **Gemini** để kết nối Antigravity. Mỗi bước có cấu hình riêng. **Nhật ký GPU** theo dõi máy thuê, batch và tài nguyên.

Mở **Cấu hình ảnh** ở dự án, chọn Vast.ai và lưu để dùng các bước Tạo và Duyệt riêng với một máy GPU dùng chung. Ở cùng menu, **Thuật ngữ và phát âm** lưu khối phong cách EN, từ điển Việt–Anh, xưng hô và cách đọc. Storyboard vẫn chỉnh bằng tiếng Việt. Studio đồng bộ phần EN đã đổi trước khi thuê máy. [Vận hành nhánh ảnh v3](docs/v3.md#thuê-và-dùng-gpu).

Bật **Tự tạo và nạp LoRA khi thiếu** trong **Run all with AI** để Studio tạo LoRA cần dùng và dựng tiếp trên cùng máy Vast.ai. Mở **Dự án → Thư viện LoRA** để nhập file đã có hoặc train riêng. [Cách chạy LoRA tự động](docs/v3.md#tự-tạo-và-nạp-lora-trong-run-all-with-ai).

Trong **Flow 2 → Run all with AI**, Studio tự sửa và kiểm định lại kịch bản, kiểm tra hình, dựng và bàn giao khi đủ đầu vào. Hộp chạy lưu timeout và ngưỡng ảnh hưởng theo dự án. Mặc định là 60 phút mỗi lượt, lỗi 10/10 và mọi góp ý còn lại phải dưới 4/10. Bố cục xuất mặc định ghép các khung cùng cảnh thành trang và hiện tắt bong bóng thoại. [Hướng dẫn Web Studio](docs/web-studio.md#chạy-và-duyệt).

## Chạy bằng PowerShell

```powershell
.\scripts\flow-01-ca-bo.ps1 -Story hac-am-tay-du -LocalPrompts
.\scripts\flow-02-tung-chuong.ps1 -Story hac-am-tay-du -Chapter 1 -LocalPrompts
```

Lệnh đầu chọn chương cần tiếp tục theo bộ. Lệnh sau mở đúng chương được chỉ định. Hai script báo các bước chờ duyệt và xuất video ẩn nhãn trên hình khi ảnh và tiếng đã đủ. [Flow 1 và mục lục](flow-01-ca-bo.md) · [Flow 2 và lệnh cho từng bước](flow-02-tung-chuong.md).

## Dựng một chương

1. **Thêm bộ** và **Nhập chương** từ tệp UTF-8. Phong cách của bộ được dùng khi chuẩn bị prompt ảnh.
2. **Dựng và kiểm định kịch bản**. App tách chương thành các đoạn, cho Gemini đọc theo cụm nếu đã chọn, rồi giao từng đoạn cho vai viết và kiểm định qua Codex. Sửa lời hoặc cảnh ở panel **Kịch bản**. Xem báo cáo ở bước **Kiểm định** trước khi duyệt.
3. **Chuẩn bị và duyệt hình**. Duyệt mẫu nhân vật, dựng ảnh chuẩn theo cụm cảnh rồi tạo khung. Studio hiển thị ảnh tham chiếu, cảnh báo về hình và prompt sửa đề xuất.
4. Trong bước ảnh, chọn **Tạo trong Studio** hoặc **Dùng AI khác** để tải prompt và ảnh tham chiếu rồi nhập kết quả. Duyệt theo đúng mã khung.
5. Ở **Giọng đọc**, chọn và nghe thử giọng cho bộ hoặc từng vai. Dùng chế độ **Chờ nhập tệp** nếu làm tiếng bằng Vbee. Chạy **Dựng video**, xem bản dựng rồi bấm **Duyệt bản dựng và bàn giao**.

## Bản thử Hắc Ám Tây Du

Xem [biên bản thử v3 trên Chương 1](docs/thu-nghiem-v3-chuong-01.md) để đối chiếu các lần gọi Gemini, Codex và Vast.ai.

Bản thử 18 cảnh lưu một cách dàn dựng các lớp **Hiện tại**, **Hồi tưởng** và **Suy nghĩ**. Tài liệu nghiệm thu ghi riêng hai bản xuất sau này của Chương 1 và Chương 2. Nghe cùng một câu bằng hai giọng VieNeu. [Bản thử 18 cảnh](docs/thu-nghiem-chuong-01.md) · [Nghiệm thu video](docs/nghiem-thu.md#hai-bản-xuất-đối-chiếu) · [Ngọc Huyền](examples/hac-am-tay-du/voice-previews/vieneu-ngoc-huyen.wav) · [Quỳnh Anh](examples/hac-am-tay-du/voice-previews/vieneu-quynh-anh.wav).

## Dự án và tài liệu

| Đường dẫn | Nội dung |
| --- | --- |
| [flow-01-ca-bo.md](flow-01-ca-bo.md) | Điều phối nhiều bộ, hồ sơ chuẩn và bàn giao giữa các chương |
| [flow-02-tung-chuong.md](flow-02-tung-chuong.md) | Trình tự sản xuất một chương |
| [docs/v3.md](docs/v3.md) | Nhánh song song, kết nối Gemini, worker GPU và quản lý prompt |
| [Kiểm chứng Style LoRA và duyệt tạo hình v4](docs/v4/dac-ta/kiem-chung-style-va-duyet-tao-hinh.md) | Preset, ảnh tham chiếu, duyệt mẫu và cách xử lý hình bị sai |
| [docs/ban-giao.md](docs/ban-giao.md) | Hạng mục bàn giao trước v3 và kiểm tra khi nhận |
| [docs/van-hanh.md](docs/van-hanh.md) | Cài đặt, Git bundle, sao lưu, khôi phục và chẩn đoán |
| [docs/web-studio.md](docs/web-studio.md) | Chạy chương, cấu hình AI, nhập liệu, duyệt và thư viện |
| [docs/huong-dan.md](docs/huong-dan.md) | Lệnh CLI, ảnh, giọng và xuất video |
| [docs/kien-truc.md](docs/kien-truc.md) | Agent, giao diện, schema, lưu trữ và hướng dẫn sửa mã |
| [docs/tich-hop.md](docs/tich-hop.md) | API cục bộ, job, dữ liệu theo phiên bản và cách nối nhà cung cấp |
| [docs/nghiem-thu.md](docs/nghiem-thu.md) | Tiêu chí, lệnh tái hiện, kết quả kiểm thử và đối chiếu video |
| [docs/thu-nghiem-chuong-01.md](docs/thu-nghiem-chuong-01.md) | Đầu vào, ảnh mẫu và kết quả chạy Chương 1 |
| `src/truyen_ai/` | Mã app, CLI, điều phối, dữ liệu và xử lý media |
| `.agents/skills/` | Bốn skill theo vai của Codex |
| `src/truyen_ai/prompts/flow2/` | Mẫu prompt Flow 2 được theo dõi trong Git |
| `src/truyen_ai/providers/` | Antigravity, Vast.ai, ComfyUI và nhật ký thuê |
| `examples/hac-am-tay-du/` | Văn bản diễn ý và tranh mẫu dùng cho phép thử |
| `data/` | SQLite, kịch bản, công việc, ảnh, giọng và các bản xuất |
| `.runtime/` | Python và phụ thuộc được cài trong dự án |

## Kiểm tra

```powershell
.\scripts\run.ps1 doctor
.\.runtime\venv\Scripts\python.exe -m unittest discover -s tests -v
```

Bộ kiểm thử dùng dữ liệu mẫu trong thư mục tạm và giả lập nhà cung cấp AI. [Quy trình nghiệm thu](docs/nghiem-thu.md).
