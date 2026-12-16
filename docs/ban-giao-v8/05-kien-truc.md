# 05 · Kiến trúc và quy ước lập trình

## Sơ đồ triển khai

```text
Trình duyệt → HTTP localhost + SSE → StudioHTTP / StudioHandler
    → Studio → StudioJobs / StudioClusters → StudioJob
        → ChapterState → đồ thị bước và điều kiện sẵn sàng
        → ChapterRun → Store → JSON, SQLite, media
        → StudioAgent → provider → Codex app-server hoặc Gemini
        → ảnh qua HTTP 9Router → kiểm tra, lưu, khóa
        → voice cục bộ → FFmpeg → candidate → duyệt
CLI / Tk → ChapterRun và các hàm media tương ứng
```

Máy chủ HTTP có luồng theo yêu cầu. Công việc dài chạy trong tiến trình Studio. Không có dịch vụ hàng đợi bền vững độc lập. Đóng trình duyệt không đồng nghĩa với dừng job. Thoát máy chủ làm mất tiến trình, nhưng có thể còn kết quả từng phần. Một máy chủ quản trị một cây data. UI dùng JS module và CSS tĩnh, không cần npm để phục vụ nền tảng này.

## Lần theo một lần bấm

| Tình huống | Điểm vào | Xử lý và đầu ra |
|---|---|---|
| Mở chương | `web_ui/app.js`, GET view | `Studio.view`, `ChapterState`, dữ liệu luồng và trạng thái hiện hành |
| Chạy kịch bản | `startFlow`, POST run | `Studio.start_flow`, `_execute`, `_step`, `BatchPreview`, các tệp JSON theo bước |
| Tự xử lý lỗi kịch bản | `_repair_script_gate`, `_bounded_script_gate` | `ScriptAuditor`, QA, nhật ký sửa, duyệt hoặc giữ chờ |
| Chạy cụm | POST clusters | `StudioClusters.start`, kiểm tra nguồn, dải, job con, bàn giao |
| Dựng hình | `startPreview`, phase production | `director.direct`, `ChapterRun.prepare`, `continuity.install`, `production.drive` |
| Duyệt một khung | POST image-approve hoặc frame-select | Kiểm revision, tệp, phụ thuộc và khóa. Ghi kế hoạch |
| Chỉnh sau khi chốt | POST reader-edit, reader-ai, upload | `reader.apply` hoặc `suggest`, nhật ký thao tác và biến thể |
| Voice và render | Bước voice, render | `media.synthesize`, `media.render`, `studio/candidate.json` |
| Duyệt video | POST confirm | `Studio._confirm`, `_approve_render`, phiên bản xuất và dữ liệu bàn giao |
| Quan sát chi phí | GET usage, usage-calls | `UsageLedger` lưu attempt của bước và call của dịch vụ |

## Phân lớp và bất biến

- **Đồ thị.** `studio_flow.py` định nghĩa action và cấu hình hợp lệ, thứ tự, ràng buộc `after`, phạm vi content và production. Node ID có thể khác tên action. `content_nodes` bao gồm tổ tiên của read/write/review/approve-script, cho phép bước AI hoặc manual phụ trợ. Không cho nội dung phụ thuộc ngược bước sản xuất.
- **Phiên bản.** `step_inputs` xác định những trường tác động kết quả. Đổi mô tả hoặc prompt có thể thay mark của node và lan sang hậu duệ. `ChapterState.nodes` xét dấu đầu vào, kết quả, trạng thái cũ tương thích và bản sửa tay. Trạng thái hiển thị không suy ra duy nhất từ tên tệp.
- **Lớp ứng dụng.** `studio.py` là nơi điều phối, lưu cấu hình và áp dụng quy trình Web. `workflow.py` kiểm hợp đồng chương và quản lý tệp. Tránh cài quy tắc riêng cho một truyện trong các hàm chung. Tên, cách gọi và ngoại lệ nên đến từ hồ sơ, kịch bản và dữ kiện có căn cứ.
- **Hợp đồng.** `contracts.py` tạo schema JSON và xác thực. Đầu ra model còn cần kiểm tra ngữ nghĩa sau schema, ví dụ ID tồn tại, trích dẫn đúng đoạn, thứ tự và điểm ảnh hưởng. Khi thêm trường bắt buộc, xét bản lưu v5–v7.8 và bản chưa có trường này.
- **Lớp truy vấn.** `studio_state.py` dựng trạng thái từ tệp thật. `store.py` chuẩn hóa khóa, tên, đường dẫn, hash và cung cấp FileLock. `world_bible.py` truy vấn SQLite FTS5. Hệ thống không có một giao dịch chung xuyên SQLite, ảnh và các JSON.
- **Tài sản.** Một tên nhân vật có thể có nhiều form. ID hình, người, vai, mốc thời gian, cảnh và mã dòng có chức năng khác nhau. Không đồng nhất chúng bằng chuỗi gần giống. Tệp ảnh có thể tồn tại nhưng đã lỗi thời theo cơ sở tạo ảnh hoặc đầu vào.
- **Đối tác.** `providers/nine_router.py` kế thừa `web_auth.ChatGPTLogin` cho chữ/ảnh dùng để kiểm định, còn tạo ảnh đi qua đường HTTP riêng. `providers/gemini.py` chỉ được chọn theo cấu hình. Mock provider trong test không chứng minh có quyền trên dịch vụ thật.

## Điều kiện hợp lệ quan trọng

| Tên | Điều kiện |
|---|---|
| `segments_hash` | Phù hợp nội dung phân đoạn hiện hành. Bản Đọc hiểu thiếu đoạn phải làm lại |
| `script_hash` | Digest trên JSON chuẩn hóa của `script.json`. Hash byte của cả file không phải giá trị này |
| `review_ok` | Hash theo script và các segment_id cùng thứ tự |
| `script_ok` | Approval đúng script, duyệt tay hoặc review còn khớp nội dung duyệt |
| `plan` | Script hợp lệ, plan cùng script, style và ảnh phong cách còn khớp |
| `images_ok` | Đủ tham chiếu, các nền đạt, có khung và mọi khung cần thiết đã duyệt |
| `audio_ok`, `local_audio_ok` | Có tiếng phù hợp từng dòng, kiểm thêm nguồn giọng cục bộ khi áp dụng |
| `draft_ok`, `published_ok` | Kiểm manifest và tệp theo trạng thái hợp lệ, phiên bản đầu vào, cấu hình dựng và thùng rác |
| `revision` API | Có thể là hash nguồn, hash script, hash kế hoạch, revision ảnh hoặc hash báo cáo. Lấy đúng trường ứng với hành động |

Để tạo hash giống ứng dụng, dùng `digest(json_text(value))` từ `store`. `json_text` sắp key, thụt hai dấu cách, giữ tiếng Việt. `write_json` còn thêm xuống dòng khi lưu. Hash dùng so tệp chuyển giao và hash nghiệp vụ là hai khái niệm khác nhau.

## Tác vụ, khóa và phục hồi

- `StudioJobs.start` tạo ID, giữ bản ghi trong bộ nhớ, chạy thread daemon. `job.data` có trạng thái, bước, tiến độ, log, yêu cầu dừng và kết quả. API events gửi thay đổi theo bộ/chương. Khi mất kết nối, đọc snapshot hiện hành trước khi kết luận job chết.
- `queued/running` đang chờ hoặc chạy. `waiting` cần điểm tiếp tục, quyết định hoặc xử lý. `paused/cancelled/error` cần xem những gì đã lưu. `done` là hoàn thành phạm vi yêu cầu, có thể chỉ là xong một bước hoặc bản xem thử. `interrupted` trong nhật ký sử dụng có thể do khởi tạo lại máy chủ.
- `cancel` truyền tín hiệu cho job và cây con. `pause` chỉ được nhận khi đang viết, preview hoặc chạy đoạn phù hợp. Phải chờ checkpoint. Lượt gửi ra ngoài có thể đã tiêu phí ngay cả khi bị hủy.
- `while_idle` kiểm hoạt động trong máy chủ. `Store.lock` bảo vệ cấp truyện giữa tiến trình, `image_lock` còn xếp hàng ghi hình cục bộ. `write_bytes` ghi qua file tạm rồi thay thế, có xử lý lỗi chia sẻ Windows ở các điểm được hỗ trợ. Không xóa tệp khóa để vượt khóa. Không giữ khóa mới trong lúc gọi API nếu có thể chụp revision rồi kiểm lại lúc lưu.
- `UsageLedger.__init__` chuyển các attempt/call còn running thành interrupted. Không dựng đối tượng Studio thứ hai trên dữ liệu thật để chạy công cụ chẩn đoán. Dùng API đang chạy hoặc kết nối SQLite `mode=ro`.
- `StudioAgent.request` tính cache từ provider, schema, prompt, tùy chọn model và mã băm ảnh khi có. Có ngoại lệ tái dùng scene-art khi chỉ đổi model. Cache vẫn được xác thực. Thay prompt kỹ năng có thể đổi cache của lần chạy sau mà không tự xóa approval đã chốt.

## Thay đổi có nguy cơ cao

Khi sửa chuẩn tên, thử biệt danh, đại từ và hai vai cùng tước hiệu. Khi sửa timing, thử giọng thực lẫn thiếu giọng, đoạn chèn, cảnh độc nhất và âm thanh dài. Khi sửa xác thực trạng thái, thử mở lại plan cũ, duyệt tay, bản sửa đang dở và phiên bản đã phát hành. Khi sửa prompt kiểm định, kiểm tra bằng chứng và chặn lặp. Khi sửa phía Web, thử chuyển chương lúc phản hồi cũ đến muộn, nút Tiếp, bản nháp chưa lưu và cửa sổ còn token trước restart.

**Chi tiết tra cứu** nằm trong [danh mục tệp mã](12-ma-nguon.md), [bảng API](13-bang-api.md) và [bảng kiểm thử](16-kiem-thu.md).
