# Flow 1 — Điều phối các bộ truyện

Trong [Studio v3](docs/v3.md), bước chọn chương vẫn gọi Flow 2 với bộ và số chương đã chọn. Gói bàn giao truyện được lưu ngay khi duyệt kịch bản. Ảnh đã duyệt và các bản xuất cập nhật thư viện dùng lại của bộ ở những bước sau.

Flow 1 gọi [Flow 2 — Dựng một chương](flow-02-tung-chuong.md) cho từng chương của bộ đang chọn. Mã bộ và mã chương đi cùng mỗi lần gọi, bản bàn giao và các tệp được tạo.

Mỗi dự án lưu một cấu hình ảnh dùng chung, khối phong cách tiếng Anh, thuật ngữ Việt–Anh, bảng xưng hô và cách phát âm. Hồ sơ nối mạch chỉ đưa các tài sản và phiên bản có liên quan vào chương đang chạy.

**Thư viện LoRA** hỗ trợ train theo mẫu nhân vật đã duyệt, lưu file cuối trên host Studio và thu hồi máy Vast.ai khi kết thúc. Mỗi bản ghi gắn với model nền và phiên bản mẫu nhân vật hoặc phong cách. Lượt dựng ảnh của Flow 2 tự dùng bản đã bật cho đúng mẫu. [Cách train và quản lý LoRA](docs/v3.md#thư-viện-lora-trên-host-studio).

```mermaid
flowchart TD
    A["Chọn bộ theo mã"] --> B["Nạp mục lục, hồ sơ tạo hình, mặt bằng và khung sự kiện"]
    B --> C{"Còn chương chưa xuất?"}
    C -->|Có| D["Chọn chương đầu tiên còn chờ"]
    D --> E["Gọi Flow 2 cho chương đó"]
    E -->|Cần duyệt hoặc nhập tệp| F["Hoàn tất việc đang chờ"]
    F -->|Chạy lại Flow 1| C
    E -->|Đã xuất| G["Ghi bản bàn giao và nguồn hình đã duyệt"]
    G -->|Chạy lại Flow 1| C
    C -->|Hết mục lục| H["Kết thúc lượt xử lý"]
```

## Chạy Flow 1

Trong Web Studio, chọn bộ rồi mở **Flow 1 · Cả bộ**. **Hồ sơ bộ truyện** hiển thị mẫu và bối cảnh đã duyệt. Node **Dựng và duyệt chương** gọi Flow 2 cho chương đang chọn. **Chương kế tiếp** tìm chương đầu tiên còn việc theo số chương. **Run all with AI** ở Flow 1 chuyển chế độ tự kiểm định và tự duyệt xuống Flow 2 rồi ghi bàn giao cho chương đang chọn. [Các cách chạy trong Web Studio](docs/web-studio.md#chạy-và-duyệt).

Mở PowerShell tại thư mục repo để tiếp tục qua CLI. Với bộ đã có trong app, chạy một lượt bằng [flow-01-ca-bo.ps1](scripts/flow-01-ca-bo.ps1).

```powershell
.\scripts\flow-01-ca-bo.ps1 -Story hac-am-tay-du -LocalPrompts
```

Dùng `-Manifest` để tạo bộ hoặc nhập nhiều chương từ tệp TXT UTF-8. Đường dẫn `file` tương đối tính từ thư mục chứa mục lục. Mỗi chương dùng một số để xác định thứ tự. Lần chạy tiếp đọc lại mục lục đã lưu và nhập thêm những chương mới. [Mục lục mẫu Hắc Ám Tây Du](examples/hac-am-tay-du/muc-luc.json).

```powershell
.\scripts\flow-01-ca-bo.ps1 -Story hac-am-tay-du -Manifest .\examples\hac-am-tay-du\muc-luc.json -LocalPrompts
```

Flow 1 PowerShell dùng `next` dựa trên trạng thái xuất của chương và gọi Flow 2 một chương mỗi lần. Nếu còn việc chờ, lần chạy sau chọn lại chương đó. Sau khi xem bản vừa xuất, chạy lại Flow 1 để đi tiếp. Mỗi lần đổi `-Story`, app lấy văn bản, tiến độ và hồ sơ theo mã bộ được chọn. Dùng `-Data` khi làm việc trên bản sao hoặc thư mục dữ liệu ngoài repo.

## Hồ sơ chuẩn của mỗi bộ

Với Studio v2, hồ sơ của bộ còn lưu nguồn nghiên cứu tạo hình, ảnh so tỷ lệ, ảnh mẫu đạo cụ và phiên bản mặt bằng. Ở hồi tưởng, nguồn đã chọn trỏ đến đúng chương, khung và tệp ảnh. [Cách khai thác hồ sơ trong Studio v2](docs/v2.md#flow-1--hồ-sơ-dùng-lại).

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

### Trước khi chạy chương sau

1. Mở bản **Đã duyệt** của chương trước và xác nhận đúng lời, ảnh và tiếng. Nếu bản video muốn dùng còn ở trạng thái **Bản xem**, chốt nó ở **Duyệt bản dựng** hoặc chạy đến hết bước tự duyệt video.
2. Đối chiếu `handoff` trong `published.json` với các tình tiết vừa tiết lộ, tuyến còn mở và trạng thái cuối của vai. Studio lấy bản đã bàn giao gần nhất trước chương mới, rồi lấy thêm các bản cũ có nhân vật phù hợp với đoạn.
3. Kiểm tra mẫu nhận diện, mốc thời gian, ngoại trang, đạo cụ và biến thể bối cảnh ở hai đầu chương. Nếu vai có danh xưng khác nhau trong lời kể, giữ một tên chuẩn trong danh sách vai lên hình để ảnh tham chiếu được truy đúng.
4. Ghi số chương sẽ chạy tiếp, bước đang chờ và các tệp cần nhập nếu giao cho người khác. [Hồ sơ lần bàn giao](docs/ban-giao.md#hồ-sơ-của-một-lần-bàn-giao).
