# Vận hành và khôi phục Truyện AI Studio

Chạy các lệnh trong tài liệu từ thư mục repo trên Windows x64. Các đường dẫn ngoài repo là ví dụ. Dùng đường dẫn thực của bản sao hoặc thư mục dữ liệu dự án.

## Cài đặt và khởi chạy

| Thành phần | Cách chuẩn bị |
| --- | --- |
| Git, PowerShell và `curl.exe` | Dùng Git để nhận mã và PowerShell để chạy script. Script cài đặt tải công cụ và phụ thuộc qua mạng. |
| Python và phụ thuộc | `setup.ps1` dùng uv để cài Python 3.12 và môi trường từ `pyproject.toml` cùng `uv.lock` vào `.runtime/`. FFmpeg có sẵn qua `imageio-ffmpeg` hoặc lấy từ PATH nếu máy đã cài. |
| Codex | Các bước AI cần `codex.exe` trên PATH hoặc đường dẫn truyền bằng `--codex`. Web Studio dùng App Server của Codex và tài khoản ChatGPT đăng nhập trên máy đang chạy. |
| Giọng đọc | Dùng `-Voice` cho Piper, `-ExtraVoices` cho các giọng Piper bổ sung hoặc `-VieNeu` cho Ngọc Huyền và Quỳnh Anh. VieNeu tải model khi tạo giọng lần đầu. Chế độ nhập audio dùng bản cài cơ bản. |

```powershell
.\scripts\setup.ps1
.\scripts\run.ps1 doctor
.\scripts\run.ps1 web --open
```

Nếu máy cần cả hai bộ giọng, thay lệnh cài bằng `.\scripts\setup.ps1 -Voice -VieNeu`. Khi chạy lại lệnh cài, dùng kèm các tùy chọn giọng muốn có trong môi trường dự án. Dùng `.\scripts\run.ps1 voices` để kiểm tra danh sách giọng.

Mở `http://127.0.0.1:8765/` nếu trang chưa tự mở. Studio phục vụ tại loopback của máy chạy. Có thể đổi cổng khi cần, ví dụ `.\scripts\run.ps1 web --port 8766 --open`. GUI desktop mở bằng `.\scripts\run.ps1 gui`.

Mở nút **ChatGPT** trên Studio rồi đăng nhập và kiểm tra kết nối. Với CLI, dùng `codex login status` và `codex login`. Danh sách model và số đo hạn mức lấy từ phiên Codex đang kết nối. ImageGen trong Studio phụ thuộc vào khả năng của phiên đó. Khi tạo ảnh bằng công cụ khác, mở **Dùng AI khác** để lấy prompt, rồi **Nhập ảnh** vào công việc tương ứng. [ChatGPT và model](web-studio.md#chatgpt-và-model).

## Kiểm tra bản cài

```powershell
.\scripts\run.ps1 doctor
.\scripts\run.ps1 list
.\.runtime\venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests -v
```

`doctor` in phiên bản Python, đường dẫn project, dữ liệu, Codex, FFmpeg và mẫu Piper mặc định. Kiểm tra trường `data` trước khi sửa kịch bản, xóa bộ hoặc dựng lại chương. Danh mục trống là kết quả bình thường khi mở thư mục dữ liệu mới. Bộ kiểm thử tự tạo kịch bản, ảnh, tiếng và video trong thư mục tạm. Phần kiểm thử tích hợp dùng nhà cung cấp AI giả lập.

Sau khi test chạy qua, mở Studio và nhập chương thử nếu cần kiểm tra bằng trình duyệt. Nhấn **Chạy toàn flow** để kiểm tra điểm dừng, sau đó mở **Nhật ký** của bước. Có thể dùng ảnh hoặc giọng mẫu trong `examples/` để thử nhập và phát.

## Giao mã nguồn bằng Git bundle

Nếu người nhận truy cập được repo, dùng cùng nhánh và mã commit đã thống nhất. Khi chuyển qua tệp, dùng Git bundle để giữ lịch sử của nhánh `main`. Chạy sau khi tài liệu và mã cần giao đã được commit.

```powershell
$thuMucBanGiao = 'C:\Data\BanGiao'
New-Item -ItemType Directory -Force -Path $thuMucBanGiao | Out-Null
$maCommit = git rev-parse --short main
$goiGit = Join-Path $thuMucBanGiao "truyen-ai-$maCommit.bundle"
git bundle create $goiGit main
if ($LASTEXITCODE -ne 0) { throw 'Không tạo được Git bundle.' }
git bundle verify $goiGit
if ($LASTEXITCODE -ne 0) { throw 'Git bundle chưa qua kiểm tra.' }
```

Ở máy nhận, dùng `git clone --branch main <đường-dẫn-tệp.bundle> <thư-mục-mã-nguồn>`. Đối chiếu `git rev-parse --short HEAD` với mã commit đã giao. Git bundle có các tệp được theo dõi. Chuyển dữ liệu dự án bằng bản sao riêng bên dưới.

## Sao lưu và khôi phục dữ liệu

### Sao lưu trên máy đang làm

1. Lưu văn bản, kịch bản, prompt và cấu hình đang chỉnh. Chờ các lượt AI, nhập tệp hoặc xuất video kết thúc. Dừng Web Studio bằng Ctrl+C ở cửa sổ đang chạy server và đóng desktop hoặc CLI đang dùng cùng thư mục dữ liệu.
2. Xem đường dẫn thực ở trường `data` trong `doctor`. Dùng cùng tham số `--data` nếu app chạy với vị trí tùy chỉnh. Sao chép toàn bộ thư mục sang vị trí ngoài repo để giữ SQLite cùng ảnh, tiếng, chat, flow và bản dựng.

```powershell
$duLieuGoc = (Resolve-Path -LiteralPath '.\data').Path
$banSao = "C:\Data\BanGiao\truyen-ai-data-$(Get-Date -Format yyyyMMdd-HHmmss)"
if (Test-Path -LiteralPath $banSao) { throw 'Chọn thư mục sao lưu mới.' }
robocopy.exe $duLieuGoc $banSao /E /XJ /R:2 /W:2
if ($LASTEXITCODE -ge 8) { throw "Sao lưu thất bại với mã Robocopy $LASTEXITCODE." }
$hashGoc = (Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path $duLieuGoc 'project.sqlite3')).Hash
$hashSaoLuu = (Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path $banSao 'project.sqlite3')).Hash
if ($hashGoc -ne $hashSaoLuu) { throw 'SQLite trong bản sao khác bản gốc.' }
```

Các mã Robocopy từ 0 đến 7 có thể là kết quả sao chép thành công. Kiểm tra mở bản sao theo các bước khôi phục bên dưới để xác nhận còn đủ tệp tham chiếu. Ghi tên thư mục sao lưu và mã commit dùng cùng bản sao.

### Mở bản khôi phục trên máy nhận

Sao chép bản sao sang một thư mục mới. Lệnh `--data` trỏ đến thư mục chứa trực tiếp `project.sqlite3`. Giữ cấu trúc `stories/` vì SQLite và các bản JSON lưu đường dẫn media tương đối.

```powershell
$banSao = 'C:\Data\BanGiao\truyen-ai-data-YYYYMMDD-HHMMSS'
$duLieuKhoiPhuc = 'C:\Data\truyen-ai-data-khoi-phuc'
if (-not (Test-Path -LiteralPath (Join-Path $banSao 'project.sqlite3'))) { throw 'Chọn đúng bản sao dữ liệu.' }
if (Test-Path -LiteralPath $duLieuKhoiPhuc) { throw 'Chọn thư mục khôi phục mới.' }
robocopy.exe $banSao $duLieuKhoiPhuc /E /XJ /R:2 /W:2
if ($LASTEXITCODE -ge 8) { throw "Khôi phục thất bại với mã Robocopy $LASTEXITCODE." }
.\scripts\run.ps1 --data $duLieuKhoiPhuc list
.\scripts\run.ps1 --data $duLieuKhoiPhuc web --port 8766 --open
```

Đối chiếu bộ và số chương, mở vài ảnh tham chiếu và phát một video đã xuất nếu có. Kiểm tra cả **Thùng rác** nếu có dự án ở trạng thái đã chuyển vào thùng rác. Tiếp tục dùng `--data $duLieuKhoiPhuc` khi chạy CLI hoặc Web Studio cho bản này. Hai script flow dùng tham số `-Data $duLieuKhoiPhuc`.

### Cập nhật hoặc quay lại một phiên bản

Sao lưu dữ liệu khi đổi commit có thay đổi cách lưu hoặc duyệt. Thử commit mới trên bản sao dữ liệu và cổng riêng trước khi đưa vào sử dụng. Nếu cần quay lại, chạy bản mã tương ứng với bản sao trước cập nhật và trỏ `--data` vào một thư mục được khôi phục từ bản đó.

## Chẩn đoán sự cố

| Triệu chứng | Việc cần kiểm tra |
| --- | --- |
| Studio mở nhưng thiếu bộ truyện | Xem `doctor` và `list` với cùng `--data`. Kiểm tra vị trí `project.sqlite3` và mở Thùng rác. |
| Studio báo cổng đã được dùng | Mở địa chỉ của Studio đang chạy hoặc dùng `web --port 8766 --open`. |
| Nút ChatGPT báo chưa kết nối | Xem `doctor`, kiểm tra đường dẫn đến `codex.exe`, mở lại **Kiểm tra kết nối** sau khi đăng nhập. Nếu model trong cấu hình đã hết khả dụng, chọn lại model ở dự án hoặc bước. |
| Một bước AI treo hoặc có lỗi | Mở **Nhật ký** của đúng bước. Studio chờ mặc định 60 phút mỗi lượt AI và thử lại một lần khi Codex xác nhận lượt timeout đã dừng. Chỉnh thời gian theo dự án ở **Run all with AI**. Dùng `--timeout` trước `web` để đặt giới hạn theo giây cho máy chủ trước khi dự án có cấu hình riêng. Xem thời điểm đặt lại hạn mức nếu lỗi báo giới hạn. |
| Khung đang chờ mẫu hoặc bối cảnh | Duyệt mẫu nhân vật và bối cảnh liên quan. Với biến thể chờ ảnh gốc, duyệt ảnh gốc trước rồi chạy tạo phần còn lại. |
| Kịch bản hoặc ảnh báo đã đổi | Nạp lại bước và duyệt bản đang mở. Sửa nguồn có thể mở lại đọc hiểu. Sửa kịch bản cần duyệt phiên bản mới. Thay ảnh chuẩn hoặc prompt có thể mở lại những khung đang dùng đầu vào đó. |
| Video thiếu giọng hoặc ảnh | Xem lượt lời trong **Giọng đọc** và khung trong **Duyệt khung truyện**. Kiểm tra tệp đã nhập khớp kịch bản hiện tại và duyệt lại ảnh nếu đầu vào đã đổi. |
| Tệp không mở sau khi khôi phục | Kiểm tra bản sao có đủ SQLite, `stories/` và các tệp tương ứng. Chạy lại với thư mục chứa trực tiếp SQLite. |

Khi báo lỗi, ghi mã commit, mã bộ và chương, bước đang chạy, thao tác đã bấm và thông báo trong **Nhật ký** hoặc cửa sổ server. [Cấu trúc log và dữ liệu](kien-truc.md#tổ-chức-dữ-liệu).
