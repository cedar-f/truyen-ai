# Flow 1 — Điều phối các bộ truyện

Flow 1 gọi [Flow 2 — Dựng một chương](flow-02-tung-chuong.md) cho từng chương của bộ đang chọn. Mã bộ và mã chương đi cùng mỗi lần gọi, bản bàn giao và các tệp được tạo.

```mermaid
flowchart TD
    A["Chọn bộ theo mã"] --> B["Nạp mục lục, mẫu nhân vật và thư viện bối cảnh"]
    B --> C{"Còn chương chưa xuất?"}
    C -->|Có| D["Chọn chương đầu tiên còn chờ"]
    D --> E["Gọi Flow 2 cho chương đó"]
    E -->|Cần duyệt hoặc nhập tệp| F["Hoàn tất việc đang chờ"]
    F -->|Chạy lại Flow 1| C
    E -->|Đã xuất| G["Ghi bản bàn giao, mẫu và bối cảnh đã duyệt"]
    G -->|Chạy lại Flow 1| C
    C -->|Hết mục lục| H["Kết thúc lượt xử lý"]
```

## Chạy Flow 1

Mở PowerShell tại `C:\Data\truyen-ai`. Với bộ đã có trong app, chạy một lượt bằng [flow-01-ca-bo.ps1](scripts/flow-01-ca-bo.ps1).

```powershell
.\scripts\flow-01-ca-bo.ps1 -Story hac-am-tay-du -LocalPrompts
```

Dùng `-Manifest` để tạo bộ hoặc nhập nhiều chương từ tệp TXT UTF-8. Đường dẫn `file` tương đối tính từ thư mục chứa mục lục. Mỗi chương dùng một số để xác định thứ tự. Lần chạy tiếp đọc lại mục lục đã lưu và nhập thêm những chương mới. [Mục lục mẫu Hắc Ám Tây Du](examples/hac-am-tay-du/muc-luc.json).

```powershell
.\scripts\flow-01-ca-bo.ps1 -Story hac-am-tay-du -Manifest .\examples\hac-am-tay-du\muc-luc.json -LocalPrompts
```

Flow 1 gọi Flow 2 một chương mỗi lần. Nếu còn việc chờ, lần chạy sau chọn lại chương đó. Sau khi xem bản vừa xuất, chạy lại Flow 1 để đi tiếp. Mỗi lần đổi `-Story`, app lấy văn bản, tiến độ và hồ sơ theo mã bộ được chọn.

## Hồ sơ chuẩn của mỗi bộ

- **Văn bản và mạch truyện.** Lưu bản văn đã chọn, mã chương và đoạn nguồn, tên riêng, bí danh, các sự kiện theo thời điểm xảy ra, chương tiết lộ và tuyến còn dang dở.
- **Tạo hình và ngoại trang.** Lưu bộ ảnh nhận diện có phiên bản cho từng nhân vật, mẫu trang phục theo giai đoạn, đạo cụ và phong cách tranh.
- **Thư viện bối cảnh.** Mỗi địa điểm có ảnh toàn cảnh chuẩn được duyệt và các biến thể cần giữ, chẳng hạn cùng một thành trước và sau trận đánh. Bối cảnh tra theo bộ, địa điểm, biến thể và phong cách. Mở **Hồ sơ bộ truyện** để xem ảnh và phiên bản.
- **Lời kể và giọng.** Lưu giọng mẫu theo vai, cách xưng hô và cách phát âm tên riêng.
- **Tiến độ.** Lưu chương đã duyệt, bước đang làm và bản bàn giao gần nhất của từng bộ để tiếp tục khi quay lại.

## Bàn giao giữa hai flow

| Chiều bàn giao | Nội dung |
| --- | --- |
| **Flow 1 → Flow 2** | Mã bộ, chương, văn bản, dữ kiện nối mạch, giọng, mẫu nhân vật và thư viện bối cảnh cùng phong cách. |
| **Flow 2 → Flow 1** | Tranh, giọng, phụ đề, video, diễn biến mới, các tuyến còn mở, trạng thái nhân vật và phiên bản bối cảnh đã dùng. |

Ảnh bối cảnh được lưu vào thư viện ngay khi duyệt trong Flow 2. Chương sau chọn ảnh đã duyệt ở bước **Chuẩn bị tạo hình**. Chương đã dựng vẫn tham chiếu đến phiên bản đã dùng. Sau khi xuất và duyệt video, `published.json` lưu dữ kiện nối mạch, trạng thái theo `timeline` và phiên bản bối cảnh.
