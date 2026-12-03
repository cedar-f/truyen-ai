# Tích hợp và API cục bộ

Các API v3 dưới đây bổ sung cho các điểm vào có sẵn. Dùng [bàn giao v3](v3.md) để cài đặt các nhà cung cấp.

Tài liệu dành cho người bảo trì Web Studio, script vận hành và tích hợp mới. API này chạy cùng giao diện trên máy Windows. Các tên trường bám theo mã nguồn hiện hành. [Điểm vào HTTP](../src/truyen_ai/web.py) · [Kiến trúc](kien-truc.md).

## Nhà cung cấp và phạm vi hỗ trợ

| Thành phần | Đường tích hợp | Phần thực hiện được |
| --- | --- | --- |
| ChatGPT/Codex trong Studio | `ChatGPTLogin` khởi động `codex app-server` và trao đổi JSON qua stdin/stdout. Phiên kết nối phải có phương thức `chatgpt`. | Đăng nhập, chọn model và mức suy luận, xem hạn mức, chat theo chương, các lượt đọc/viết/kiểm định, phân cụm ảnh, tạo và rà ảnh khi khả năng tương ứng có sẵn. |
| Codex khi dùng CLI | `agents.Codex` gọi `codex exec` với schema và skill theo vai. Lấy thông tin xác thực từ CLI đã đăng nhập trên máy. | Chạy các vai chữ và soạn prompt. Lệnh ảnh của Truyện AI xuất, nhập và duyệt tệp. |
| Gemini hoặc AI ảnh ngoài Studio | **Dùng AI khác** xuất ZIP theo mã công việc. Người vận hành đưa prompt và tệp tham chiếu vào công cụ mình dùng rồi nhập ảnh lại. | Chuẩn bị và trao đổi đầu vào/đầu ra theo mã. Bước tạo ảnh bên ngoài được thực hiện trong công cụ đã chọn. |
| Piper và VieNeu | Runtime Python cục bộ và model giọng. Cài bằng `setup.ps1 -Voice` hoặc `-VieNeu`. | Nghe thử, gán giọng mặc định hoặc theo vai, tạo lại các lượt cần thiết. VieNeu tải model ở lần tạo đầu nếu cache còn thiếu. |
| Vbee và tệp thu ngoài | Xuất `job.json` và TXT theo mã lượt. Nhập MP3/WAV phù hợp hoặc tải từng lượt lên Studio. | Sử dụng audio đã tạo, kiểm tra mã và bản kịch bản. Tạo audio Vbee trong dịch vụ Vbee. |

Studio v3 nhận **gemini** cho bước Đọc hiểu và **vast** cho bước tạo ảnh. ChatGPT điều phối các lượt viết, kiểm định, chat và có thể tạo ảnh qua ImageGen. Khi dùng ImageGen, Studio kiểm tra bộ ảnh tham chiếu theo hash rồi nhập kết quả theo revision. Các hướng mở rộng gồm Gemini API trực tiếp và Claude. [Kết nối Codex](../src/truyen_ai/web_auth.py) · [Cấu hình v3](v3.md).

Hạn mức tài khoản và đếm token là hai số đo riêng. Hạn mức đến từ các cửa sổ sử dụng mà Codex trả về. Số đo job cộng theo sự kiện token, gồm input, output, cache và suy luận nếu có. Bước dùng cache, ghép media hoặc thao tác tệp có thể hoàn tất mà không phát sinh lượt AI. Dữ liệu hiển thị không dùng để đối soát hóa đơn. [Job và đếm token](../src/truyen_ai/studio_jobs.py).

## Địa chỉ, phiên và định dạng

- Server lắng nghe trên `127.0.0.1`, mặc định cổng `8765`. `Host` nhận `localhost` hoặc `127.0.0.1` với đúng cổng. Nếu có `Origin`, nó phải khớp địa chỉ của yêu cầu.
- `GET /api/bootstrap` trả danh mục cùng token của tiến trình Studio. Gửi token đó trong `X-Studio-Token` cho POST. Nạp lại token sau khi server khởi động lại. Giữ token trong bộ nhớ của script hoặc trình duyệt.
- API JSON dùng UTF-8 và giới hạn thân yêu cầu 6 MiB. `POST /api/upload` nhận byte tệp theo query string, giới hạn 48 MiB. Ảnh nhận PNG, JPEG hoặc WebP. Audio nhận WAV, MP3, M4A hoặc OGG.
- `/media/` phục vụ loại tệp hỗ trợ dưới thư mục dữ liệu. Có hỗ trợ Range để tua video. Thêm `?vtt=1` khi dùng SRT làm track WebVTT trong trình phát trình duyệt.
- Các lỗi ứng dụng trả `{ "error": "…" }`. Lỗi kiểm tra tham số hoặc phiên bản thường trả HTTP 400. Lỗi mở/ghi tệp có thể trả 409. Sai host, origin hoặc token trả 403. Khi lỗi nội bộ, xem cửa sổ server.

## Các nhóm điểm vào

| Nhóm | Đường dẫn và dữ liệu chính |
| --- | --- |
| Nạp giao diện | `GET /api/bootstrap`, `GET /api/view?story=…&chapter=…&chatId=…`, `GET /api/library?story=…`. `view` có kịch bản, báo cáo, node, revision, assets, cấu hình `automation` và job gần nhất. |
| Danh mục và dự án | `POST /api/project`, `/api/project-style`, `/api/project-trash`, `/api/project-restore`, `/api/project-purge`, `/api/chapter`. Khôi phục hoặc xóa vĩnh viễn cần đúng `deletedAt` từ `GET /api/trash`. |
| Cấu hình | `POST /api/flow` nhận `story`, `scope`, `flow` gồm `version` và `nodes`. `POST /api/settings` nhận `story`, `settings` cho model mặc định. Cấu hình tự động hóa lưu qua `/api/run`. |
| Chạy và theo dõi | `POST /api/run`, `GET /api/job?id=…`, `GET /api/active-jobs`, `GET /api/events?story=…&chapter=…`. `POST /api/job-control` nhận `story`, `chapter`, `id` và `mode` bằng `cancel` hoặc `pause`. |
| Nguồn và kịch bản | `POST /api/source`, `/api/script`, `/api/script-preview`, `/api/script-repairs`, `/api/script-repairs-apply`, `/api/script-approve-manual`, `/api/confirm`. Chọn revision theo đúng loại dữ liệu. |
| Công việc ảnh | `POST /api/image-reference`, `/api/image-prompt`, `/api/image-generate`, `/api/image-audit`, `/api/image-upscale`, `/api/image-approve`, `/api/image-run-all`, `/api/image-approve-all`, `/api/scene-group`. Batch cần bản đồ `revisions` từ mã công việc đến `imageRevision` của tất cả mục đủ điều kiện. |
| Nhập, xuất và audio | `POST /api/upload?story=…&chapter=…&kind=…&id=…&name=…&origin=…&revision=…`, `/api/bundle`, `/api/voice`, `/api/audition`. `/api/bundle` nhận mã ảnh hoặc `vbee`. |
| Video | `POST /api/confirm` cho cổng duyệt bản dựng. `GET /api/video-trash`, `POST /api/video-trash`, `/api/video-restore` cho thư viện. `videos` là danh sách khóa dạng `<chương>:<mã-bản-xuất>`. |
| Tài khoản và chat | `GET /api/account`, `GET /api/models`, `POST /api/login`, `/api/chat`, `/api/chat-create`, `/api/chat-delete`. Với chat, giữ `chatId` của cuộc trò chuyện được chọn. |

### Gửi lần chạy và lấy tiến độ

Ví dụ dùng bộ thử `chuong-thu` đã có chương 1 trên Studio cổng 8766. Các lệnh mở lượt thật trên bộ được chọn. `scope` là chuỗi `"1"` hoặc `"2"`, `step` là mã node nếu chạy riêng. Để chạy cả chương với AI, dùng `scope="2"`, `step` rỗng và `autoAll=true`.

```powershell
$truyenStudio = 'http://127.0.0.1:8766'
$truyenBootstrap = Invoke-RestMethod "$truyenStudio/api/bootstrap"
$truyenHeaders = @{ 'X-Studio-Token' = $truyenBootstrap.token }
$truyenRequest = @{
    story = 'chuong-thu'
    chapter = 1
    scope = '2'
    step = ''
    autoAll = $true
    timeoutMinutes = 60
    impactLimit = 4
} | ConvertTo-Json -Compress
$truyenJob = Invoke-RestMethod "$truyenStudio/api/run" -Method Post -Headers $truyenHeaders `
    -ContentType 'application/json; charset=utf-8' -Body $truyenRequest
Invoke-RestMethod "$truyenStudio/api/job?id=$($truyenJob.id)" |
    Select-Object state,scope,step,message,value
```

`timeoutMinutes` nhận số nguyên từ 1 đến 1440, `impactLimit` từ 0 đến 10. Ngưỡng so theo điều kiện **nhỏ hơn** với nhóm nhận xét có thể chặn. Lỗi nặng luôn chặn. Mục `advisory` trong báo cáo kiểm định mới để tham khảo, kể cả khi chọn ngưỡng 0. Khi chạy mới, cấu hình được lưu cho dự án. Khi tiếp tục đúng job, Studio đọc lại cấu hình đã ghi ở đầu lượt đó.

Với luồng thường, `autoRepair=true` bật vòng sửa ở bước duyệt kịch bản. Dùng `repairMode` là `errors` hoặc `all` cùng đúng `reviewRevision` khi chạy nút sửa hàng loạt ở cổng duyệt. `resumeJob` dùng với lượt phù hợp còn dữ liệu và cùng phiên bản nguồn. `settings.model` và `settings.effort` có thể đi cùng một yêu cầu chạy.

Job trả `id`, `state`, `sequence`, `scope`, `step`, `stepRuns`, `logs`, `value` và `resultVersion`. Trạng thái gồm `queued`, `running`, `waiting`, `done`, `error`, `cancelled` và `paused`. `waiting` cho biết đang cần xử lý ở node hiện tại. `pause` được áp dụng ở bước biên kịch để dừng sau đoạn. Hủy bằng `cancel`.

SSE gửi mảng snapshot job theo chương. Giao diện dùng `sequence` để bỏ bản cập nhật cũ và đọc lại `view` khi `resultVersion` thay đổi hoặc job kết thúc. Lượt chạy đã dừng có tệp tóm tắt trong `studio/` của chương. Giữ kết quả đã lưu khi thử chạy tiếp. [Tiến độ, log và lịch sử](kien-truc.md#giao-diện-và-job-nền).

### Dùng đúng phiên bản khi ghi

Lấy revision mới từ `GET /api/view` ngay trước thao tác ghi. `sourceRevision` dùng cho nguồn. `scriptRevision` dùng cho kịch bản và duyệt thủ công. `reviewRevision` dùng cho đề xuất, áp dụng sửa và duyệt dựa vào báo cáo. Ảnh dùng `imageRevision`. Bối cảnh dùng revision của cụm. Khi duyệt bản xem, truyền `candidateRevision` ở trường `revision` của `/api/confirm`. Nếu báo đầu vào vừa đổi, nạp lại `view` và hỏi lại người biên tập đang thao tác trước khi ghi vào bản khác.

`view.chat` và các tệp `studio/chats/` giữ lịch sử trong dữ liệu dự án. Một cuộc chat còn có mã thread của Codex. Khi chuyển máy hoặc tài khoản, có thể tiếp tục từ một cuộc chat mới nếu thread cũ không mở được. [ChatGPT và model](web-studio.md#chatgpt-và-model).

## Thêm nhà cung cấp hoặc kiểu bước

1. Dùng lớp `ChatGPTLogin` và cách truyền `provider=` vào `Studio` trong kiểm thử để xác định các hành vi cần có. Phần văn bản cần `options`, `turn`, `status` và các luồng sự kiện model, token, hủy. Tạo hình cần `generate_image` trả byte ảnh đã kiểm chứng cùng model. Giao diện tài khoản dùng `account`, `login`, `model_list`. Server gọi `close` khi dừng. [Lớp kết nối](../src/truyen_ai/web_auth.py) · [Nhà cung cấp giả lập](../tests/test_studio.py).
2. Giữ schema ở `contracts.py`, bước tái sử dụng ở `ChapterRun`, điều kiện chạy ở `ChapterState` và dàn hàng ở `Studio`/`StudioJobs`. Mỗi lần lưu dùng phiên bản đầu vào và khóa dữ liệu hiện có. Thêm tùy chọn nhà cung cấp ở cấu hình và giao diện khi đã có lớp kết nối tương ứng.
3. Kiểm thử JSON đúng schema, model và token, lỗi timeout, hủy trong lúc đợi, tái dùng kết quả, cổng chờ đầu vào và khôi phục sau lỗi. Với ảnh, thử tài khoản có và thiếu khả năng tạo ảnh. Với dữ liệu cũ, thử chuyển đổi cấu hình và giữ video đã xuất. [Nghiệm thu](nghiem-thu.md).


## Điểm vào thêm trong v3

| Điểm vào cục bộ | Kết quả |
| --- | --- |
| GET /api/gemini/account | Trạng thái Antigravity và các nhóm hạn mức tài khoản |
| GET /api/gemini/models | Model thực sự hiện trong tài khoản, gồm model đề xuất |
| POST /api/gemini/login | Mở cửa sổ Antigravity để hoàn tất đăng nhập Google |
| POST /api/vast/offers | Tra các cặp máy và model theo `vastMinRate`, `vastRate`, `vastMinutes`. Trả báo giá gồm đĩa, VRAM, RAM và phí ước tính. Không tạo hợp đồng. |
| GET /api/vast/runs?story=... | Tối đa 30 lượt gần đây của bộ, gồm các mẫu tài nguyên và từng batch |
| POST /api/vast/recover | Đối soát và hủy các máy còn ghi trong nhật ký riêng của kho dữ liệu |

Việc lưu flow dùng các điểm vào cũ. Với Đọc hiểu, `provider=gemini` dùng `geminiModel` từ Antigravity. Model Codex vẫn lưu ở `model`. Studio chuyển giá trị Gemini cũ sang trường mới khi đọc flow. Cấu hình ảnh Vast.ai nhận `imageProvider=vast`, dải `vastMinRate` và `vastRate`, `vastMinutes`, `vastBatch`, tùy chọn `vastModel` và `vastOffer`, cùng `auditModel` và `auditEffort` của ChatGPT. `vastOffer` luôn đi cùng `vastModel`. Bỏ mã offer để tự tìm máy cho model. Tên action lịch sử `gemini` của bước Khung truyện vẫn dùng cho dữ liệu flow cũ.

Các API ghi yêu cầu **X-Studio-Token** từ **/api/bootstrap** và chỉ phục vụ qua giao diện loopback. Job GPU tiếp tục dùng đường chạy, hủy, theo dõi tiến độ và nhập ảnh của Studio. Dữ liệu GPU hoạt động có mặt trong job và báo cáo bước. Việc kiểm duyệt tiếp tục ghi số token theo từng lần gọi provider.

## Tổ chức mã cho tích hợp v3

- **providers/gemini.py** quản lý Antigravity CLI, ba điểm vào model, usage, login và lượt đọc JSON theo schema. Mỗi lượt chạy trong thư mục tạm với policy của Studio. Lượt đọc không cần công cụ của agent vì Studio gửi văn bản đã tách.
- **providers/vast.py** tìm offer, kiểm tra giá và vòng đời máy, lưu journal để đối soát khi khởi tạo, lỗi hoặc hủy.
- **providers/worker.py** mở SSH riêng cho máy, cài trọng số, lấy mẫu tài nguyên và thu hồi. **providers/comfy.py** xây đồ thị và chọn batch. Studio giữ session GPU trong lúc ChatGPT kiểm ảnh và gom lượt sửa.
- **providers/gpu_profiles.py** định nghĩa GPU, bộ nhớ, đĩa và batch cho từng model. **providers/workflows/** chứa danh mục trọng số và node FLUX.2. App gọi ComfyUI qua SSH tunnel trên loopback. [Tài liệu ComfyUI Server](https://docs.comfy.org/development/comfyui-server/comms_routes).
- **prompt_library.py** đọc prompt theo vai, từ gói Studio và từ bản kịch bản của từng chương. Ảnh trả về vẫn phải khớp revision ở lớp **workflow.py**.
