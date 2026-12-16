# 07 · API, tích hợp, bí mật và kiểm soát chi phí

## Ranh giới

Web nội bộ bind `127.0.0.1`. Dùng `http://127.0.0.1:8776` hoặc `http://localhost:8776`, giữ nhất quán hostname khi gửi Origin. Chỉ chấp nhận Host đúng cổng. Nếu có Origin, phải trùng nguồn HTTP đó. POST cần `X-Studio-Token` lấy từ bootstrap của cùng phiên. Sau restart nạp lại trang. Token không phải khóa 9Router, không đưa vào log, URL, tài liệu hay lệnh lưu trong lịch sử. Không để lộ bootstrap.

Máy chủ dành cho người dùng cục bộ. Không xem đây là xác thực nhiều người dùng. Không mở bind công cộng, chuyển tiếp port hay dùng proxy ra Internet theo mặc định. Dữ liệu GET có thể chứa toàn văn truyện, chat, đường dẫn, ảnh và thông tin tài khoản. Dùng máy, tài khoản Windows, phân quyền ổ đĩa và kênh chuyển phù hợp.

## Kiểm tra chỉ đọc

```powershell
$Base = 'http://127.0.0.1:8776'
$Story = 'bo-mau'
$Chapter = 1
$Jobs = Invoke-RestMethod "$Base/api/active-jobs"
$Jobs | Select-Object id,story,chapter,kind,state,stepAction,stopRequested
$View = Invoke-RestMethod "$Base/api/view?story=$Story&chapter=$Chapter"
$View.steps.'2' | Select-Object id,action,status
$View | Select-Object approved,manualApproval,automaticApproval,scriptRevision
$View.editorial.after
```

`GET /api/view` là snapshot khá lớn. Không tải cả chương mỗi giây. Để lấy tiến độ, dùng `GET /api/job?id=<id>` đối với job còn trong tiến trình hoặc `GET /api/events?story=bo-mau&chapter=1`. SSE dùng `text/event-stream` với `data:` và keepalive. Mất kết nối thì lấy lại snapshot, đối chiếu trạng thái và revision trước khi quyết định gửi tiếp. Job cũ có thể chỉ còn lịch sử trên đĩa.

## Gửi yêu cầu ghi có kiểm soát

Ví dụ sau tạo bộ và một chương **chỉ trên server thử cổng 8876 với data tách biệt**. Dùng mã bộ chưa tồn tại. Không gọi AI. Không in biến header. POST JSON dùng UTF-8. Cần quyết định riêng trước khi gọi endpoint dùng phí, duyệt, xóa, di chuyển hoặc phát hành.

```powershell
$Base = 'http://127.0.0.1:8876'
$Headers = @{ 'X-Studio-Token' = (Invoke-RestMethod "$Base/api/bootstrap").token }
function Invoke-StudioDemoPost([string]$Path, [hashtable]$Value) {
    $Json = $Value | ConvertTo-Json -Depth 20 -Compress
    Invoke-RestMethod -Method Post -Uri "$Base/api/$Path" -Headers $Headers -ContentType 'application/json; charset=utf-8' -Body ([Text.Encoding]::UTF8.GetBytes($Json))
}
Invoke-StudioDemoPost 'project' @{story='bo-mau'; title='Bộ kiểm tra'}
Invoke-StudioDemoPost 'chapter' @{story='bo-mau'; chapter=1; title='Bến đò'; source='Mây đến bến. Con đò chưa về.'}
Remove-Variable Headers
```

### Hợp đồng thường dùng

| Yêu cầu | Dữ liệu và hành vi |
|---|---|
| `POST /api/run` nội dung | `story`, `chapter` số, `scope` chuỗi 2, `contentOnly=true`. Thêm `step` là ID node để chạy riêng hoặc `autoAll=true` cho tự động |
| `POST /api/run` sản xuất | `scope="2"`, `phase="production"`, `autoAll=true`, `scriptRevision` hiện tại, `stopAtReader=true`. Không dùng cùng contentOnly |
| Tiếp tục | `resumeJob` chứa đúng job trước. Cấu hình lượt, chương, script và điều kiện chờ phải khớp. Không gửi song song hai lệnh resume |
| `POST /api/job-control` | `story`, `chapter`, `id` và `mode=pause` hoặc `cancel`. Chờ trạng thái thực tế sau yêu cầu |
| `POST /api/clusters` | `story`, `firstChapter`, `lastChapter`, `contentOnly`. Các số phải liên tục, tránh trùng dải |
| `POST /api/world-bible` | `action` là config, add, hide, location-lock, build, art hoặc migrate. Ba thao tác cuối có thể dùng AI. Migrate có thể đánh dấu thay ảnh |
| `POST /api/reader-ai` | `story`, `chapter`, `revision` plan, `id`, `action` insert hoặc replace, `instruction`. Chèn cần cut và before. Trả đề xuất để chọn |
| `POST /api/reader-edit` | `revision` plan, ID hàng, action, file hợp lệ hoặc undo/delete. Áp dụng thay đổi trả về focus và revision mới |
| `POST /api/confirm` | `scope`, `id` node, `revision` của đối tượng, `reviewRevision` và `acceptErrors` nếu cần. Phải xác định đang xác nhận loại tài sản nào |
| `POST /api/image-approve` | Kiểm tra item đúng revision. `manual=true` biểu thị người dùng chủ động duyệt tay. Không gửi mặc định |
| `POST /api/upload` | Bytes thô. Query chứa kind, name có đuôi, story, chapter và trường theo loại. Không gửi multipart. Upload ảnh trình đọc còn cần thông tin thao tác |

Ví dụ payload khởi động đến Đọc truyện, có phát sinh chi phí khi thật sự gửi:

```json
{
  "story": "bo-mau",
  "chapter": 1,
  "scope": "2",
  "phase": "production",
  "autoAll": true,
  "stopAtReader": true,
  "scriptRevision": "<giá trị lấy từ view>",
  "impactLimit": 4,
  "timeoutMinutes": 60
}
```

`timeoutMinutes` chấp nhận 1–1440, là giới hạn mỗi lượt AI. `impactLimit` từ 0–10. Các giới hạn riêng của QA và Director vẫn có hiệu lực. Không dùng ngưỡng này thay thế ngân sách. Phản hồi job có ID không có nghĩa tác vụ đã hoàn thành. Endpoint không có cam kết yêu cầu lặp sẽ miễn phí hay không gây thay đổi.

## Giới hạn và lỗi

- Body JSON tối đa 6 MiB và phải là object. Upload thô tối đa 48 MiB. Chuỗi nguồn chương tối đa 2.000.000 ký tự ở API thêm chương. Ảnh hỗ trợ PNG, WebP, JPG, JPEG. Audio WAV, MP3, M4A, OGG. Sách EPUB. Kiểm tra thêm giới hạn của từng thao tác trong mã.
- `400` thường do dữ liệu, bước, trạng thái, revision hoặc quy tắc nghiệp vụ. `403` liên quan Host, Origin hoặc token. `409` trong lớp xử lý lỗi I/O cần kiểm tệp đang mở, quyền, ổ đĩa. `500` cần ghi thời gian và đọc stderr máy chủ. Lỗi dịch vụ ngoài có thể nằm ở job dù POST ban đầu thành công.
- Các endpoint còn lại, bao gồm chat, chỉnh hồ sơ, khóa, thư viện, thùng rác, phiên bản và phạm vi, có tại [bảng API](13-bang-api.md). Không thử purge trên bộ thật. Lưu ý `deletedAt` ở khôi phục/xóa vĩnh viễn và chọn phiên bản video đúng.

## Luồng dữ liệu ra ngoài

| Thành phần | Kênh | Nội dung cần kiểm soát |
|---|---|---|
| 9Router · danh mục | GET models bằng kết nối đã lưu | Khóa cấp cho đúng URL, danh sách model |
| Lập kế hoạch, chữ, QA hình | Codex CLI app-server qua stdio, cấu hình provider Responses trỏ 9Router | Prompt, văn bản, thông tin thế giới, trích sách, ảnh liên quan |
| Tạo hoặc sửa ảnh | POST images/generations tới API URL đã lưu | Prompt và ảnh tham chiếu, ảnh sửa hoặc vùng được chọn |
| Gemini | Antigravity khi chọn đọc hiểu Gemini | Văn bản phân đoạn và dữ liệu ngữ cảnh |
| VieNeu/Piper/FFmpeg | Xử lý cục bộ, có thể cần tải phụ thuộc và trọng số | Giọng, audio, cache, bản dựng |
| Vbee hoặc nhà cung cấp ngoài | Người vận hành xuất gói và nhập kết quả | Văn bản, ảnh và quyền xử lý tại bên thứ ba |

`RouterConfig` nhận http/https, không cho username, password, query hay fragment trong URL. Một số hậu tố endpoint được chuẩn hóa về base. Đổi URL phải nhập key cho đích mới. `TruyenAIStudio.9Router.` cộng 16 ký tự đầu của digest đường dẫn data đã casefold là tên mục Windows Credential Manager. Không tìm cách xuất bí mật. Người nhận đăng nhập hoặc nhập khóa của họ. Tránh ghi env, debug dump, cookie, token, file cấu hình xác thực vào Git.

Mặc định kiểm định `cx/gpt-6.3-astra` với `xhigh`. Model ảnh trong adapter `cx/gpt-image-2.6-sunburst`. Model biên kịch, đọc hiểu và override có thể khác theo bộ và bước. `/api/9router/check` kiểm danh sách. Sau khi đổi URL hoặc quyền, thử một bộ nhỏ có ước tính chi phí. Nếu POST ảnh bị mất kết nối, kiểm tra log, lần tính phí và tệp thật trước khi gửi lại.

## Theo dõi chi phí

Mở Nhật ký token. `GET /api/usage` lọc story, chapter, scope, step, state, model, account, from và until theo Unix time, khoảng đầu bao gồm và cuối loại trừ. Dùng `/api/usage-calls?id=<attempt>` để xem chi tiết. Một attempt có thể gồm nhiều call. Token đầu vào cache và token suy luận có thể là thành phần của tổng, không cộng chồng. Số lượt tạo ảnh và giá router phải đối chiếu riêng với bên cấp dịch vụ. Thiếu thông tin usage không chứng minh lượt miễn phí.

Ghi giới hạn bằng tiền, số ảnh hoặc số lượt được phép trước khi chạy. Khi gần ngưỡng, dừng ở checkpoint và xin quyết định người phụ trách. Không có cam kết tự chặn mọi chi phí bằng timeout.
