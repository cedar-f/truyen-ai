# Vận hành và khôi phục Truyện AI Studio

Chạy các lệnh trong tài liệu từ thư mục repo trên Windows x64. Các đường dẫn ngoài repo là ví dụ. Dùng đường dẫn thực của bản sao hoặc thư mục dữ liệu dự án.

## Cài đặt và khởi chạy

| Thành phần | Cách chuẩn bị |
| --- | --- |
| Git, PowerShell và `curl.exe` | Dùng Git để nhận mã và PowerShell để chạy script. Script cài đặt tải công cụ và phụ thuộc qua mạng. |
| Python và phụ thuộc | `setup.ps1` dùng uv để cài Python 3.12 và môi trường từ `pyproject.toml` cùng `uv.lock` vào `.runtime/`. FFmpeg có sẵn qua `imageio-ffmpeg` hoặc lấy từ PATH nếu máy đã cài. |
| 9Router | Chuẩn bị API URL và API key có quyền dùng ChatGPT, đọc và tạo ảnh. |
| Codex | Thêm `codex.exe` vào PATH hoặc truyền đường dẫn qua `--codex`. Studio dùng App Server cho văn bản và kiểm định. Yêu cầu tạo ảnh đi thẳng tới 9Router. |
| Giọng đọc | Dùng `-Voice` cho Piper, `-ExtraVoices` cho các giọng Piper bổ sung hoặc `-VieNeu` cho Ngọc Huyền và Quỳnh Anh. VieNeu tải model khi tạo giọng lần đầu. Chế độ nhập audio dùng bản cài cơ bản. |

```powershell
.\scripts\setup.ps1
.\scripts\run.ps1 doctor
.\scripts\run.ps1 web --open
```

Nếu máy cần cả hai bộ giọng, thay lệnh cài bằng `.\scripts\setup.ps1 -Voice -VieNeu`. Khi chạy lại lệnh cài, dùng kèm các tùy chọn giọng muốn có trong môi trường dự án. Dùng `.\scripts\run.ps1 voices` để kiểm tra danh sách giọng.

Mở `http://127.0.0.1:8776/` nếu trang chưa tự mở. Studio phục vụ tại loopback của máy chạy. GUI desktop mở bằng `.\scripts\run.ps1 gui`.

Mở **ChatGPT · 9Router** rồi lưu API URL và API key, bật kết nối và chọn **Kiểm tra cấu hình đã lưu**. Windows Credential Manager giữ khóa theo vị trí kho dữ liệu. Khi đổi máy hoặc chuyển sang kho khác, cấu hình lại trên máy đích. [ChatGPT và model](web-studio.md#chatgpt-và-model).

Khi khởi động, `run.ps1` ưu tiên đường dẫn `TRUYEN_AI_PYTHON`, sau đó đến môi trường của dự án. Nếu chưa cài riêng, bản đặt cạnh thư mục `truyen-ai` có thể dùng Python trong `..\truyen-ai\.runtime\venv\Scripts\python.exe`. Mã nguồn và thư mục dữ liệu vẫn lấy từ bản đang chạy. Dùng `doctor` để xác nhận trước khi xử lý chương.

## Kiểm tra bản cài

```powershell
.\scripts\run.ps1 doctor
.\scripts\run.ps1 list
$env:PYTHONPATH = (Resolve-Path .\src).Path
.\.runtime\venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests -v
```

`doctor` in phiên bản Python, đường dẫn project, dữ liệu, Codex, FFmpeg và mẫu Piper mặc định. Kiểm tra trường `data` trước khi sửa kịch bản, xóa bộ hoặc dựng lại chương. Danh mục trống là kết quả bình thường khi mở thư mục dữ liệu mới. Bộ kiểm thử tự tạo kịch bản, ảnh, tiếng và video trong thư mục tạm. Phần kiểm thử tích hợp dùng nhà cung cấp AI giả lập.

Sau khi test chạy qua, mở Studio và nhập chương thử nếu cần kiểm tra bằng trình duyệt. Nhấn **Chạy toàn flow** để kiểm tra điểm dừng, sau đó mở **Nhật ký** của bước. Có thể dùng ảnh hoặc giọng mẫu trong `examples/` để thử nhập và phát.

Dùng thư mục `--data` và cổng riêng khi kiểm tra bản cài trong lúc bộ sản xuất đang chạy. Bài kiểm thử dùng dữ liệu giả lập để xác nhận cấu hình và cổng tự động. Bài thử trên một chương ngắn xác nhận riêng phiên ChatGPT, model và giọng sẽ dùng thực tế. [Nghiệm thu trên máy nhận](nghiem-thu.md).

## Giao mã nguồn bằng Git bundle

Nếu người nhận truy cập được repo, dùng cùng nhánh và mã commit đã thống nhất. Khi chuyển qua tệp, dùng Git bundle để giữ lịch sử của nhánh `main`. Chạy sau khi tài liệu và mã cần giao đã được commit.

```powershell
$thuMucBanGiao = 'C:\Data\BanGiao'
New-Item -ItemType Directory -Force -Path $thuMucBanGiao | Out-Null
git status --short
git rev-parse main
$maCommit = git rev-parse --short main
$goiGit = Join-Path $thuMucBanGiao "truyen-ai-$maCommit.bundle"
git bundle create $goiGit main
if ($LASTEXITCODE -ne 0) { throw 'Không tạo được Git bundle.' }
git bundle verify $goiGit
if ($LASTEXITCODE -ne 0) { throw 'Git bundle chưa qua kiểm tra.' }
```

Ở máy nhận, dùng `git clone --branch main <đường-dẫn-tệp.bundle> <thư-mục-mã-nguồn>`. Đối chiếu `git rev-parse HEAD` với mã commit đã giao. Bundle chứa những tệp đã commit trên nhánh được chọn. Dùng `git status --short` để phát hiện thay đổi mới ở working tree hoặc vùng staging cần đưa vào phiên bản bàn giao. Chuyển dữ liệu dự án bằng bản sao riêng bên dưới.

## Sao lưu và khôi phục dữ liệu

### Sao lưu trên máy đang làm

1. Lưu văn bản, kịch bản, prompt và cấu hình đang chỉnh. Mở **Công việc** để xem các lượt AI, nhập tệp hoặc xuất video. Chờ việc kết thúc hoặc dùng **Hủy lượt chạy** và đợi trạng thái dừng nếu cần giao giữa chừng. Dừng Web Studio bằng Ctrl+C ở cửa sổ đang chạy server và đóng desktop hoặc CLI đang dùng cùng thư mục dữ liệu.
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

Các mã Robocopy từ 0 đến 7 có thể là kết quả sao chép thành công. Lưu `$hashSaoLuu`, tên thư mục sao lưu và mã commit dùng cùng bản sao. Kiểm tra mở bản sao theo các bước khôi phục bên dưới để xác nhận còn đủ tệp tham chiếu. Nếu giao MP4/SRT để dùng độc lập, ghi mã bản xuất và hash các tệp chọn giao trong hồ sơ. [Biểu kiểm tra khi giao](ban-giao.md#hồ-sơ-của-một-lần-bàn-giao).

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

### Đối chiếu SQLite và tài nguyên

Sau khi sao chép xong, chạy các lệnh dưới đây trước khi mở bản khôi phục hoặc trong một cửa sổ khác khi Studio chạy với bản khôi phục. Dùng hash trong hồ sơ nếu bản gốc đã được chuyển giao từ máy khác.

```powershell
$truyenDb = Join-Path $duLieuKhoiPhuc 'project.sqlite3'
Get-FileHash -Algorithm SHA256 -LiteralPath $truyenDb
@'
from pathlib import Path
import sqlite3
import sys

uri = Path(sys.argv[1]).resolve().as_uri() + "?mode=ro"
with sqlite3.connect(uri, uri=True) as db:
    print(db.execute("PRAGMA quick_check").fetchone()[0])
'@ | .\.runtime\venv\Scripts\python.exe -B -X utf8 - $truyenDb
```

Giá trị `ok` xác nhận SQLite đọc được qua `quick_check`. Kiểm tra tệp tham chiếu riêng bằng Studio. Mở một ảnh nền, một ảnh mẫu, một lượt audio và MP4/SRT của bản đã ghi trong hồ sơ. Nếu hash của SQLite được đối chiếu sau khi Studio đã ghi cấu hình vào bản khôi phục, so lại với một bản sao chưa mở để xác nhận việc truyền tệp ban đầu.

### Cập nhật hoặc quay lại một phiên bản

Sao lưu dữ liệu khi đổi commit có thay đổi cách lưu hoặc duyệt. Thử commit mới trên bản sao dữ liệu và cổng riêng trước khi đưa vào sử dụng. Kiểm tra bộ cũ, ảnh đã duyệt, cổng mới và bản video trước khi thay bản đang dùng. Nếu cần quay lại, mở mã và bản sao từ cùng đợt, rồi trỏ `--data` vào thư mục khôi phục riêng.

## Chẩn đoán sự cố

| Triệu chứng | Việc cần kiểm tra |
| --- | --- |
| Studio mở nhưng thiếu bộ truyện | Xem `doctor` và `list` với cùng `--data`. Kiểm tra vị trí `project.sqlite3` và mở Thùng rác. |
| Studio báo cổng đã được dùng | Mở `http://127.0.0.1:8776/` để dùng tiến trình đang chạy. |
| ChatGPT · 9Router báo chưa kết nối | Kiểm tra dịch vụ, API URL, API key và dấu bật kết nối. Đổi URL cần nhập lại khóa. Dùng **Kiểm tra cấu hình đã lưu** để thử đọc model. Nếu bước kiểm định không chạy, xem `doctor` và kiểm tra đường dẫn tới `codex.exe`. |
| Một bước AI treo hoặc có lỗi | Mở **Nhật ký** của đúng bước. Thời gian chờ mặc định là 60 phút. Có thể chọn thời gian theo dự án hoặc truyền `--timeout` theo giây trước `web`. Lượt tạo ảnh không tự thử lại sau khi mất kết nối. |
| AI dừng dù kịch bản hết lỗi | Xem điểm của góp ý và loại lượt chạy. **Chạy toàn flow** có thể chờ duyệt khi còn góp ý. **Run all with AI** chờ ở góp ý bằng hoặc trên ngưỡng cho tới khi sửa được. Nếu cùng nhận xét lặp lại hoặc AI giữ nguyên bản, mở **Duyệt kịch bản** để xem, chỉnh hoặc xác nhận bản phù hợp. |
| Đọc được model nhưng không tạo ảnh | Kiểm tra quyền dùng `cx/gpt-image-2.6-sunburst` trên 9Router và đường dẫn `/images/generations`. Với lỗi 429, chờ theo thông báo của dịch vụ. Nếu hết thời gian chờ, xem lịch sử 9Router trước khi thử lại. |
| Kiểm định ảnh thất bại | Dùng model có thị giác. Kiểm tra đủ ảnh gốc và ảnh tham chiếu. Chạy lại kiểm định trên ảnh đã lưu. |
| Khung đang chờ mẫu hoặc bối cảnh | Duyệt mẫu nhân vật và bối cảnh liên quan. Với biến thể chờ ảnh gốc, duyệt ảnh gốc trước rồi chạy tạo phần còn lại. |
| Kịch bản hoặc ảnh báo đã đổi | Nạp lại bước và duyệt bản đang mở. Sửa nguồn có thể mở lại đọc hiểu. Sửa kịch bản cần duyệt phiên bản mới. Thay ảnh chuẩn hoặc prompt có thể mở lại những khung đang dùng đầu vào đó. |
| Video thiếu giọng hoặc ảnh | Xem lượt lời trong **Giọng đọc** và khung trong **Duyệt khung truyện**. Kiểm tra tệp đã nhập khớp kịch bản hiện tại và duyệt lại ảnh nếu đầu vào đã đổi. |
| Flow dừng ở giọng nhập tay | Kiểm tra các mã lượt còn thiếu, tạo hoặc nhập đúng audio. Bộ Vbee cũ phải khớp kịch bản đang duyệt. Sau khi đủ tiếng, dùng **Tiếp tục Flow 2**. |
| Bản đang xem còn bong bóng thoại | Đối chiếu ngày và mã bản xuất trong **Thư viện video**. Bản trước giữ nội dung như lúc đã tạo. Chọn bản xem mới hoặc chạy **Dựng video** từ ảnh và giọng đã duyệt để xuất theo bố cục hiện tại. |
| Trình phát có hình và tiếng nhưng thiếu phụ đề | Bật track **Tiếng Việt** trong trình phát hỗ trợ. Tệp SRT có thể tải riêng. [Kiểm tra ba track](nghiem-thu.md#đối-chiếu-mp4-và-phụ-đề). |
| Mở chat cũ sau khi đổi máy nhưng không gửi tiếp được | Xem lịch sử đã lưu trong chương và tạo chat mới nếu phiên Codex không còn mở được thread trước. |
| Tệp không mở sau khi khôi phục | Kiểm tra bản sao có đủ SQLite, `stories/` và các tệp tương ứng. Chạy lại với thư mục chứa trực tiếp SQLite. |

Khi báo lỗi, ghi mã commit, mã bộ và chương, chế độ chạy, bước, mã đoạn/cảnh nếu có, thao tác, kết quả mong đợi và thông báo trong **Nhật ký**. Khi liên quan AI, ghi model, thời lượng và trạng thái hủy hoặc thử lại. Khi liên quan bản xuất, ghi `plan_hash`, `audio_hash` hoặc mã bản để người bảo trì tra đúng dữ liệu. Chọn phần log cần thiết và che thông tin xác thực hoặc nội dung riêng trước khi gửi. [Cấu trúc log và dữ liệu](kien-truc.md#tổ-chức-dữ-liệu).
