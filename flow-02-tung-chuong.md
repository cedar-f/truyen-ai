# Flow 2 — Dựng chi tiết một chương

Trong [Studio v3](docs/v3.md), bước Đọc hiểu có thể dùng Gemini qua Antigravity và chọn model từ danh sách tài khoản. Ba bước mẫu nhân vật, bối cảnh và khung có thể thuê Vast.ai để chạy ComfyUI. ChatGPT kiểm ảnh đã lưu trong lượt thuê, đề xuất và kiểm lại một lượt sửa trước khi thu hồi máy. Prompt chung và prompt theo chương có thư mục riêng.

Flow 2 nhận một chương và hồ sơ liên quan từ [Flow 1 — Điều phối các bộ truyện](flow-01-ca-bo.md). Kết quả được lưu theo mã bộ, mã chương và mã cảnh.

```mermaid
flowchart TD
    A["Nhận đầu vào theo mã bộ và mã chương"] --> B["Chia văn bản thành đoạn ngắn có mã và ngữ cảnh"]
    B --> C["AI đọc từng đoạn, xác định ai nói và ai làm gì"]
    C --> D["Ghép kịch bản theo cảnh"]
    D --> V["Kiểm định kịch bản"]
    V -->|Cần AI sửa khi chạy toàn flow| X["Sửa và áp dụng lỗi, góp ý"]
    X -->|Có bản sửa| V
    V -->|Luồng thường còn góp ý sau khi hết lỗi| Z["Chờ người dùng duyệt"]
    X -->|Cần người dùng xem lại| Z
    V -->|Báo cáo sạch| T["Kịch bản đã duyệt"]
    V -->|Chế độ AI đã hết lỗi, góp ý còn lại dưới ngưỡng| T
    Z -->|Duyệt| T

    T --> E["Tạo hoặc nhập giọng theo từng lượt lời"]
    T --> F["Nạp hồ sơ có nguồn, chia cụm và lập storyboard"]
    F --> J["Kế thừa hoặc duyệt mẫu nhân vật"]
    F --> G{"Cụm cảnh có bối cảnh đã duyệt?"}
    G -->|Có| H["Dùng ảnh chuẩn và phiên bản tương ứng"]
    G -->|Chưa có| I["Dựng và duyệt ảnh chuẩn bối cảnh mới"]
    J --> Y{"Cách gắn nguồn của khung"}
    H --> Y
    I --> Y
    Y -->|Chiếu lại sự kiện| L
    Y -->|Tạo khung từ mẫu và nguồn đã chọn| K["Sinh ảnh với góc máy, vật mốc và đạo cụ của khung"]
    K --> P{"ChatGPT kiểm nhận diện, động tác và nền"}
    P -->|Cần xem lại| Q["Hiện vấn đề và prompt sửa trong Studio"]
    Q -->|Một lượt sửa trên máy đang thuê| K
    P -->|Duyệt ảnh| L["Ghép trang truyện theo lượt giọng và xuất phụ đề"]
    Q -->|Duyệt sau khi tự xem| L
    E --> L
    L --> M{"Bản dựng đạt?"}
    M -->|Cần sửa| N["Sửa đúng kịch bản, ảnh hoặc lượt lời"]
    N -->|Đổi kịch bản| D
    N -->|Đổi ảnh hoặc tiếng| L
    M -->|Đạt| O["Trả video, tài nguyên và bản bàn giao cho Flow 1"]
```

## Đọc chương và chốt kịch bản

- Cắt ở cuối câu hoặc cuối lượt thoại. Dùng câu liền kề làm ngữ cảnh và ghi kết quả theo mã phần chính để ráp đúng thứ tự.
- Mỗi cảnh ghi đoạn nguồn, thời điểm, nhân vật lên hình, người nói, người nghe và lời đọc. Đối chiếu các chỗ mơ hồ về người nói hoặc hành động trước khi tạo giọng.
- Ghi rõ cảnh thuộc hiện tại, hồi tưởng hay suy nghĩ. Dùng địa điểm neo và lời chuyển mỗi khi nhân vật rời hoặc quay về hiện tại.
- Tách lời kể, thoại nhân vật và lời bình. Lời bình bám sự kiện của cảnh, làm rõ động cơ hoặc hệ quả trong phạm vi người xem đã biết. Ghi nhịp đọc và khoảng nghỉ theo lượt.
- Trong Web Studio, **Chạy toàn flow** áp dụng bản sửa AI rồi kiểm định lại. Studio lặp khi còn lỗi, dừng để bạn xem nếu còn góp ý, hoặc tự duyệt khi báo cáo sạch. Bạn có thể chọn **AI sửa tất cả lỗi** hay **AI sửa tất cả lỗi và góp ý** để sửa và kiểm định một lượt ở bước duyệt.
- **Run all with AI** chấm lỗi 10/10, chấm góp ý theo mức ảnh hưởng và lặp sửa các mục ở ngưỡng trở lên. Mặc định, khi không còn lỗi và mọi góp ý còn lại dưới 4/10, Studio tự duyệt và đi tiếp qua tạo hình, giọng, dựng và bàn giao. Ngưỡng và timeout mỗi lượt chỉnh được khi khởi chạy.
- Sơ đồ đặt **Giọng đọc** ngang hàng với **Chuẩn bị tạo hình**. **Duyệt mẫu nhân vật** và **Dựng bối cảnh** kế thừa độc lập từ storyboard. **Duyệt khung truyện** đợi cả hai đầu vào và **Dựng video** đợi cả khung lẫn giọng. Trong lượt chạy tự động, nhánh giọng cục bộ có thể chạy song song với nhánh hình. Vast.ai dùng một máy tại một thời điểm.
- Tạo âm thanh theo từng lượt lời bằng giọng đã chốt cho vai. Dùng lời đã duyệt và thời lượng âm thanh thực để căn hình và phụ đề.

## Đầu ra tại mỗi cổng

| Bước hoặc cổng | Đầu ra cần có | Điểm đối chiếu |
| --- | --- | --- |
| Nhập nguồn và đọc hiểu | `source.txt`, `segments.json`, `reading.json` | Đúng chương, đoạn có thứ tự và dữ kiện nối được với đoạn liền kề. |
| Biên kịch và kiểm định | `script.json`, `review.json` | Đủ đoạn. Kiểm tra ai nói, ai được thấy, thời điểm và mức ảnh hưởng của từng nhận xét. |
| Duyệt kịch bản | `approved.json` | Khớp bản kịch bản đang dùng để dựng. Với AI tự duyệt, hết lỗi và mọi góp ý thấp hơn ngưỡng đã chọn. |
| Chuẩn bị, dựng và duyệt hình | `image-jobs.json`, mẫu `ref-…`, nền `nen-…` và khung `s…` trong `assets/` | Vai đúng ngoại trang theo mốc, dấu mốc bối cảnh liền mạch, ảnh đủ độ rõ. Xem riêng cổng mẫu, nền và từng khung. |
| Giọng đọc | `audio.json` và các tệp `audio/` theo mã lượt `s…-l…` | Mỗi câu có đúng tiếng, giọng theo vai và khớp phiên bản lời đã duyệt. |
| Dựng và chốt video | MP4/SRT trong `renders/`, bản xem `studio/candidate.json`, bản bàn giao `published.json` | Phát đủ hình, tiếng và phụ đề. Chọn đúng bản bàn giao cho Flow 1. |

Nếu dùng **Run all with AI**, bước thiếu đầu vào thủ công vẫn dừng để xử lý. Sau khi nhập hoặc duyệt xong, tiếp tục lượt chạy từ kết quả đã lưu. [Theo dõi và hủy công việc](docs/web-studio.md#xem-từng-kết-quả-và-dừng-công-việc).

## Dựng bối cảnh và kiểm tra khung truyện

Trong Studio v2, chọn hồ sơ tạo hình và vật mốc ở storyboard trước khi sinh khung. Khi kể lại một sự kiện đã duyệt, chọn dùng ảnh gốc hoặc vẽ góc khác từ cùng khung nguồn. Flow có thể tạo giọng độc lập trong lúc xử lý ảnh. [Cấu hình và quy trình v2](docs/v2.md).

1. **Chuẩn bị tạo hình.** Studio gom các khung liền nhau theo địa điểm, mạch thời gian và lớp kể. Khi dùng Codex, AI đọc theo nhóm tối đa sáu khung để đề xuất thêm mốc tách, bố cục, ánh sáng và biến thể. Prompt nền, mẫu nhân vật và từng khung được điền sẵn. Chọn **Từ kịch bản trên máy** tại **Cấu hình bước** nếu muốn chuẩn bị prompt cục bộ.
2. **Duyệt mẫu nhân vật.** Chương kế thừa ảnh nhận diện đã duyệt. Mẫu mới chốt khuôn mặt, tỷ lệ và góc nhìn. Ngoại trang và đạo cụ lấy từ đúng thời điểm trong kịch bản.
3. **Dựng bối cảnh.** Mở từng cụm để xem bố trí đầu cảnh, hướng nhìn, ánh sáng và biến thể. Studio dùng lại ảnh chuẩn đã duyệt. Với địa điểm mới, tạo hoặc nhập ảnh rồi duyệt để lưu vào **Hồ sơ bộ truyện**. Bạn có thể đổi biến thể hoặc tách cụm từ khung được chọn.
4. **Duyệt khung truyện.** Mỗi khung dùng nền và nhận diện các vai lên hình. Mở **Chi tiết cần giữ và thay đổi** để xem bố cục kế thừa, biểu cảm, hành động và góc máy riêng. Với Qwen, Studio ưu tiên ảnh cần sửa, nền hoặc khung hồi tưởng và các mẫu nhận diện trong giới hạn ba ảnh tham chiếu. **Chạy tất cả** xử lý các khung sẵn sàng.
5. **Xem cảnh báo.** Studio kiểm kích thước, nền, nhận diện, cử chỉ và độ rõ bằng ChatGPT. Với Vast.ai, ảnh có vấn đề được sửa một lượt trong cùng phiên thuê nếu còn thời gian. Chế độ thường đưa kết quả về cổng duyệt. **Run all with AI** tự duyệt ảnh đạt. Ảnh còn vấn đề được giữ lại cùng báo cáo để xem hoặc sửa đúng khung.

Trong các nhịp kể của cùng một vai, prompt luân phiên cỡ cảnh và góc máy, giữ địa hình, ánh sáng và ngoại trang. Khi ráp video, Studio ghép tối đa ba khung liền nhau có cùng bối cảnh và lớp kể. Bản xuất hiện tại tắt bong bóng thoại, dùng giọng đọc và phụ đề để truyền tải lời. Thay đổi bố cục chỉ cần dựng lại từ ảnh và giọng đã có.

Khi tạo lại mẫu nhân vật, các khung tiếp tục dùng mẫu đã duyệt trong lúc ảnh mới chờ xét. Duyệt mẫu khác sẽ đánh dấu **Cần tạo lại** cho các khung của chương có nhân vật đó. Khung khác giữ trạng thái duyệt. Giọng đọc lấy kịch bản đã duyệt làm đầu vào và được dùng lại khi ghép bản video mới. Bối cảnh và giọng có thể xử lý độc lập theo flow mặc định.

Sửa ảnh chuẩn bối cảnh mở lại các khung dùng ảnh đó. Đổi bố trí hoặc biến thể chỉ ảnh hưởng cụm được sửa. Khi duyệt bản dựng, Flow 1 nhận video và các phiên bản hình đã dùng.

## Chạy Flow 2

Dùng [flow-02-tung-chuong.ps1](scripts/flow-02-tung-chuong.ps1) khi muốn chọn trực tiếp một chương đã nhập. Flow 1 gọi cùng script này.

```powershell
.\scripts\flow-02-tung-chuong.ps1 -Story hac-am-tay-du -Chapter 1 -LocalPrompts
```

Lần đầu, script chạy `draft` để phân đoạn, đọc hiểu, biên kịch và kiểm định. Sau khi xem `script.json` và `review.json` của chương, chạy `approve`. Nếu đã sửa kịch bản hoặc báo cáo còn thiếu, chạy `review` trước khi duyệt. Mặc định mỗi đoạn tối đa 1.600 ký tự và 4 cảnh. Hai tham số `-ChunkChars` và `-ScenesPerSegment` áp dụng khi phân đoạn lần đầu.

```powershell
.\scripts\run.ps1 approve hac-am-tay-du 1
.\scripts\flow-02-tung-chuong.ps1 -Story hac-am-tay-du -Chapter 1 -LocalPrompts
```

Sau khi duyệt lời, script chuẩn bị các việc ảnh. Với `-LocalPrompts`, app soạn prompt từ kịch bản trên máy. Dùng `jobs` để xem mã cần xử lý. Xuất, nhập và duyệt mẫu `ref-…` và ảnh chuẩn `nen-…` trước các khung `s…` cần chúng. 

```powershell
$maCanh = 's017'
.\scripts\run.ps1 export-job hac-am-tay-du 1 $maCanh
# Đính kèm prompt.txt và các ảnh tham chiếu trong thư mục được in ra.
.\scripts\run.ps1 import-image hac-am-tay-du 1 $maCanh C:\Data\s017.png --origin gemini-apps
.\scripts\run.ps1 approve-image hac-am-tay-du 1 $maCanh
```

Mặc định script gọi `tts` với giọng đã gán cho bộ và từng vai. Dùng `-Audio Manual` ở một trong hai flow khi muốn sử dụng các lượt lời đã nhập. Với Vbee, script in thư mục lời còn thiếu để bạn tạo âm thanh. Sau khi tạo MP3 hoặc WAV theo mã lượt lời, dùng `import-vbee`. [Các lệnh nhập và đổi giọng](docs/huong-dan.md#dùng-hn-ngọc-huyền-của-vbee).

```powershell
$boTepVbee = .\scripts\run.ps1 export-vbee hac-am-tay-du 1
# Sau khi lưu MP3 hoặc WAV theo mã lượt lời vào thư mục trên
.\scripts\run.ps1 import-vbee hac-am-tay-du 1 $boTepVbee
.\scripts\flow-02-tung-chuong.ps1 -Story hac-am-tay-du -Chapter 1 -LocalPrompts -Audio Manual
```

Khi ảnh và tiếng đã đủ, script xuất MP4 theo bố cục trang truyện với các nhãn lớp kể được ẩn, kèm SRT và `published.json`. Trong Studio, chỉnh **Khổ video** và **Bố cục video** ở **Dựng video → Cấu hình bước**. Dùng `render --resolution 1080p` để chọn Full HD hoặc `render --layout plain` để chọn một khung mỗi cảnh khi chạy lệnh rời. Với chương cũ, bấm **Chuẩn bị lại hình chương** trong Studio hoặc chạy `prepare <mã-bộ> <chương> --rebuild` để áp dụng bước dựng bối cảnh. [Hướng dẫn Web Studio](docs/web-studio.md).

## Các prompt trong dự án

| Bước | Prompt |
| --- | --- |
| Đọc đoạn và thống nhất người nói, hành động | [Đọc hiểu truyện](.agents/skills/doc-hieu-truyen/SKILL.md) |
| Viết cảnh, lời thoại, lời bình và nhịp đọc | [Biên kịch truyện](.agents/skills/bien-kich-truyen/SKILL.md) |
| Soát tình tiết, quan hệ và thứ tự kể | [Kiểm định kịch bản](.agents/skills/kiem-dinh-kich-ban/SKILL.md) |
| Chia cụm và soạn prompt bối cảnh, mẫu và từng khung | [Chuẩn bị hình](.agents/skills/chuan-bi-hinh/SKILL.md) |
