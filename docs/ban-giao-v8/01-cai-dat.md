# 01 · Nhận mã và dựng máy Windows

## 1. Chọn đúng nguồn

Bản chính dùng Windows x64, PowerShell, Python 3.12 do uv quản lý. `pyproject.toml` chấp nhận từ 3.12 đến dưới 3.15. Quy trình đã kiểm tra dùng 3.12. Giữ cùng `uv.lock` khi chuyển máy. Cần Git, `curl.exe`, quyền ghi trong thư mục cài, quyền chạy script PowerShell theo chính sách máy và truy cập các dịch vụ được phép. Nên chọn đường dẫn ngắn trên ổ cục bộ ngoài thư mục đồng bộ. Dung lượng phải đủ cho dữ liệu gốc, bản sao, môi trường và các lần render trung gian. Đo bằng dung lượng thực tế. Không có cấu hình GPU tối thiểu được công bố cho nhánh này.

Lấy địa chỉ remote từ quản trị viên Git. Nếu đã có repo gốc, xem `git remote get-url origin` tại máy, tránh dán đầu ra nếu URL có thông tin đăng nhập. Chọn **thư mục mới**.

```powershell
$Repo = Read-Host 'URL Git do bên giao cung cấp'
$Root = 'D:\Studio\truyen-ai-v8'
git clone --branch studio-v8 --single-branch $Repo $Root
if ($LASTEXITCODE -ne 0) { throw 'Clone thất bại' }
Set-Location -LiteralPath $Root
git status -sb
git rev-parse HEAD
git merge-base --is-ancestor f1bb2ea HEAD
if ($LASTEXITCODE -ne 0) { throw 'Thiếu bản vá biên tập hoặc thiếu lịch sử' }
Get-Item pyproject.toml,uv.lock,scripts\run.ps1,.agents\skills\bien-kich-truyen\SKILL.md
```

Nếu nhận bản ngoại tuyến, đối chiếu SHA-256 và tên ref bằng `git bundle list-heads`. Tại repo người giao có thể chạy `git bundle create D:\Transfer\studio-v8.bundle refs/heads/codex/studio-v8` khi nhánh cục bộ mang đúng tên đó và thư mục đích đã tồn tại. Kiểm tra bằng `git bundle verify D:\Transfer\studio-v8.bundle` trong repo. Bên nhận clone bằng `git clone --branch codex/studio-v8 D:\Transfer\studio-v8.bundle D:\Studio\truyen-ai-v8`. Bundle cũng mang lịch sử Git, cần đúng đối tượng nhận. Không chép file `.git` của worktree sang máy khác vì đây có thể chỉ là con trỏ tới repo gốc. ZIP mã nguồn không có lịch sử, dùng checksum bàn giao thay cho phép kiểm tra tổ tiên.

## 2. Dựng runtime riêng

Chạy tại gốc mới. Dùng một lệnh setup chứa đủ nhóm phụ thuộc muốn giữ. Chạy lại `uv sync` với ít nhóm hơn có thể loại gói tùy chọn đang cần.

```powershell
Get-Command git,curl.exe
Get-ExecutionPolicy -List
.\scripts\setup.ps1 -Voice -ExtraVoices -VieNeu
if ($LASTEXITCODE -ne 0) { throw 'Kiểm tra log setup trước khi tiếp tục' }
.\scripts\run.ps1 doctor
.\scripts\run.ps1 voices
Get-Command codex -ErrorAction SilentlyContinue
Get-Command agy.exe -ErrorAction SilentlyContinue
```

| Lựa chọn | Tác động | Dấu hiệu đạt |
|---|---|---|
| Không cờ | Tải uv cho Windows x64 nếu thiếu, Python managed 3.12, đồng bộ locked | Tk, SQLite và đường dẫn FFmpeg in ra |
| `-Voice` | Thêm Piper, DLL Visual C++ cục bộ, model Vais1000 và JSON | Có cặp ONNX và ONNX.JSON |
| `-ExtraVoices` | Bao gồm Voice, thêm 25hours Single và VIVOS | Danh mục Piper có 3 giọng |
| `-VieNeu` | Cài VieNeu 3.8.5 và kiểm tra import ONNX Runtime | Có ID Ngọc Huyền và Quỳnh Anh. Cần nghe thử để xác minh tải model |
| Playwright cho QA | Cài trong venv thử riêng. Cần Microsoft Edge khi chạy bài kiểm thử trình duyệt | Bài test Edge chạy thật, kiểm tra cả số bị bỏ qua |

`setup.ps1` lấy uv từ GitHub, Python/gói theo uv, thư viện Microsoft từ aka.ms và model Piper từ Hugging Face. VieNeu có thể tải trọng số lần đầu. Cấu hình proxy, chứng chỉ và quyền dùng model theo môi trường bên nhận. uv và tệp model tải ngoài không cùng được cố định bằng `uv.lock`. Nếu cần môi trường tái lập tuyệt đối, lưu phiên bản và checksum từng thành phần được quyền lưu. Cài Python thành công chưa bảo đảm các dịch vụ AI hoạt động.

## 3. Phân biệt runtime và dữ liệu

`run.ps1` chọn `TRUYEN_AI_PYTHON` nếu có, tiếp đến `.runtime\venv\Scripts\python.exe` của checkout, sau đó tìm runtime chia sẻ từ thư mục anh em hoặc repo chung. Script nối `src` của checkout vào đầu `PYTHONPATH`, đặt `HF_HUB_CACHE` nếu chưa có và truyền `--project`. Nếu chuyển máy, kiểm tra `Get-Item Env:TRUYEN_AI_PYTHON,Env:HF_HUB_CACHE -ErrorAction SilentlyContinue`. Trong phiên thử mới có thể bỏ override cũ bằng `Remove-Item Env:TRUYEN_AI_PYTHON -ErrorAction SilentlyContinue`. Không thay biến toàn máy cho một dự án.

`doctor` mở Store và có thể tạo thư mục/SQLite nếu chưa có. Trước khi khôi phục bộ đang làm, dùng `--data` trỏ sang chỗ thử. Xác nhận `project` đúng checkout, `data` đúng cây thử, `ffmpeg` trỏ tới file thực, `codex` có giá trị nếu cần agent và `piper_model` có giá trị nếu dùng Piper. Giá trị null cho Piper không kết luận VieNeu lỗi.

```powershell
$Thu = Join-Path $PWD '.runtime\thu-ban-giao'
.\scripts\run.ps1 --data $Thu doctor
.\scripts\run.ps1 --data $Thu web --port 8876 --open
```

Cửa sổ này phải còn mở. Dùng cửa sổ PowerShell thứ hai để kiểm tra.

```powershell
$Base = 'http://127.0.0.1:8876'
(Invoke-WebRequest -UseBasicParsing -Uri "$Base/").StatusCode
Invoke-RestMethod -Uri "$Base/api/active-jobs"
```

Kỳ vọng HTTP 200 và danh sách rỗng khi chưa chạy. Đóng máy thử bằng Ctrl+C sau khi không còn tác vụ. Không truyền tham số cho `run.ps1` sẽ mở GUI Tk. Máy chủ Web v8 cần lệnh `web`. Chỉ đổi cổng mà giữ chung `data` vẫn có thể gây xung đột.

## 4. Cấu hình bên ngoài

1. **Codex CLI** cần lệnh `codex app-server --listen stdio://` cho văn bản và kiểm định qua 9Router. Xác minh `codex --version` và `codex app-server --help`. Nếu PATH không nhận, truyền `--codex 'D:\Tools\codex.exe'` trước `web`. Cài theo nguồn được tổ chức cho phép. Không chuyển trạng thái đăng nhập từ máy cũ.
2. **9Router** phải chạy và có quyền truy cập đúng model. Trên Web chọn **ChatGPT · 9Router**, nhập URL gốc có `/v1`, ví dụ `http://127.0.0.1:20128/v1` nếu router thật ở cổng này. Nhập khóa, bật sử dụng, lưu và kiểm tra cấu hình đã lưu. Dùng HTTPS cho dịch vụ từ xa. Kiểm tra danh sách model chỉ chứng minh đường gọi này hoạt động. Thử lượt chữ, phân tích ảnh và tạo ảnh là ba phép thử tách biệt, có thể phát sinh phí.
3. **Gemini** dùng được cho Đọc hiểu qua Antigravity. Kiểm tra `agy.exe` hoặc biến `TRUYEN_AI_AGY`, đăng nhập theo giao diện, mở danh sách model. Nếu thiếu, điều phối viên chọn nhà cung cấp được phép cho bước Đọc hiểu trên bộ thử. Ghi lại thay đổi vì cấu hình bước có thể làm bước sau cần chạy lại.
4. **Giọng** chọn đúng ID cho cả bộ và từng vai. Giọng mặc định của sản phẩm khi chưa gán là Piper Vais1000. Để dùng Ngọc Huyền cục bộ, chọn `vieneu-ngoc-huyen`. Vbee HN-Ngọc Huyền là quy trình nhập ngoài. Nghe một câu thử trước khi chạy toàn chương.
5. **Dữ liệu thật** chỉ nối sau khi kiểm tra bản khôi phục và cấu hình xác thực cho chính đường dẫn đó. Windows Credential Manager lưu theo người dùng và đường dẫn data. Đổi đường dẫn sẽ cần cấu hình lại.

```powershell
.\scripts\run.ps1 --data $Thu preview-voice vieneu-ngoc-huyen --out "$Thu\thu-giong.wav"
Get-NetTCPConnection -LocalPort 8776 -State Listen -ErrorAction SilentlyContinue
# Khi dữ liệu đã sẵn sàng và không còn máy chủ sử dụng nó
.\scripts\run.ps1 web --port 8776 --open
```

Nếu dữ liệu nằm ngoài checkout, luôn đặt `--data 'D:\StudioData\v8'` trước tên lệnh. Lưu lại chính lệnh khởi động và tài khoản vận hành trong phiếu giao ca. Cache giọng có thể dùng chung, còn dữ liệu, phiên và bí mật phải xác định rõ theo máy.

## 5. Mốc tham chiếu đã kiểm tra

Python 3.12.16, Pillow 13.0.0, filelock 3.32.7, jsonschema 4.26.0, imageio-ffmpeg 0.8.2, Piper 1.8.0, VieNeu 3.8.5, ONNX Runtime 1.32.0, Playwright 1.65.2 trên máy bàn giao. Dùng khóa phụ thuộc của mã đang nhận. Những con số trên giúp so sánh sự cố. Việc chạy thử từ mã sạch đã dùng runtime có sẵn. Bên nhận vẫn cần xác minh tải và đăng nhập từ đầu trên máy đích.
