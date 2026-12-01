# Flow 2 — Dựng chi tiết một chương

Flow 2 nhận một chương và hồ sơ liên quan từ [Flow 1 — Điều phối các bộ truyện](flow-01-ca-bo.md). Kết quả được lưu theo mã bộ, mã chương và mã cảnh.

```mermaid
flowchart TD
    A["Nhận đầu vào theo mã bộ và mã chương"] --> B["Chia văn bản thành đoạn ngắn có mã và ngữ cảnh"]
    B --> C["AI đọc từng đoạn, xác định ai nói và ai làm gì"]
    C --> D["Ghép và duyệt kịch bản theo cảnh"]

    D --> F["Chuẩn bị tạo hình, chia cụm cảnh và điền sẵn prompt"]
    F --> J["Kế thừa hoặc duyệt mẫu nhân vật"]
    J --> G{"Cụm cảnh có bối cảnh đã duyệt?"}
    G -->|Có| H["Dùng ảnh chuẩn và phiên bản tương ứng"]
    G -->|Chưa có| I["Dựng và duyệt ảnh chuẩn bối cảnh mới"]
    H --> K["Tạo khung với ảnh chuẩn, mẫu nhân vật và khung trước phù hợp"]
    I --> K
    K --> P{"Kiểm tra độ nét và liên kết"}
    P -->|Cần xem lại| Q["Hiện vấn đề và prompt sửa trong Studio"]
    Q -->|Áp dụng prompt sửa| K
    P -->|Duyệt ảnh| E["Tạo hoặc nhập giọng theo từng lượt lời"]
    Q -->|Duyệt sau khi tự xem| E
    E --> L["Ráp hình theo thời lượng giọng và thêm phụ đề"]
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
- Tạo âm thanh theo từng lượt lời bằng giọng đã chốt cho vai. Dùng lời đã duyệt và thời lượng âm thanh thực để căn hình và phụ đề.

## Dựng bối cảnh và kiểm tra khung truyện

1. **Chuẩn bị tạo hình.** Studio gom các khung liền nhau theo địa điểm, mạch thời gian và lớp kể. Khi dùng Codex, AI đọc theo nhóm tối đa sáu khung để đề xuất thêm mốc tách, bố cục, ánh sáng và biến thể. Prompt nền, mẫu nhân vật và từng khung được điền sẵn. Chọn **Từ kịch bản trên máy** tại **Cấu hình bước** nếu muốn chuẩn bị prompt cục bộ.
2. **Duyệt mẫu nhân vật.** Chương kế thừa ảnh nhận diện đã duyệt. Mẫu mới chốt khuôn mặt, tỷ lệ và góc nhìn. Ngoại trang và đạo cụ lấy từ đúng thời điểm trong kịch bản.
3. **Dựng bối cảnh.** Mở từng cụm để xem bố trí đầu cảnh, hướng nhìn, ánh sáng và biến thể. Studio dùng lại ảnh chuẩn đã duyệt. Với địa điểm mới, tạo hoặc nhập ảnh rồi duyệt để lưu vào **Hồ sơ bộ truyện**. Bạn có thể đổi biến thể hoặc tách cụm từ khung được chọn.
4. **Duyệt khung truyện.** Mỗi khung gửi ảnh bối cảnh và mẫu của các vai lên hình. Studio dùng thêm khung liền trước cùng cụm nếu ảnh còn phù hợp. Mở **Chi tiết cần giữ và thay đổi** để xem phần bố cục kế thừa và biểu cảm, hành động, góc máy riêng. **Chạy tất cả** xử lý các khung sẵn sàng theo thứ tự.
5. **Xem cảnh báo.** Studio so các khung liền nhau, kiểm tra kích thước theo khổ video và dùng Codex xem nền, nhận diện, biểu cảm và độ rõ. Mở khung bị đánh dấu để sửa prompt đề xuất rồi bấm **Áp dụng và tạo lại**. **Duyệt tất cả** dành cho các ảnh chờ duyệt chưa có cảnh báo. Bạn có thể duyệt riêng sau khi tự xem một khung được đánh dấu.

Sửa một ảnh chuẩn sẽ mở lại các khung dùng ảnh đó trong chương. Đổi bố trí hoặc biến thể chỉ ảnh hưởng đến cụm được sửa. Khi duyệt bản dựng, Flow 1 nhận video và phiên bản bối cảnh đã dùng.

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

Khi ảnh và tiếng đã đủ, script xuất MP4 với các nhãn lớp kể được ẩn, kèm SRT và `published.json`. Studio đặt khổ video ở **Dựng video → Cấu hình bước → Khổ video**. Dùng `render --resolution 1080p` với các tham số bộ và chương khi chạy lệnh rời. Với chương cũ, bấm **Chuẩn bị lại hình chương** trong Studio hoặc chạy `prepare <mã-bộ> <chương> --rebuild` để áp dụng bước dựng bối cảnh. [Hướng dẫn Web Studio](docs/web-studio.md).

## Các prompt trong dự án

| Bước | Prompt |
| --- | --- |
| Đọc đoạn và thống nhất người nói, hành động | [Đọc hiểu truyện](.agents/skills/doc-hieu-truyen/SKILL.md) |
| Viết cảnh, lời thoại, lời bình và nhịp đọc | [Biên kịch truyện](.agents/skills/bien-kich-truyen/SKILL.md) |
| Soát tình tiết, quan hệ và thứ tự kể | [Kiểm định kịch bản](.agents/skills/kiem-dinh-kich-ban/SKILL.md) |
| Chia cụm và soạn prompt bối cảnh, mẫu và từng khung | [Chuẩn bị hình](.agents/skills/chuan-bi-hinh/SKILL.md) |
