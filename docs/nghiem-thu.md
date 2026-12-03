# Nghiệm thu Truyện AI Studio

Dùng tài liệu này để kiểm tra bản cài, cấu hình và dữ liệu trước khi tiếp quản. Có ba phần kiểm tra độc lập gồm kiểm thử bằng dữ liệu giả lập, nghiệm thu thao tác trên Studio và đối chiếu sản phẩm đã xuất. Ghi rõ phần nào đã thực hiện trên máy nhận.

Với Studio v2, dùng thêm [kiểm tra hồ sơ tạo hình và nhật ký token](v2.md#kiểm-tra-sau-khi-cài) và [đối chiếu bản xem Chương 2](doi-chieu-chuong-02-v2.md).

## Kiểm thử bản cài trong thư mục riêng

Chạy từ thư mục repo sau khi cài runtime. Ví dụ tạo thư mục trống dưới thư mục tạm để `doctor` và `list` làm việc riêng với dữ liệu sản xuất.

```powershell
$duLieuNghiemThu = Join-Path ([System.IO.Path]::GetTempPath()) ('truyen-ai-qa-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $duLieuNghiemThu | Out-Null
git rev-parse HEAD
git status --short
.\scripts\run.ps1 --data $duLieuNghiemThu doctor
.\scripts\run.ps1 --data $duLieuNghiemThu list
.\.runtime\venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests -v
```

`doctor` phải báo đúng đường dẫn kiểm thử và tìm được FFmpeg. `list` ở thư mục vừa tạo trả danh mục trống. Bộ `unittest` tự tạo ảnh, câu đọc và thư mục riêng. Các lượt gọi nhà cung cấp trong bộ kiểm thử dùng phản hồi giả lập. Có thể chạy lại ba nhánh tự động hóa riêng khi sửa ngưỡng, timeout hoặc điểm dừng.

```powershell
.\.runtime\venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests -k run_all_with_ai -v
```

| Phạm vi | Điều kiện đạt |
| --- | --- |
| [Lưu trữ, CLI và media](../tests/test_workflow.py) | Nguồn được chia đoạn và truyền ngữ cảnh. Kịch bản duyệt đúng hash. Tạo phiên bản ảnh và âm thanh theo mã. FFmpeg xuất MP4 và SRT. Chương sau lấy được dữ kiện bàn giao. |
| [Web Studio](../tests/test_studio.py) | Flow, sửa nguồn và kịch bản, dữ liệu cũ, tiến độ theo phần, thông tin model, duyệt, quản lý bản xuất, Thùng rác, hủy, tiếp tục và timeout hoạt động trên dữ liệu thử. |
| [Run all with AI](../tests/test_studio.py) | Lỗi được chuẩn hóa thành 10 điểm. Góp ý đúng ngưỡng 4 vẫn được gửi sửa. Nhiều vòng có cùng điểm nhưng nhận xét khác nhau vẫn có thể đi tiếp. Khi chỉ còn góp ý 3 điểm, flow tạo, kiểm tra và duyệt hình, rồi xuất và bàn giao. Báo cáo chưa chấm được kiểm định lại. Nhận xét lặp lại vẫn giữ ở bước chờ. |
| [Bố cục trang](../tests/test_comic.py) | Ghép theo tính liên tục của bối cảnh và lớp kể. Mặc định xuất từ ảnh toàn khung hoặc trang ghép, tắt bong bóng thoại. |

## Kiểm tra trên trình duyệt

Khởi động với `$duLieuNghiemThu` ở một cổng riêng. Giữ cửa sổ chạy server để xem lỗi và dùng PowerShell khác nếu cần chạy CLI.

```powershell
.\scripts\run.ps1 --data $duLieuNghiemThu web --port 8766 --open
```

| Thao tác | Kết quả cần thấy |
| --- | --- |
| Tạo bộ và nhập một chương ngắn UTF-8 | Cột trái hiện đúng bộ, số chương và tiêu đề. Vào được **Văn bản**, **Flow 1** và **Flow 2**. Tạo bộ khác thấy các chương và cấu hình riêng. |
| Mở **Run all with AI** trên Flow 2 | Hai ô nhận số. Dự án mới hiện **60 phút** và **4/10**. Ghi cấu hình muốn kiểm tra nếu có phiên AI thật. Trên dự án mới, có thể đóng hộp để kiểm tra giao diện trước khi gửi lượt AI. |
| Chỉnh bước chưa chạy | Lưu được tên, ghi chú, prompt và model khi đang chờ đầu vào. Kiểm tra trạng thái thay đổi theo loại cấu hình. [Mở lại công việc](web-studio.md#chỉnh-flow-và-điều-kiện-chạy-lại). |
| Xem kết quả từng phần và **Nhật ký** | Có dữ liệu theo đoạn, nhóm prompt hoặc lượt lời sau khi được lưu. Chọn một bước để xem thời lượng, model và lượt chạy của chính bước đó. |
| Kiểm định một chương có góp ý | Báo cáo ghi đoạn, cảnh và điểm ảnh hưởng. Chọn góp ý để tới cảnh. Khi áp dụng sửa, đối chiếu trước và sau. Góp ý cũ thiếu điểm hiện **Chưa chấm**. |
| Kiểm tra ảnh và giọng | Ảnh mẫu, bối cảnh và khung có cổng riêng. Tải bộ prompt + tham chiếu ở một khung. Trên bước giọng, phát được audio đã nhập hoặc mẫu từ giọng cục bộ đã cài. |
| Mở thư viện trên bản sao có video | Lọc theo tập, xem thứ tự phiên bản, mở MP4, tải SRT. Phân biệt **Bản xem**, **Đã duyệt** và **Bản trước**. Có thể thử chuyển một bản thử vào Thùng rác rồi khôi phục. |
| Quản lý bộ và chat thử | Tạo hai cuộc chat trong một chương, đổi cuộc chat và xóa một cuộc chat thử. Chuyển một bộ thử vào Thùng rác rồi khôi phục. Tạo bộ trùng tên trước khi khôi phục để kiểm tra hậu tố. |

### Thử một lượt AI thật

Dùng một chương thử ngắn để đo đúng chi phí và thời lượng ở máy nhận. Ví dụ nhập ba câu tự viết có một hành động và một lượt thoại. Mở **ChatGPT** để xác nhận kết nối. Xem tùy chọn model và kiểm tra giọng cục bộ qua **Giọng đọc** nếu muốn chạy đến MP4.

Chạy **Đọc hiểu** hoặc **Kiểm định** để kiểm tra kết nối và nhật ký trước, sau đó chọn **Run all with AI** nếu muốn thử hết chương. Kiểm tra kịch bản và báo cáo theo đoạn, việc lưu timeout và ngưỡng, ảnh đã duyệt, nguồn giọng, MP4/SRT và `published.json`. Chỉ đánh dấu nghiệm thu kết nối tạo ảnh nếu tài khoản và model đã chạy qua bước đó. Nếu quy trình dùng ảnh từ Gemini hoặc giọng nhập tay, xác nhận cổng dừng đúng và chạy tiếp sau khi nhập đầu vào. [Nhà cung cấp và điều kiện](tich-hop.md#nhà-cung-cấp-và-phạm-vi-hỗ-trợ).

## Đối chiếu MP4 và phụ đề

Chọn xuất đúng phiên bản ở **Thư viện** hoặc lấy đường dẫn trong `studio/candidate.json` và `published.json` của bản sao. Khi chỉ thay hình hoặc bố cục, kiểm tra SRT giống bản trước và phát vài mốc có lời thoại lẫn chuyển cảnh. Kiểm tra cả đầu, giữa và cuối để xác nhận hình, tiếng và phụ đề đồng bộ. Hai bản xem không bong bóng ở phần dưới có cùng ảnh nguồn, kịch bản, luồng âm thanh và thời lượng với bản bố cục trước.

Ví dụ kiểm tra tính đọc được của ba track bằng FFmpeg cài cùng app. Đặt `$tepVideo` thành tệp MP4 đã chọn. Với bản xuất từ app, tệp `chuong.srt` đặt cạnh `chuong.mp4`.

```powershell
$truyenPython = '.\.runtime\venv\Scripts\python.exe'
$truyenFfmpeg = & $truyenPython -c 'from truyen_ai.media import ffmpeg_executable; print(ffmpeg_executable())'
$tepVideo = 'C:\Data\BanGiao\chuong.mp4'
$tepSrt = [System.IO.Path]::ChangeExtension($tepVideo, '.srt')
& $truyenFfmpeg -hide_banner -nostdin -loglevel error -xerror -i $tepVideo -map 0:v:0 -map 0:a:0 -map 0:s:0 -c:s copy -f null -
if ($LASTEXITCODE -ne 0) { throw 'MP4 chưa qua kiểm tra hình, tiếng và phụ đề.' }
(Select-String -LiteralPath $tepSrt -SimpleMatch ' --> ').Count
Get-FileHash -Algorithm SHA256 -LiteralPath $tepSrt
```

Nếu báo lệch bản khi duyệt, mở lại bản xem mới và đối chiếu `plan_hash`, `audio_hash` cùng mã thư mục `renders/`. Khi cấu hình khổ, bố cục hoặc nhãn đổi, chạy lại **Dựng video**. [Chẩn đoán và khôi phục](van-hanh.md#chẩn-đoán-sự-cố).

## Hai bản xuất đối chiếu

Các bản xem sau được tạo trong bộ dữ liệu làm việc của *Hắc Ám Tây Du*, mã `hac-am-tay-du`. Tìm `chuong.mp4` và `chuong.srt` trong thư mục ghi ở bảng nếu bản sao chứa các bản xuất này. Đây là kết quả đã kiểm tra của hai chương, còn quyết định bàn giao dùng trạng thái `published.json` tại thời điểm chuyển giao.

| Chương | Thư mục con dưới `stories/hac-am-tay-du/chapters/` | Thời lượng | Cảnh | Lượt lời |
| --- | --- | --- | ---: | ---: |
| 1 · Chuyện xưa | `001/renders/8a98dcae148e6d7b/` | 10:02.13 | 27 | 92 |
| 2 · Chuyện cũ | `002/renders/85984e5a9d0e52fb/` | 10:44.21 | 28 | 108 |

Video dùng giọng Ngọc Huyền của VieNeu đã lưu, khổ 1280 × 720 và 24 fps. Khi xuất bản này, đã đối chiếu hash luồng AAC, nội dung SRT, thời lượng và số khung mã hóa với bản trước. Đã xem lại các mốc Ngộ Không tựa đá, độc thoại và gọi lớn để xác nhận hình tắt bong bóng. Lần thử 18 cảnh trong repo có số lượt và mốc xem riêng. [Bản thử 18 cảnh](thu-nghiem-chuong-01.md).

## Ghi kết quả cho người nhận

Lần rà soát ngày 02/12/2026 trên Windows với Python 3.12.16 chạy đạt 50 bài `unittest`. Đã thử `doctor`, danh mục trống, nhập chương mẫu, sao lưu và khôi phục trên thư mục riêng. SQLite có hash SHA-256 khớp trước khi mở lại và `quick_check` trả `ok`. Hai MP4 đối chiếu giải mã được cả ba track, SRT có 92 và 108 lượt lời. Luồng chạy cả chương với AI trong bộ kiểm thử dùng nhà cung cấp giả lập. Thử phiên đăng nhập và model thật theo môi trường máy nhận khi nghiệm thu sử dụng.

| Mục | Kết quả cần ghi |
| --- | --- |
| Mã nguồn và môi trường | Mã commit, ngày chạy, bản Python từ `doctor`, đường dẫn dữ liệu thử |
| Kiểm thử | Số bài đạt, lỗi còn lại và lệnh hoặc bước tái hiện |
| Sao lưu | Tên bản sao, hash SQLite và kết quả mở trên cổng riêng |
| Nhà cung cấp | Phạm vi đã thử bằng giả lập, phạm vi đã thử bằng tài khoản thật và bước còn chờ |
| Video | Bộ, chương, mã bản xuất, trạng thái, kết quả giải mã và lượt lời SRT |

Chuyển kết quả cùng danh sách công việc còn lại. [Hồ sơ bàn giao](ban-giao.md#hồ-sơ-của-một-lần-bàn-giao).
