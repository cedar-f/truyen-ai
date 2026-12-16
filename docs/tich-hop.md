# Tích hợp và API cục bộ

Tài liệu dành cho người bảo trì Web Studio, script vận hành và tích hợp mới. API này chạy cùng giao diện trên máy Windows. Các tên trường bám theo mã nguồn hiện hành. [Điểm vào HTTP](../src/truyen_ai/web.py) · [Kiến trúc](kien-truc.md).

## Nhà cung cấp và phạm vi hỗ trợ

| Thành phần | Đường tích hợp | Phần thực hiện được |
| --- | --- | --- |
| ChatGPT qua 9Router | [NineRouterLogin](../src/truyen_ai/providers/nine_router.py) gọi Codex App Server qua Responses, gửi yêu cầu vẽ trực tiếp tới API ảnh. | Văn bản, chat, tạo và sửa ảnh, kiểm định ảnh với model có thị giác. |
| Codex trực tiếp | `ChatGPTLogin` dùng phiên đăng nhập trên máy nếu tắt 9Router. | Văn bản và chat. Thao tác vẽ đòi hỏi kết nối 9Router đang bật. |
| Codex khi dùng CLI | `agents.Codex` gọi `codex exec` với schema và skill theo vai. Lấy thông tin xác thực từ CLI đã đăng nhập trên máy. | Chạy các vai chữ và soạn prompt. Lệnh ảnh của Truyện AI xuất, nhập và duyệt tệp. |
| Gemini | Antigravity CLI | Đọc hiểu khi bước này được cấu hình dùng Gemini. |
| Piper và VieNeu | Runtime Python cục bộ và model giọng. Cài bằng `setup.ps1 -Voice` hoặc `-VieNeu`. | Nghe thử, gán giọng mặc định hoặc theo vai, tạo lại các lượt cần thiết. VieNeu tải model ở lần tạo đầu nếu cache còn thiếu. |
| Vbee và tệp thu ngoài | Xuất `job.json` và TXT theo mã lượt. Nhập MP3/WAV phù hợp hoặc tải từng lượt lên Studio. | Sử dụng audio đã tạo, kiểm tra mã và bản kịch bản. Tạo audio Vbee trong dịch vụ Vbee. |

Khi lưu ảnh, Studio đối chiếu phiên bản đầu vào với `imageRevision`. Việc đổi prompt hay ảnh mẫu trong khi chờ có thể làm yêu cầu cũ hết hiệu lực. [Đóng gói ảnh tham chiếu](../src/truyen_ai/providers/nine_router_image.py) · [Kết nối Codex](../src/truyen_ai/web_auth.py).

Hạn mức tài khoản và đếm token là hai số đo riêng. Hạn mức đến từ các cửa sổ sử dụng mà Codex trả về. Số đo job cộng theo sự kiện token, gồm input, output, cache và suy luận nếu có. Bước dùng cache, ghép media hoặc thao tác tệp có thể hoàn tất mà không phát sinh lượt AI. Dữ liệu hiển thị không dùng để đối soát hóa đơn. [Job và đếm token](../src/truyen_ai/studio_jobs.py).

## Địa chỉ, phiên và định dạng

- Server lắng nghe trên `127.0.0.1`, mặc định cổng `8776`. `Host` nhận `localhost` hoặc `127.0.0.1` với đúng cổng. Nếu có `Origin`, nó phải khớp địa chỉ của yêu cầu.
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

Ví dụ dưới đây khởi chạy kịch bản trên bộ thử `chuong-thu` có chương 1, cổng 8766. Lệnh thực hiện lượt AI thật. `scope` là chuỗi `"1"` cho cả bộ hoặc `"2"` cho từng chương. Trong giao diện, Flow 2 gửi `contentOnly=true` và Flow 3 gửi `phase="production"` trên cùng phạm vi chương. Dùng `step` khi chạy riêng một bước.

```powershell
$truyenStudio = 'http://127.0.0.1:8766'
$truyenBootstrap = Invoke-RestMethod "$truyenStudio/api/bootstrap"
$truyenHeaders = @{ 'X-Studio-Token' = $truyenBootstrap.token }
$truyenRequest = @{
    story = 'chuong-thu'
    chapter = 1
    scope = '2'
    step = ''
    contentOnly = $true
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

Với chương v8 đã chốt đủ khung, `POST /api/sequence-report` nhận `story`, `chapter` và `revision` bằng `artRevision` hiện hành. Tác vụ `kind=sequence` có tiến độ riêng tại `sequenceJob`, có thể hủy qua `/api/job-control` và chỉ ghi góp ý vào `sequenceReview` của đúng phiên bản. Flow 3 tự động không gọi báo cáo này.

SSE gửi mảng snapshot job theo chương. Giao diện dùng `sequence` để bỏ bản cập nhật cũ và đọc lại `view` khi `resultVersion` thay đổi hoặc job kết thúc. Lượt chạy đã dừng có tệp tóm tắt trong `studio/` của chương. Giữ kết quả đã lưu khi thử chạy tiếp. [Tiến độ, log và lịch sử](kien-truc.md#giao-diện-và-job-nền).

### Dùng đúng phiên bản khi ghi

Lấy revision mới từ `GET /api/view` ngay trước thao tác ghi. `sourceRevision` dùng cho nguồn. `scriptRevision` dùng cho kịch bản và duyệt thủ công. `reviewRevision` dùng cho đề xuất, áp dụng sửa và duyệt dựa vào báo cáo. Ảnh dùng `imageRevision`. Bối cảnh dùng revision của cụm. Khi duyệt bản xem, truyền `candidateRevision` ở trường `revision` của `/api/confirm`. Nếu báo đầu vào vừa đổi, nạp lại `view` và hỏi lại người biên tập đang thao tác trước khi ghi vào bản khác.

`view.chat` và các tệp `studio/chats/` giữ lịch sử trong dữ liệu dự án. Một cuộc chat còn có mã thread của Codex. Khi chuyển máy hoặc tài khoản, có thể tiếp tục từ một cuộc chat mới nếu thread cũ không mở được. [ChatGPT và model](web-studio.md#chatgpt-và-model).

## Thêm nhà cung cấp hoặc kiểu bước

1. Dùng lớp `ChatGPTLogin` và cách truyền `provider=` vào `Studio` trong kiểm thử để xác định các hành vi cần có. Phần văn bản cần `options`, `turn`, `status` và các luồng sự kiện model, token, hủy. Tạo hình cần `generate_image` trả byte ảnh đã kiểm chứng cùng model. Giao diện tài khoản dùng `account`, `login`, `model_list`. Server gọi `close` khi dừng. [Lớp kết nối](../src/truyen_ai/web_auth.py) · [Nhà cung cấp giả lập](../tests/test_studio.py).
2. Giữ schema ở `contracts.py`, bước tái sử dụng ở `ChapterRun`, điều kiện chạy ở `ChapterState` và dàn hàng ở `Studio`/`StudioJobs`. Mỗi lần lưu dùng phiên bản đầu vào và khóa dữ liệu hiện có. Thêm tùy chọn nhà cung cấp ở cấu hình và giao diện khi đã có lớp kết nối tương ứng.
3. Kiểm thử JSON đúng schema, model và token, lỗi timeout, hủy trong lúc đợi, tái dùng kết quả, cổng chờ đầu vào và khôi phục sau lỗi. Với ảnh, thử tài khoản có và thiếu khả năng tạo ảnh. Với dữ liệu cũ, thử chuyển đổi cấu hình và giữ video đã xuất. [Nghiệm thu](nghiem-thu.md).


## Kết nối 9Router

| Điểm vào Studio | Kết quả |
| --- | --- |
| `GET /api/9router` | Trả `url`, `hasKey`, `enabled`. Không trả khóa đã lưu. |
| `POST /api/9router` | Nhận `url`, `key`, `enabled`. Chỉ giữ khóa cũ khi URL đã chuẩn hóa không đổi. Lưu bằng Windows Credential Manager theo kho dữ liệu. |
| `POST /api/9router/check` | Đọc `/models` bằng cấu hình đã lưu, trả số model văn bản. Lượt này không gọi API ảnh. |
| `GET /api/gemini/account`, `GET /api/gemini/models`, `POST /api/gemini/login` | Xem trạng thái, lấy model và mở kết nối Antigravity khi dùng Gemini cho đọc hiểu. |

API URL thường bao gồm `/v1`. Studio nối thêm các đường dẫn dưới đây khi gọi 9Router.

- **Văn bản và kiểm định** dùng `/responses`. Codex App Server gửi ảnh kiểm tra, các mẫu liên quan và schema của báo cáo. Model có `capabilities.vision=false` bị từ chối cho lượt đọc ảnh.
- **Tạo và sửa ảnh** dùng `POST /images/generations?response_format=binary` với `model=cx/gpt-image-2.6-sunburst`, `quality=high` và `response_format=b64_json`. Trường `images` chứa các data URL theo thứ tự, bỏ qua trường này khi vẽ chỉ từ mô tả. Ảnh cần sửa luôn đi trước các mẫu.
- **Giới hạn** là bốn tệp đầu vào, tổng 16 MiB trước mã hóa. Studio giữ nguyên tệp khi đủ chỗ. Nếu có nhiều hơn bốn ảnh, các mẫu sau ảnh đầu được ghép thành bảng, có vị trí từng hàng và cột trong prompt. Bộ ảnh quá lớn có thể được nén trong bộ nhớ. Nếu thiếu tệp, dừng trước khi gửi. Các tệp đã lưu giữ nguyên.
- **Kết quả** là PNG trực tiếp hoặc PNG trong `data[0].b64_json`, phản hồi tối đa 48 MiB. Studio không tự theo chuyển hướng HTTP hoặc gửi lại lượt tạo ảnh khi kết nối bị gián đoạn. Lỗi 429 có thể kèm số giây cần chờ. Kiểm tra lịch sử 9Router trước khi thử lại.

Tên action lịch sử `gemini` của bước duyệt khung được giữ để mở tài liệu flow cũ. Nó không quyết định dịch vụ tạo ảnh.
