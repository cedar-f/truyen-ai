# Kiến trúc và dữ liệu

## Các thành phần

```mermaid
flowchart LR
    UI["Trình duyệt · HTML, CSS và JavaScript"] <-->|"HTTP và SSE"| Web["Web Studio · Studio và StudioJobs"]
    CLI["PowerShell, CLI và Tkinter"] --> Core["ChapterRun · kịch bản, hình và media"]
    Web --> Core
    Core --> Store["Store · SQLite và tệp của từng bộ"]
    Web <-->|"JSON qua stdin và stdout"| Codex["Codex App Server"]
    Codex <-->|"Văn bản và kiểm định qua Responses"| Router["ChatGPT qua 9Router"]
    Web <-->|"Tạo và sửa ảnh"| Router
    CLI --> Exec["Codex CLI · exec"]
    Core --> Video["Giọng cục bộ và FFmpeg"]
```

| Phần cần sửa | Điểm bắt đầu |
| --- | --- |
| Điểm vào CLI, server và truy cập tệp | [`__main__.py`](../src/truyen_ai/__main__.py), [`web.py`](../src/truyen_ai/web.py) |
| Giao diện web và trạng thái trực tiếp | [`web_ui/app.js`](../src/truyen_ai/web_ui/app.js), [`panels.js`](../src/truyen_ai/web_ui/panels.js), [`editors.js`](../src/truyen_ai/web_ui/editors.js), [`app.css`](../src/truyen_ai/web_ui/app.css) |
| Loại bước, phụ thuộc, tiến độ và lịch sử chạy | [`studio_flow.py`](../src/truyen_ai/studio_flow.py), [`studio_state.py`](../src/truyen_ai/studio_state.py), [`studio.py`](../src/truyen_ai/studio.py), [`studio_jobs.py`](../src/truyen_ai/studio_jobs.py) |
| Kịch bản, chia cụm, prompt và rà ảnh | [`workflow.py`](../src/truyen_ai/workflow.py), [`contracts.py`](../src/truyen_ai/contracts.py), [`scene_art.py`](../src/truyen_ai/scene_art.py), [`image_review.py`](../src/truyen_ai/image_review.py), [`studio_repairs.py`](../src/truyen_ai/studio_repairs.py) |
| Codex, lịch sử chat, giọng và bản dựng | [`agents.py`](../src/truyen_ai/agents.py), [`web_auth.py`](../src/truyen_ai/web_auth.py), [`studio_chats.py`](../src/truyen_ai/studio_chats.py), [`voices.py`](../src/truyen_ai/voices.py), [`media.py`](../src/truyen_ai/media.py), [`comic.py`](../src/truyen_ai/comic.py) |
| ChatGPT và ảnh đính kèm | [`nine_router.py`](../src/truyen_ai/providers/nine_router.py), [`nine_router_image.py`](../src/truyen_ai/providers/nine_router_image.py), [`flow_three.js`](../src/truyen_ai/web_ui/flow_three.js) |
| Danh mục, mẫu nhân vật và đường dẫn dữ liệu | [`store.py`](../src/truyen_ai/store.py) |

## Ba flow trên giao diện và hai phạm vi trong dữ liệu

- **Flow 1** dùng `Store` và SQLite để chọn bộ, tìm chương còn chờ, nạp ảnh mẫu, thư viện bối cảnh và bản bàn giao. Một số bản bàn giao cũ được lấy thêm khi tên nhân vật xuất hiện trong đoạn hiện tại.
- **Flow 2** xử lý kịch bản từng chương với `contentOnly=true`. **Flow 3** tiếp tục trên cùng chương với `phase="production"`. Cả hai dùng phạm vi `"2"` trong tài liệu flow để giữ cấu hình và trạng thái đã lưu.
- CLI chạy `codex exec`. Web Studio gọi Codex App Server cho văn bản và kiểm định ảnh. Lượt vẽ đi thẳng tới API ảnh của 9Router.

| Vai | Đầu vào | Đầu ra |
| --- | --- | --- |
| `doc-hieu-truyen` | Đoạn chính, phần liền kề và dữ kiện nối mạch | Sự kiện có tác nhân và đối tượng, người nói và người nghe, điểm mơ hồ |
| `bien-kich-truyen` | Đoạn chính, dữ kiện, cảnh cuối của đoạn trước và phong cách | Các cảnh, mốc, địa điểm, người lên hình, ngoại trang, đạo cụ và lượt lời theo loại kể, thoại, bình |
| `kiem-dinh-kich-ban` | Nguyên văn, ngữ cảnh và cảnh của đoạn | Lỗi hoặc góp ý theo số cảnh, `impact` trên thang 0–10, sự kiện và chi tiết bàn giao |
| `chuan-bi-hinh` | Tối đa sáu khung khi tách cụm, tối đa hai khung khi soạn prompt | Mốc mở cụm, biến thể, bố trí, prompt ảnh nền, khung và mẫu nhân vật |

Skill nằm ở `.agents/skills/<tên>/SKILL.md`. Schema nằm trong [contracts.py](../src/truyen_ai/contracts.py), được dùng cả cho Codex CLI và kiểm tra cục bộ. Các phiên chạy riêng không lưu lịch sử CLI nhờ `--ephemeral`. App lưu dữ liệu làm việc và kết quả tại chương đang xử lý. Phiên chạy dùng sandbox đọc và lệnh có timeout. Hai vai chữ đầu chạy theo trình tự đoạn để nối được cảnh trước.

## Giao diện và job nền

Web Studio phục vụ trực tiếp HTML, CSS và JavaScript từ `web_ui/`. Python khởi động cả trang và API trên cùng cổng loopback. Tại mỗi lần nạp trang, `GET /api/bootstrap` trả danh mục và mã cho yêu cầu POST. Trình duyệt gửi mã đó ở header `X-Studio-Token`. Media của app được đọc qua `/media/` bên dưới thư mục dữ liệu.

| Điểm vào nội bộ | Vai trò trong giao diện |
| --- | --- |
| `GET /api/view?story=…&chapter=…` | Nạp nội dung, kết quả từng bước, ảnh, audio và lịch sử cho chương. |
| `POST /api/run`, `POST /api/chat` | Xếp chạy flow, bước hoặc lượt chat. `autoRepair` bật sửa kịch bản ở lượt thường. `autoAll` chạy và duyệt tự động, đi cùng `timeoutMinutes` và `impactLimit`. `repairMode` nhận `errors` hoặc `all` cho lượt sửa hàng loạt. |
| `GET /api/events?story=…&chapter=…` | Gửi tiến độ theo SSE. Sau khi job kết thúc, giao diện đọc lại `/api/view` để hiển thị trạng thái tính từ dữ liệu vừa ghi. |
| `GET /api/active-jobs`, `POST /api/job-control` | Theo dõi công việc của mọi tập. Yêu cầu hủy hoặc dừng sau đoạn ở đúng lượt đang chạy. |
| `POST /api/upload`, `POST /api/confirm` | Nhập tệp hoặc chốt cổng duyệt. Ảnh và âm thanh tải lên theo nội dung tệp, tối đa 48 MiB mỗi lượt. Bản hiện tại được đối chiếu khi duyệt hoặc ghi đè từ Studio. |

Mỗi flow là một đồ thị phụ thuộc theo `after` và sắp theo thứ tự topo. `studio_flow` kiểm tra mã node, loại bước, phụ thuộc, vòng lặp và revision trước khi ghi. Flow cũ có thể được bổ sung cổng ảnh hoặc đổi phụ thuộc media tương đương khi đọc. `ChapterState` xét đầu ra, phiên bản và điều kiện tiên quyết để tính trạng thái từng bước. `StudioJobs` lưu tiến độ và kết quả của lần thực thi, kể cả timeout hay lỗi. Giao diện kết hợp hai nguồn này để hiển thị bước đang làm và lịch sử của bước được chọn. [Hợp đồng API và revision](tich-hop.md).

Trong Flow 2 mặc định, giọng đọc lấy đầu vào từ kịch bản đã duyệt. Duyệt mẫu nhân vật và dựng bối cảnh lấy đầu vào từ kế hoạch hình. Dựng video chờ cả hai nhánh hình và giọng. Mã bản dựng phụ thuộc hash kế hoạch ảnh, hash manifest audio, kích thước, FPS, tùy chọn nhãn và phiên bản bố cục.

Web lưu thông tin bản xem ở `studio/candidate.json`. Khi duyệt, Studio kiểm tra lại tập ảnh, âm thanh và bản bàn giao rồi ghi `published.json`. Chế độ AI kiểm tra kỹ thuật MP4 trước khi chốt. Lệnh CLI `render` ghi `published.json` khi xuất thành công. Chương sau dùng phần `handoff` của các bản đã chốt trước đó.

Các kết quả trung gian được ghi trước khi tăng tín hiệu cập nhật trên SSE. Trình duyệt gộp các tín hiệu gần nhau rồi đọc bản mới. Khi dừng biên kịch, các đoạn đã lưu và chỉnh sửa từng đoạn ở `studio/previews/write.json`. Lượt tiếp theo lấy phần chỉnh sửa này làm đầu vào nối mạch và tra cache theo đầu vào từng đoạn. Chỉ kịch bản đầy đủ được ghi vào `script.json`.

### Vòng tự kiểm định và chốt chương

```mermaid
flowchart TD
    A["Kịch bản đã lưu"] --> B["Kiểm định theo từng đoạn"]
    B --> C{"Còn lỗi, góp ý đạt ngưỡng hoặc chưa chấm?"}
    C -->|Có| D["Khoanh cảnh và gửi các nhận xét cần sửa"]
    D --> E{"Có bản sửa khả thi?"}
    E -->|Có| F["Lưu phiên bản mới"]
    F --> B
    E -->|Chưa thể đi tiếp| H["Giữ báo cáo và dừng ở cổng duyệt"]
    C -->|Không| G["Chốt kịch bản"]
    G --> I["Tạo và duyệt mẫu, nền, khung còn thiếu"]
    G --> J["Tạo hoặc dùng lại giọng đã có"]
    I --> K["Dựng MP4 và SRT"]
    J --> K
    K --> L["Kiểm tra MP4 và ghi bàn giao"]
```

- `workflow.review` lưu báo cáo theo `script_hash`. Mỗi lượt kiểm định nhận các cảnh cần chấm và trích cảnh trước, cảnh sau để đối chiếu chỗ nối giữa hai đoạn. Một nhận xét lưu `scene` tính từ 1 trong đoạn, hoặc 0 cho toàn đoạn, cùng `severity`, `message` và `impact`. Mỗi phần còn có `segment_id`, `events`, `open_threads` và `revealed`. Backend chuẩn hóa lỗi thành 10 và giới hạn góp ý ở 0–9. Báo cáo cũ chưa có điểm vẫn đọc được. Chế độ AI kiểm định lại khi còn góp ý chưa chấm.
- `Studio._repair_script_gate` lấy mục đạt hoặc vượt ngưỡng, phân nhóm theo cảnh, áp dụng bản sửa theo đúng `reviewRevision`, rồi kiểm định lại. Nếu đầu vào đoạn còn khớp, agent dùng cache. Studio dừng khi không có bản sửa khả thi, bản sửa quay lại phiên bản đã kiểm định hoặc cùng nhóm nhận xét và điểm vẫn lặp lại sau hai vòng. Báo cáo còn mục chặn nằm ở cổng duyệt để người dùng xem.
- `ChapterRun.approve` xác nhận lại báo cáo dưới khóa ghi. Duyệt theo chế độ AI ghi `approval_method=automatic` và `approval_impact_limit`. Chạy toàn flow thường cũng có thể ghi `automatic` khi báo cáo sạch. `approval_method=manual` ghi bản duyệt bằng mắt, có thể dùng dữ kiện đọc hiểu cho bàn giao nếu chưa có báo cáo phù hợp.
- Studio lưu ngưỡng và timeout theo bộ ở `studio/automation.json`, mặc định 5/10 và 60 phút mỗi lượt AI. Lượt đang chạy dùng bản ghi trong `studio/runs/`. Đặt `--timeout <giây>` trước `web` để cấu hình thời gian chờ khi bộ chưa lưu giá trị riêng. Lượt văn bản được thử lại một lần khi Codex xác nhận đã dừng. Lượt tạo ảnh hết thời gian chờ không tự gửi lại.
- Ảnh đã duyệt và còn hiệu lực được dùng lại. Auto tạo hoặc lấy ảnh chờ, kiểm tra nhận diện, bối cảnh và độ rõ trên ảnh gốc. Nếu còn lỗi, Studio thử sửa rồi kiểm tra lại. Chênh lệch số điểm ảnh không kích hoạt sửa, phóng to hay kiểm tra lại. Các trường hợp còn vướng dừng tại cổng ảnh. Cổng thủ công hoặc voice yêu cầu nhập tệp giữ trạng thái chờ tới khi có đầu vào. Khi hoàn tất render, Studio xác nhận MP4 có hình, audio và phụ đề đọc được cùng tệp SRT trước khi ghi bàn giao.

## Tổ chức dữ liệu

```text
data/
  project.sqlite3
  _studio/previews/         Mẫu nghe giọng
  stories/<ma-bo>/
    voices.json             Giọng mặc định và giọng theo vai
    backgrounds.json        Bối cảnh duyệt theo địa điểm, biến thể và phong cách
    studio/
      settings.json         Model mặc định
      automation.json       Timeout theo phút và ngưỡng ảnh hưởng của chế độ AI
      flow-1.json           Flow của bộ, nếu người dùng đã lưu
      flow-2.json
      video-trash.json      Phiên bản video đã chuyển vào Thùng rác
      versions/             Các bản cấu hình flow
    chapters/<so-chuong>/
      source.txt
      segments.json
      reading.json
      jobs/                 Kết quả agent và nhật ký CLI
      script.json
      review.json
      approved.json
      versions/             Bản nguồn hoặc kịch bản trước lần sửa
      image-jobs.json       Cụm cảnh, ảnh chuẩn và công việc hình
      studio/
        cache/              Kết quả agent của Web Studio
        steps.json          Đầu ra và dấu phiên bản của bước
        step-runs.json      Thời gian, model, log và số đo các lần chạy gần nhất
        flow-status.json    Kết quả hoặc điểm dừng gần nhất của flow
        runs/               Cấu hình tại đầu các lượt chạy
        chats/              Hội thoại của chương
        repairs/            Đề xuất sửa kịch bản theo bản kiểm định
        image-reviews/      Cảnh báo và prompt sửa theo phiên bản ảnh
        previews/           Kết quả trung gian theo batch đọc, viết, kiểm định và chuẩn bị ảnh
        candidate.json      Bản video chờ xem và duyệt
      assets/               Tệp đã nhập theo mã và hash
      gemini/               Bộ tệp được xuất theo yêu cầu
      vbee/                 Văn bản theo mã lượt lời và bộ tệp nhập Vbee
      audio.json            Nguồn âm thanh và hash lời đọc
      audio/
      renders/<ma-ban-xuat>/chuong.mp4
      renders/<ma-ban-xuat>/chuong.srt
      published.json
```

SQLite lưu mã bộ, số chương và phiên bản mẫu ảnh theo nhân vật. Các bảng tham chiếu đều có mã bộ. Kịch bản gắn mỗi cảnh với mã đoạn. App cấp mã khung `s001` và mã lời `s001-l01`. Đồng bộ media dùng các mã này.

`deleted_at` trong bảng `stories` điều khiển Thùng rác. Thư mục của bộ đã chuyển vào Thùng rác vẫn ở trong cây `stories/` đến khi xóa vĩnh viễn. Các đường dẫn asset tương đối theo thư mục dữ liệu, nên chuyển cả SQLite lẫn cây tệp khi đổi máy. [Cách khôi phục](van-hanh.md#sao-lưu-và-khôi-phục-dữ-liệu).

Thùng rác video ghi dấu theo số tập và mã bản xuất. Danh sách video bỏ qua các mục đã ẩn. MP4, SRT và dữ kiện bàn giao còn trong dữ liệu để khôi phục hoặc để chương sau kế thừa.

## Kế thừa và sửa từng phần

- Chương sau tải trạng thái kết thúc từ bản đã xuất gần nhất trước nó. Hồ sơ mặt được tra theo mã bộ và tên nhân vật trong kịch bản. Dùng một tên chuẩn cho các biệt danh chỉ cùng một nhân vật.
- Khoá `timeline` biểu thị mạch thời gian. Một giá trị trang phục, đạo cụ hoặc địa điểm rỗng sẽ lấy trạng thái gần nhất trong mạch tương ứng. Đặt khóa khác cho một hồi tưởng độc lập. Ghi một giá trị cụ thể khi ngoại trang hoặc vị trí đạo cụ đổi.
- Mỗi kế hoạch ảnh giữ phiên bản mẫu đã duyệt đang được dùng. Ảnh mẫu tạo lại đi qua bước duyệt trước khi thay phiên bản đó. Studio đánh dấu riêng các khung có mã nhân vật trong danh sách tham chiếu, kể cả với kế hoạch ảnh cũ chưa chia cụm. Các ảnh phiên bản trước vẫn còn trên đĩa.
- Mỗi cụm liên kết ảnh chuẩn đã duyệt. Dấu vết của khung ghi bố trí đầu cảnh, phiên bản mẫu, ảnh chuẩn và prompt. Khi thay đổi một trong các đầu vào đó, khung tương ứng cần tạo lại. Kế hoạch cũ được giữ ở quy trình trước đến khi chạy lại **Chuẩn bị tạo hình**.
- Khi tạo mới hoặc vẽ lại toàn bộ khung và bối cảnh, Studio gửi `size` theo khổ dựng cho 9Router. Mẫu tham chiếu mới dùng kích thước tự động. Khi chỉnh ảnh, Studio yêu cầu kích thước ảnh nguồn hoặc vùng cắt có lề rồi ghép vùng sửa về ảnh gốc. Kích thước yêu cầu không bảo đảm kích thước nhận được.
- Kiểm định ảnh gửi khung hiện tại cùng ảnh chuẩn, mẫu nhân vật, phụ kiện và khung trước phù hợp cho ChatGPT qua 9Router. Cảnh báo và prompt sửa lưu theo phiên bản đầu vào. Ảnh cần phóng hơn 1,25 lần khi dựng có thông báo riêng. Lỗi tỷ lệ làm mất diện tích trình bày và lỗi độ rõ nhìn thấy được vẫn qua kiểm định. Chỉ khi người dùng chọn tăng kích thước thủ công, ảnh mới được lưu riêng và cần kiểm định lại.
- Một kết quả Codex được tra theo vai, mã đoạn/cảnh, đầu vào, schema và nội dung skill. File JSON được thay thế nguyên tử. Khóa ghi theo mã bộ giữ trạng thái ổn định khi mở nhiều cửa sổ.
- Sau khi đổi kịch bản, kiểm định và duyệt lại để sinh kế hoạch ảnh tương ứng. Bộ tệp Vbee có mã chương và hash cho từng câu, đối chiếu với kịch bản đã duyệt khi nhập. Giọng cục bộ được tạo lại khi câu, cảm xúc hoặc giọng đã gán thay đổi. Ráp video tạo bản xuất riêng theo tập ảnh và tiếng hiện dùng.

`studio_flow.step_inputs` xác định phần cấu hình tham gia tính dấu phiên bản của node, cùng với revision của các node phụ thuộc. Tên và ghi chú hiển thị, model và mức suy luận được lưu để dùng cho lượt sau. Các thay đổi như chỉ dẫn biên kịch và nhánh phụ thuộc có thể làm khác đầu vào. Kiểm tra sự khớp của hash trên các tệp liên quan nếu trạng thái bước và lịch sử thực thi khác nhau. [Thao tác và phạm vi chạy lại](web-studio.md#chỉnh-flow-và-điều-kiện-chạy-lại).

## Trình bày thời điểm và suy nghĩ

`timeline` lưu mạch dùng để kế thừa trạng thái nhân vật. `narrative_mode` lưu lớp kể để tách cụm và hướng dẫn cách thể hiện bằng ảnh. Studio mặc định ẩn các nhãn **Hiện tại**, **Hồi tưởng** và **Suy nghĩ**. Ngoại trang dùng khóa tên chuẩn của vai, ví dụ Đường Tăng vẫn là cùng một hồ sơ khi kịch bản gọi ông là Kim Thiền Tử trong lời kể.

## Sản xuất hình và giọng

Mỗi cảnh kịch bản có một khung tĩnh. Các khung cùng cụm chia sẻ bối cảnh, còn mỗi khung quy định góc máy và diễn xuất riêng. `comic.page_groups` ghép tối đa ba khung liền nhau theo địa điểm, `timeline`, lớp kể và cụm. `comic.page_boxes` chọn kích thước ô theo storyboard. Khung đang phát được làm nổi. Kết xuất đang dùng `SHOW_BALLOONS=False`. `COMIC_VERSION` tham gia khóa bản xuất để Studio dựng lại khi thuật toán ghép ảnh thay đổi. [Bố cục trang](../src/truyen_ai/comic.py).

### Dữ liệu bổ sung trong v2

| Tệp hoặc bảng | Nhiệm vụ |
| --- | --- |
| `character-designs.json`, `design-versions/` và `design-assets/` | Hồ sơ theo mã nhân vật, dữ kiện tham khảo, ảnh so tỷ lệ và ảnh đạo cụ. Phiên bản ảnh được giữ theo hash tệp. |
| `design-source-drafts.json` | Kết quả tra cứu đang chờ đối chiếu nguồn. |
| `backgrounds.json` | Phiên bản nền và vật mốc trên mặt bằng. Các nền tiếp tục dùng lại theo bộ. |
| `image-jobs.json` | Vai trò của ô, mã vật mốc được chọn, liên kết hồi tưởng và phiên bản hồ sơ được áp dụng. `shot_basis` xác định khung cần mở lại. |
| `usage_attempts` và `usage_calls` | SQLite ghi từng lần chạy bước và các lượt gọi con. Có thể lọc tài khoản hoặc model theo lượt gọi. |

Studio tra chỉ mục FTS5 tạm trên các khung đã duyệt của chương trước trong cùng bộ. Liên kết đã chọn lưu với đường dẫn ảnh bất biến. Job đọc hiểu có thể dùng tối đa hai lượt đồng thời và lưu kết quả theo mã đoạn. Nhánh giọng chạy độc lập với nhánh duyệt hình khi đủ kịch bản. App so hash kịch bản và cấu hình giọng trước khi ghi từng lượt âm thanh. Khi ghép video, Studio chờ cả hai đầu vào. [Hướng dẫn v2](v2.md).

Studio tạo và sửa ảnh bằng ChatGPT qua 9Router. Ảnh tham chiếu đi kèm theo vai trò và thứ tự trong prompt. Giọng cục bộ dùng Piper hoặc VieNeu. Có thể gán giọng cho cả bộ và ghi đè theo vai. Với Vbee, ứng dụng xuất lời theo mã rồi ánh xạ âm thanh vào từng lượt. `media.render` ghép tiếng, căn SRT theo thời lượng thực tế và mã hóa video bằng FFmpeg. [Ghép hình, tiếng và phụ đề](../src/truyen_ai/media.py).

## Phát triển và kiểm thử

- Khi sửa quy trình, bắt đầu từ loại bước ở `studio_flow.py`, điều kiện sẵn sàng ở `studio_state.py` và thực thi ở `studio.py`. Soát việc mở lại đầu ra khi nội dung thay đổi, cập nhật Studio của bước và kiểm thử một flow đã lưu từ phiên bản cũ.
- Khi sửa prompt agent, xem `.agents/skills/` và schema tương ứng. Các kết quả đã lưu dùng khóa theo prompt và đầu vào. Dùng một chương thử để kiểm tra cách nối đoạn và dữ liệu trả về.
- Khi sửa nhập hoặc tạo media, giữ mã khung, mã lượt lời và việc kiểm tra phiên bản khi ghi. Dùng thư mục dữ liệu thử để kiểm tra cả thao tác chạy lại và tái sử dụng ảnh, tiếng.
- Chạy bộ kiểm thử từ môi trường dự án. `test_studio.py` kiểm tra điều phối, duyệt, tạo hình và trạng thái. `test_workflow.py` kiểm tra hợp đồng dữ liệu, kế thừa, nhập media và xuất bằng FFmpeg. `test_comic.py` kiểm tra cách ghép khung, nhịp dựng và chế độ tắt bong bóng. [Quy trình nghiệm thu](nghiem-thu.md).

## Tham chiếu kỹ thuật

- [Codex CLI chạy từ script](https://learn.chatgpt.com/docs/non-interactive-mode) và [skill của Codex](https://learn.chatgpt.com/docs/build-skills).
- [VieNeu v3 Turbo](https://huggingface.co/pnnbao-ump/VieNeu-TTS-v3-Turbo) và [Vbee AIVoice](https://help.vbee.vn/huong-dan-su-dung/chuyen-van-ban/giao-dien-may-tinh/chuyen-van-ban).
- [Piper](https://github.com/OHF-Voice/piper1-gpl), [model tiếng Việt](https://huggingface.co/rhasspy/piper-voices/tree/main/vi/vi_VN/vais1000/medium) và [FFmpeg](https://ffmpeg.org/ffmpeg.html).
