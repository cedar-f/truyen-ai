# Hướng dẫn chạy và duyệt chương

Các lệnh dưới đây quản lý chương, xuất prompt, nhập ảnh, xử lý giọng và dựng video. Để Studio tự gửi ảnh tham chiếu khi vẽ hoặc sửa, mở [Flow 3 với ChatGPT qua 9Router](web-studio.md#dựng-và-duyệt-hình).

## Cài trên Windows

- Mở PowerShell tại thư mục chứa `README.md`. Máy cần kết nối để tải runtime và để Codex gọi dịch vụ.
- Chạy `.\scripts\setup.ps1 -Voice -VieNeu` để cài Piper và VieNeu vào `.runtime/`. Thêm `-ExtraVoices` để lấy hai giọng Piper bổ sung. Cài với `.\scripts\setup.ps1` nếu quy trình chỉ nhập tệp âm thanh. Lần đầu tạo giọng VieNeu tải model công khai về máy.
- Chạy `.\scripts\run.ps1 doctor` để kiểm tra đường dẫn. Codex CLI phải có trên PATH hoặc được truyền qua `--codex`. Đăng nhập bằng `codex login` nếu trạng thái yêu cầu. Khi nhận lại dữ liệu từ người khác, trỏ `--data` vào thư mục chứa SQLite. [Cài đặt và khôi phục](van-hanh.md).
- Mở app bằng `.\scripts\run.ps1 gui`. Có thể dùng các lệnh bên dưới từ PowerShell.

Web Studio dùng `.\scripts\run.ps1 web --open`. Nút **Run all with AI** và cấu hình ngưỡng ảnh hưởng theo dự án nằm trong Flow 2 của Web Studio. Các lệnh dưới đây dành cho vận hành từng phần hoặc xử lý lại trên cùng dữ liệu. [Các chế độ chạy của Web Studio](web-studio.md#chạy-và-duyệt).

## Chạy theo CLI

Có thể gọi [script cả bộ](../scripts/flow-01-ca-bo.ps1) để nhập mục lục và tiếp tục chương đang chờ, hoặc [script từng chương](../scripts/flow-02-tung-chuong.ps1) để chọn một chương cụ thể. Hai flow lưu tiến độ theo cùng hồ sơ với app. [Bàn giao giữa hai flow](../flow-01-ca-bo.md) · [Các bước chạy Flow 2](../flow-02-tung-chuong.md).

Ví dụ dùng mã bộ `hac-am-tay-du`, chương 1. Hai lệnh nhập dành cho bộ/chương mới. Với chương đã có, bắt đầu ở bước cần tiếp tục.

```powershell
.\scripts\run.ps1 add-story hac-am-tay-du 'Hắc Ám Tây Du' --style 'Tranh thủy mặc huyền huyễn'
.\scripts\run.ps1 add-chapter hac-am-tay-du 1 'Chuyện xưa' .\examples\hac-am-tay-du\chuong-01.txt
.\scripts\run.ps1 --effort low draft hac-am-tay-du 1 --chunk-chars 690 --scenes-per-segment 2
.\scripts\run.ps1 review hac-am-tay-du 1
.\scripts\run.ps1 approve hac-am-tay-du 1
.\scripts\run.ps1 --effort low prepare hac-am-tay-du 1
.\scripts\run.ps1 jobs hac-am-tay-du 1
```

`draft` đã gọi kiểm định. Dùng `review` sau khi chỉnh `script.json` hoặc khi cần làm mới báo cáo. Thứ tự của `sections` theo `segments.json`. Hai bản ghi kịch bản và kiểm định phải khớp khi duyệt. Lỗi cần sửa, kiểm định lại hoặc xác nhận rõ bằng `approve --accept-errors`. `review.json` lưu điểm `impact` cho từng mục, lỗi 10 và góp ý 0–9. Đọc báo cáo trong Studio để mở đúng đoạn và cảnh.

Mỗi cảnh mới có trường `narrative_mode`. Dùng `hien-tai` cho thời điểm neo của chương, `hoi-tuong` cho chuyện đã xảy ra được kể lại và `suy-nghi` cho hình dung hoặc suy luận. Lệnh CLI `render` có thể gắn nhãn ở góc trên trái. Studio và hai script Flow mặc định ẩn nhãn. Dùng `timeline` để quản lý ngoại trang, đạo cụ và địa điểm theo mốc.

Các tùy chọn toàn cục đứng trước tên lệnh. Ví dụ `--effort high`, `--timeout 3600` hoặc `--data C:\Data\truyen-thu`. `--timeout` nhận giây. Lượt Codex trong CLI mặc định 180 giây khi chưa truyền giá trị. Trên Web Studio mặc định 60 phút mỗi lượt và có thể lưu timeout theo dự án. Tham số độ dài và số cảnh của `draft` được lưu khi phân đoạn lần đầu. Sau khi tạo kịch bản, bản JSON đã lưu là bản dùng để chỉnh và duyệt.

| Việc cần làm | Lệnh đọc hoặc kiểm tra |
| --- | --- |
| Kiểm tra Python, đường dẫn dữ liệu, Codex và FFmpeg | `doctor` |
| Xem danh mục và chương | `list` |
| Xem công việc còn lại của một chương | `status <mã-bộ> <chương>` |
| Xem chương đầu tiên còn việc để xuất | `next <mã-bộ>` |
| Xem mã ảnh và trạng thái | `jobs <mã-bộ> <chương>` hoặc thêm `--job <mã-ảnh>` |
| Đối chiếu mã lời và trạng thái âm thanh | `lines <mã-bộ> <chương>` |

Khi chạy vào bản sao để thử, dùng cùng `--data` trước mỗi lệnh. Với hai script flow, tham số tương ứng là `-Data`. [Thử trên dữ liệu riêng](nghiem-thu.md#kiểm-thử-bản-cài-trong-thư-mục-riêng).

## Xuất prompt và nhập ảnh

1. Dùng `jobs` hoặc tab hình ảnh để xem các việc của chương. Chạy `prepare <mã-bộ> <chương> --local-prompts` để chia cụm và soạn prompt từ kịch bản trên máy.
2. Duyệt mẫu nhân vật mới có mã `ref-…` và ảnh chuẩn bối cảnh mới có mã `nen-…`. Khi dùng biến thể từ bối cảnh gốc trong cùng chương, duyệt ảnh gốc trước để đưa vào bộ tham chiếu của biến thể.
3. Khi khung sẵn sàng, xuất bộ tệp chứa prompt và ảnh tham chiếu để đối chiếu. Trong Web Studio, mở **Flow 3 → Storyboard** và chọn **Mở prompt và tạo ảnh** để gửi yêu cầu qua 9Router. [Hướng dẫn Web Studio](web-studio.md#dựng-và-duyệt-hình).
4. Nhập ảnh vào đúng mã, so với ảnh chuẩn và mẫu nhân vật rồi duyệt. Các tệp đã nhập khác nội dung được lưu theo phiên bản.

```powershell
.\scripts\run.ps1 jobs hac-am-tay-du 1 --job s001
.\scripts\run.ps1 export-job hac-am-tay-du 1 s001
.\scripts\run.ps1 import-image hac-am-tay-du 1 s001 C:\Data\s001.png --origin gemini-apps
.\scripts\run.ps1 approve-image hac-am-tay-du 1 s001
```

Ảnh tham chiếu đã duyệt lưu theo bộ truyện. Thay phiên bản đang dùng sẽ mở lại những khung của chương cần ảnh đó.

## Nghe thử và chọn giọng

Trong **Giọng và video**, chọn giọng cục bộ rồi bấm **Nghe thử**. App đọc câu mẫu hoặc lượt lời đang chọn. **Gán mặc định** lưu vào cấu hình của bộ. Chọn một lượt lời và bấm **Gán cho vai** để đặt giọng riêng cho người nói. **Tạo giọng trên máy** tạo các lượt còn thiếu hoặc có thay đổi về giọng, cảm xúc và câu đọc.

VieNeu có hai lựa chọn trong app. **Ngọc Huyền** là giọng nữ miền Bắc đọc tự nhiên. **Quỳnh Anh** là giọng nữ miền Bắc theo lối đọc truyện. [Danh sách giọng VieNeu](https://huggingface.co/pnnbao-ump/VieNeu-TTS-v3-Turbo#-preset-voices-23).


```powershell
.\scripts\run.ps1 voices
.\scripts\run.ps1 preview-voice vieneu-ngoc-huyen --out .\ngoc-huyen.wav
.\scripts\run.ps1 preview-voice vieneu-quynh-anh --out .\quynh-anh.wav
.\scripts\run.ps1 assign-voice hac-am-tay-du vieneu-ngoc-huyen
.\scripts\run.ps1 tts hac-am-tay-du 1
```

## Dùng HN-Ngọc Huyền của Vbee

1. Ở hàng **Vbee · HN-Ngọc Huyền** bấm **Xuất bộ tệp**. Thư mục chứa mỗi lượt lời trong một tệp TXT mang mã như `s001-l01.txt`.
2. Bấm **Mở Vbee**, đưa từng câu vào mục chuyển văn bản, chọn **HN-Ngọc Huyền** và tạo audio. Lưu tệp MP3 hoặc WAV vào chính bộ tệp với tên `s001-l01.mp3` hoặc `s001-l01.wav`. [Hướng dẫn chuyển văn bản của Vbee](https://help.vbee.vn/huong-dan-su-dung/chuyen-van-ban/giao-dien-may-tinh/chuyen-van-ban).
3. Bấm **Nhập bộ tệp** và chọn thư mục có `job.json`. App nhập các lượt đã có âm thanh. Các lượt còn lại có thể điền sau hoặc tạo giọng trên máy. **Nghe lượt lời** mở bản âm thanh hiện dùng của câu đã chọn. Với file âm thanh lẻ, dùng **Nhập giọng**.

```powershell
$boTepVbee = .\scripts\run.ps1 export-vbee hac-am-tay-du 1
# Sau khi đã lưu MP3 hoặc WAV vào thư mục trên
.\scripts\run.ps1 import-vbee hac-am-tay-du 1 $boTepVbee
```

## Ráp video

Để thể hiện nội tâm bằng hình, giữ `narrative_mode` là `suy-nghi` và mô tả vật, nét mặt hoặc tương phản ánh sáng trong `shot`. Dùng `--hide-scene-labels` khi muốn xuất video ẩn cả ba nhãn **Hiện tại**, **Hồi tưởng** và **Suy nghĩ** trên khung hình.

```powershell
.\scripts\run.ps1 render hac-am-tay-du 1 --hide-scene-labels
```

Lệnh in đường dẫn tới MP4 và SRT. Để chỉ ẩn nhãn **Suy nghĩ**, dùng `--hide-thought-labels`. Thêm `--layout plain` để trình bày một ảnh mỗi cảnh. Mặc định `--layout comic` ghép nhóm khung liên tục thành trang. Bộ kết xuất hiện hành tắt bong bóng thoại và giữ track phụ đề.

Để thử prompt riêng cho cảnh linh hải, chạy `.\scripts\run.ps1 export-job hac-am-tay-du 1 s017` và dùng `prompt.txt` cùng ảnh tham chiếu trong thư mục được in ra. Sau khi tạo ảnh, nhập và duyệt lại khung `s017`. [Xuất prompt và nhập ảnh](#xuất-prompt-và-nhập-ảnh).

```powershell
.\scripts\run.ps1 lines hac-am-tay-du 1
.\scripts\run.ps1 import-audio hac-am-tay-du 1 s001-l01 C:\Data\loi-01.wav
.\scripts\run.ps1 render hac-am-tay-du 1
.\scripts\run.ps1 status hac-am-tay-du 1
.\scripts\run.ps1 next hac-am-tay-du
```

- TTS giữ các tệp đã nhập khi khớp lời đọc. Dùng `tts --voice C:\Data\model.onnx` khi cần một model Piper cụ thể.
- Lời đọc có loại **Lời kể**, **Thoại** hoặc **Lời bình**. Mỗi lượt có nhịp cảm xúc và khoảng nghỉ. Phụ đề đánh dấu những lượt là lời bình.
- MP4 mặc định 1280 × 720 ở 24 fps, có track phụ đề tiếng Việt và tệp SRT. Thêm `--resolution 1080p` khi gọi `render` để xuất 1920 × 1080. `published.json` ghi đường dẫn và thông tin bàn giao.
- CLI `render` ghi bản bàn giao ngay khi xuất xong. Khi muốn giữ một bản để xem trước và duyệt sau, dùng **Dựng video** trong Web Studio. [Các loại phiên bản khi bàn giao](ban-giao.md#những-phiên-bản-cần-phân-biệt).

## Xử lý lỗi

| Tình huống | Cách xử lý |
| --- | --- |
| Hết hạn mức hoặc hết thời gian Codex | Xem tệp `.log` trong `jobs/` nếu lệnh có ghi. Chạy lại cùng bước sau khi phiên đăng nhập và hạn mức sẵn sàng. Kết quả đã kiểm tra sẽ được đọc lại. |
| Codex trả sai dữ liệu | Xem tệp `.invalid.json` hoặc lỗi có mã cảnh. App kiểm tra JSON trước khi dùng, và ghi rõ bước lỗi. |
| Báo còn lỗi hoặc kịch bản vừa sửa | Mở `script.json` cạnh `source.txt` và `review.json`, sửa đúng cảnh rồi **Kiểm định lại**. |
| Công việc ảnh báo **Chờ mẫu** hoặc **Chờ bối cảnh** | Nhập và duyệt ảnh mẫu nhân vật hoặc bối cảnh cần thiết. Sau đó xuất lại bộ tệp của khung cần vẽ. |
| Thiếu DLL khi tạo giọng | Chạy lại `.\scripts\setup.ps1 -Voice -VieNeu`. Bước cài dùng gói [Visual C++ Runtime của Microsoft](https://learn.microsoft.com/en-us/troubleshoot/developer/visualstudio/cpp/libraries/c-runtime-packages-desktop-bridge) trong `.runtime/`. |
| Thiếu tệp tiếng khi xuất | Xem `lines`, tạo giọng trên máy hoặc nhập lại đúng lượt lời. Chỉnh câu thoại làm lượt tiếng cũ cần được tạo lại. |
| Bộ truyện đang được xử lý | Chờ cửa sổ hoặc lệnh đang dùng bộ hoàn tất. App dùng khóa theo bộ để tránh hai tác vụ ghi đồng thời. |
