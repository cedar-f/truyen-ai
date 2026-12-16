# 06 · Dữ liệu, sao lưu, chuyển máy và khôi phục

## 1. Xác định phần phải giữ

Tìm đường dẫn `data` theo lệnh khởi động đang dùng. `--data` có thể nằm ngoài checkout. Đường dẫn media ghi trong manifest tính từ gốc này. Không đồng nhất thư mục hiển thị trên trình duyệt, checkout và nơi lưu tài sản.

```text
data/
  project.sqlite3
  _studio/                         dữ liệu hỗ trợ dùng chung
  stories/<story>/
    studio/                        cấu hình flow, automation, ngôn ngữ, phong cách, cụm
    voices.json                    giọng bộ và từng vai
    character-designs.json         hồ sơ thiết kế nếu có
    design-assets/, design-versions/, backgrounds.json
    world-bible/
      settings.json                chính sách và loại truyện
      memory.sqlite3               chỉ mục chương, facts, FTS
      source.sqlite3               EPUB đã lập chỉ mục nếu có
      art/00000001.json            trạng thái hình của chương 1
      location-edits.json, location-sources.json
    chapters/001/
      source.txt, segments.json, reading.json
      script.json, review.json, approved.json, narrative-handoff.json
      image-jobs.json, assets/, audio.json, audio/, renders/
      published.json
      prompts/, versions/
      studio/
        steps.json, step-runs.json, flow-status.json
        runs/, previews/, cache/, candidate.json
        image-reviews/, frame-history/, links-v8.json
```

Cấu trúc trên là các mục thường gặp. Các nhánh cũ, thư viện thiết kế, chat, thùng rác, dữ liệu bổ sung và tệp tự tạo có thể có thêm mục. Sao chép cả cây. Bỏ thư mục chỉ vì tên có chữ cache có thể mất kết quả dùng lại hoặc phải trả phí chạy lại.

| Dữ liệu | Rủi ro nếu thiếu hoặc lệch |
|---|---|
| `project.sqlite3` | Thiếu danh mục bộ/chương dù còn folder. Có nhật ký lượt dùng. Cần khớp toàn bộ cây |
| `source.txt`, `segments.json`, `reading.json` | Không xác minh được phân đoạn và kết quả đọc |
| `script.json`, `review.json`, `approved.json` | Có thể mất trạng thái duyệt hoặc làm ảnh không còn được chọn |
| `narrative-handoff.json`, `versions/handoffs`, `versions/script-handoffs` | Mất dấu chương sau dùng bản nào và lịch sử đối chiếu |
| `versions/editorial`, `versions/script-history` | Mất dàn ý theo hash, sửa đổi và bằng chứng |
| `image-jobs.json`, `assets`, `studio/image-reviews` | Mất quan hệ giữa job, tệp, phiên bản, mốc, khóa và biên tập trình đọc |
| `audio.json`, `audio` | Không xác nhận đúng giọng và thời lượng, có thể cần tổng hợp lại |
| `renders`, `studio/candidate.json`, `published.json` | Có thể còn MP4 nhưng UI không nhận ra bản duyệt hoặc ngược lại |
| `world-bible` và thiết kế cấp bộ | Mất thiết lập tác giả, nguồn ảnh, chỉ mục và dữ liệu liên chương |

Giữ riêng sách gốc, văn bản ban đầu, ảnh mẫu ngoài dự án, thỏa thuận quyền sử dụng và những bản đã giao cho khách. Chỉ mục EPUB không thay thế file EPUB. ZIP của `/api/bundle` là gói cho job ảnh hoặc Vbee, không phải backup toàn bộ bộ truyện. Thư mục `outputs` có thể chỉ có tệp xuất thủ công. Kiểm tra `video` và `subtitles` trong manifest thay vì chỉ tìm MP4 ở outputs.

## 2. Quy trình tạo bản sao nhất quán

**Điểm dừng.** Chờ job hoàn thành hoặc yêu cầu dừng tại checkpoint được hỗ trợ. Chụp trạng thái, thời gian, phiên bản, chương và ID. Kiểm tra `/api/active-jobs` trả mảng rỗng. Đóng máy chủ bằng Ctrl+C, cả GUI và script khác cùng ghi bộ dữ liệu. Kiểm tra không còn tiến trình ghi. Không xóa khóa, không tách SQLite đang ghi khỏi journal/WAL. Nếu không thể ngừng ghi, hoãn bàn giao hoặc dùng snapshot nhất quán cấp ổ đĩa được quản trị viên bảo đảm, không ghép các bản lấy ở những thời điểm khác nhau.

Mẫu lệnh chạy tại gốc repo sau khi dừng. Thay đường dẫn bằng thư mục **đã xác minh**. Đích là vị trí mới có đủ dung lượng, không nằm dưới nguồn. Lệnh dưới đây không dùng mirror, không xóa bản cũ.

```powershell
$Src = (Resolve-Path -LiteralPath '.\data').Path
$Dst = 'E:\StudioBackup\20261216-ca01\data'
if (Test-Path -LiteralPath $Dst) { throw 'Chọn thư mục đích mới' }
$AbsDst = [IO.Path]::GetFullPath($Dst)
if ($AbsDst.StartsWith($Src + '\', [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Đích nằm trong nguồn'
}
New-Item -ItemType Directory -Path $AbsDst -ErrorAction Stop | Out-Null
robocopy $Src $AbsDst /E /COPY:DAT /DCOPY:DAT /R:2 /W:2 /XJ
$Rc = $LASTEXITCODE
if ($Rc -ge 8) { throw "Robocopy lỗi $Rc" }
$Python = '.\.runtime\venv\Scripts\python.exe'
& $Python -B .\docs\ban-giao-v8\kiem_tra_ban_sao.py $AbsDst --source $Src
if ($LASTEXITCODE -ne 0) { throw 'Dừng để đối chiếu báo cáo trước khi ký' }
```

Nếu dùng Python chia sẻ thì thay `$Python` bằng đường dẫn Python 3.12 trở lên. Mã Robocopy 0–7 vẫn cần xem các mục extra, mismatch hoặc skipped. Kiểm tra liên kết thư mục trước khi chuyển. Công cụ chủ động dừng nếu có symlink/junction hoặc file journal còn sót. Không xóa chúng để làm mất cảnh báo. Sao lưu thư mục outputs đã chọn bằng thao tác độc lập và giữ ACL phù hợp tại đích. Mã hóa khi lưu và vận chuyển, dùng kênh giao bí mật riêng.

## 3. Công cụ đi kèm

[kiem_tra_ban_sao.py](kiem_tra_ban_sao.py) chỉ dùng Python chuẩn. Chạy trên **bản đã ngừng ghi** vì mở SQLite dạng bất biến, chỉ đọc. Gọi với đường dẫn data đích để kiểm cấu trúc. Thêm `--source` để đối chiếu cây nguồn với đích theo tập tên tệp, kích thước và SHA-256. Đối chiếu trước khi chạy máy chủ thử vì Studio có thể cập nhật nhật ký.

- Mã 0 khi các kiểm tra có trong script đã đạt. Mã 1 cho lỗi tệp, sai cây, SQLite hoặc dữ liệu không đọc được. Mã 2 có thể là cảnh báo lệch hash hoặc cú pháp gọi sai, đọc thông báo để phân biệt.
- Script kiểm `quick_check` và các bảng chính, nguồn từng chương đã đăng ký, một số liên kết hash, đường dẫn đã khai báo ở mục hình, audio, trình đọc, candidate và published. Một bản cũ có thể lệch có chủ ý. Ghi nhận trước khi xử lý.
- Script không mở máy chủ, không ghi đè, không gọi AI. Không kiểm nội dung sáng tạo, giải mã đầy đủ video, cấu trúc mọi bản lịch sử, mọi loại metadata, chất lượng model, giấy phép, toàn vẹn logic liên chương hoặc khóa Windows. Không có `--source` thì không phát hiện mọi tệp đã mất trước khi nhận bản sao.
- Nếu chuyển ngoại tuyến qua hai máy không thể đối chiếu trực tiếp, so SHA-256 nguyên gói sau khi đóng gói và sau khi nhận. Giải nén ra thư mục mới, chạy kiểm cấu trúc. Ghi hash gói ở kênh riêng có xác thực. Không gộp key vào kho lưu trữ.

## 4. Khôi phục thử

1. Giữ bản sao sạch ở chế độ chỉ đọc. Tạo **bản làm việc thứ hai** từ bản đó. Không trỏ server thử vào bản gốc dự phòng.
2. Chạy công cụ kiểm tra và ghi số bộ, chương, dung lượng và hash tương ứng. Đối chiếu dung lượng trống cho render.
3. Dùng đúng mã và runtime. Chạy `.\scripts\run.ps1 --data 'D:\ThuPhucHoi\data' web --port 8876 --open`. Không cho tiến trình khác cùng ghi cây thử. Khóa 9Router của đường dẫn cũ sẽ không tự chuyển.
4. Không bấm chạy AI ở lượt xác minh đầu tiên. Mở danh sách, chương cũ đã duyệt, chương dở và chương chưa viết. Kiểm tra world bible, ảnh mẫu, ảnh thực, giọng, video và phụ đề. So với phiếu bàn giao. Xem lại công việc cũ thay vì giả định job còn chạy sau khởi động lại.
5. Chỉ sau khi kiểm tra và có hạn mức mới chạy smoke test trên bộ mẫu. Đối chiếu chương cũ vẫn giữ hash và bản đã xuất. Chuyển sang đường dẫn vận hành đã chốt, đăng nhập lại. Ghi nhận khi nào người nhận bắt đầu ghi.
6. Nếu thất bại, dừng máy thử, giữ nguyên cây lỗi để tra cứu. Khôi phục **cả mã và data tương ứng** sang thư mục mới. Không trộn file theo ngày mới nhất. Giữ phương án cũ tới khi ký nhận.

## 5. Nâng cấp hoặc quay lui

| Loại thay đổi | Phương án |
|---|---|
| v7.x lên v8 | Giữ checkout và data cũ, thử ở bản sao. Mở xem trước. Kiểm `direction`, `continuity`, style và khóa. Cập nhật theo chương chọn, tránh đối chiếu vẽ lại toàn bộ mặc định |
| Chương đã phát hành | Lấy hash script, plan, audio và video. Đóng băng bản đã giao. Chỉ tạo phiên bản mới theo yêu cầu |
| Gỡ bản vá mới | Chuyển về checkout commit cũ cùng snapshot trước vá. Không dùng reset phá hủy trên workspace đang làm |
| Chỉ một chương cần khôi phục | Thử phục hồi cả cây trên máy tách biệt. So nguồn, hash, thiết lập tác giả, FTS, chỉ mục, bàn giao và tác động tới chương sau. Không chép đè toàn bộ SQLite cũ vào bộ đang hoạt động |
| Có thay đổi mới ở hai đầu | Dừng đồng bộ, chọn bản có thẩm quyền, giữ cả hai bản và lập danh sách khác biệt có người duyệt |

Điền thời điểm mất dữ liệu tối đa chấp nhận được và thời gian khôi phục mục tiêu theo thỏa thuận. Dự án không tự bảo đảm RPO/RTO, không tự sao lưu offsite. Chỉ ký khôi phục thành công khi mở được dữ liệu ở máy đích.
