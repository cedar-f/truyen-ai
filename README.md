# Truyện AI Studio v7

Studio dựng video truyện tranh từ văn bản trên Windows. Mỗi bộ truyện có kịch bản, mẫu nhân vật, ảnh phụ kiện, bối cảnh, lời đọc và bản xuất riêng. **ChatGPT trong Studio là ChatGPT qua 9Router.** Tất cả lượt tạo và sửa ảnh tự động đều đi qua kết nối này.

## Mở Studio

Chạy PowerShell trong thư mục dự án. Lần cài mới dùng `setup.ps1` để tạo môi trường Python riêng.

```powershell
.\scripts\setup.ps1
.\scripts\run.ps1 doctor
.\scripts\run.ps1 web --port 8776 --open
```

Mở [Studio trên máy này](http://127.0.0.1:8776/) nếu trình duyệt chưa mở. Giữ cửa sổ PowerShell trong khi xử lý chương. Khi đã có môi trường Python, có thể chạy thẳng lệnh cuối.

1. Mở **ChatGPT · 9Router** trên thanh trên cùng. Điền **API URL** của 9Router, ví dụ `http://127.0.0.1:20128/v1`, và **API key**.
2. Bật **Dùng ChatGPT qua 9Router** rồi bấm **Lưu cấu hình**. Mở lại và chọn **Kiểm tra cấu hình đã lưu**. Phép kiểm tra đọc danh sách model, không tạo ảnh hay xác minh hạn mức tạo ảnh.
3. Các bước kiểm định mặc định dùng **GPT-6.3 Astra** (`cx/gpt-6.3-astra`) với mức suy luận **Rất cao** (`xhigh`). Studio dùng riêng `cx/gpt-image-2.6-sunburst` cho việc vẽ. Kết nối Codex trực tiếp là lựa chọn cho văn bản khi tắt 9Router. Studio sẽ dừng bước tạo ảnh nếu thiếu kết nối 9Router.

Khóa được lưu trong Windows Credential Manager theo thư mục dữ liệu. Studio gửi prompt và các ảnh tham chiếu của khung tới API URL đã lưu. Khi đổi URL, nhập lại khóa đúng cho địa chỉ mới. [Thiết lập và xử lý lỗi](docs/van-hanh.md)

## Từ kịch bản đến bản dựng

| Khu vực | Việc cần làm |
| --- | --- |
| **Flow 1 · Cả bộ** | Nhập chương, chốt phong cách của bộ, xem hồ sơ nhân vật và theo dõi bàn giao giữa các chương. |
| **Flow 2 · Kịch bản chương** | Đọc hiểu, biên kịch, kiểm định rồi duyệt. Ghi rõ các vai thực sự có mặt trong khung, ngoại trang và trạng thái từng phụ kiện. |
| **Flow 3 · Dựng hình chương** | Chuẩn bị storyboard, duyệt mẫu nhân vật và nền, tạo từng khung với ảnh tham chiếu, kiểm tra và sửa. Chọn giọng, dựng video rồi duyệt bản xuất. |

### World Bible

Mở **World Bible** cạnh ba tab Flow. Chọn loại truyện, tác phẩm nền, mức kế thừa và chế độ đọc. Có thể gắn EPUB, tra cứu theo tên hoặc từ khóa, xem câu dẫn và khóa thiết lập của tác giả theo mốc có hiệu lực và chương hé lộ. Xem [cách lưu và dùng bộ nhớ](docs/world-bible.md).

### Chạy Flow 3 trong v7

Lần chạy tự động đầu với storyboard v6 sẽ đối chiếu phần hình đã duyệt qua 9Router. Studio lưu bố cục cũ, giữ mẫu và âm thanh còn phù hợp, rồi thay khung có lỗi. Mục **Đối chiếu v7** ghi lý do từng thay đổi và các khung có chỉ dẫn thủ công được giữ lại. Với storyboard mới, Director lập hồ sơ theo thời kỳ trước khi phân cảnh.

Sau khi duyệt kịch bản ở Flow 2, vào **Flow 3 → Chạy tự động đến bản xem thử**. Nút này sử dụng lượt 9Router. Studio lập storyboard, hoàn thiện hình ảnh, kiểm tra liên kết, dùng lại hoặc tạo giọng theo cài đặt của bộ truyện rồi dựng MP4. Mở **Bản dựng** để xem. Video chỉ được bàn giao khi bạn duyệt.

Chọn **Tạm dừng** để Studio lưu kết quả các yêu cầu đang chạy. Bấm **Tiếp tục** để xử lý phần còn thiếu. Khi có lỗi cần quyết định, mở mã ảnh trên thanh tiến độ. Với khung truyện, có thể **Chỉnh storyboard và phụ kiện → Lưu và tiếp tục tự động**. Bấm **Director đã sửa … ảnh** để đối chiếu lý do, chỉ dẫn và ảnh trước, sau mỗi lần thay đổi.

### Chạy riêng phần hình ảnh

1. Bấm **Chuẩn bị tạo hình**. Khi 9Router đang bật, Studio đọc toàn chương để lập danh sách vai, thời kỳ, vị trí và trạng thái đạo cụ. Từng đoạn lời đọc được chia theo thời lượng WAV nếu đã có, hoặc theo số từ khi chưa có tiếng. Ở mục **Storyboard**, xem lời của từng khung, diễn biến, vai ngoài khung và kết quả kiểm định. Chế độ **Ngoại tuyến** giữ một khung mỗi cảnh.
2. Vào **Khung và kiểm định → Chỉ chạy phần hình ảnh → Chạy tất cả ảnh chương**. Studio dùng tối đa 5 lượt tạo và 5 lượt kiểm định đồng thời. Mẫu theo thời kỳ đợi mẫu gốc. Mỗi khung đợi đúng mẫu, nền và khung liền trước trong cùng cụm được duyệt. Các nhánh độc lập tiếp tục khi một ảnh cần xem lại. Nếu 9Router báo lỗi kết nối trong lúc tạo, kiểm tra lịch sử trước khi khởi động lại để tránh tính phí trùng.
3. Nếu đã có đủ tiếng, có thể chọn **Dựng bản xem thử** trước khi bấm chạy. Studio rà toàn bộ lời đọc và từng chuỗi ảnh, bao gồm điểm cắt giữa các cảnh. Khi có lỗi, mở báo cáo liên kết ở Flow 3 để xem ảnh, bằng chứng và cách sửa. Dựng lại sau khi sửa. Với bố cục mỗi lần một khung, Studio kiểm tra hình ở giữa mỗi đoạn MP4 với tranh đã duyệt. Chỉ bản xem thử được tạo từ nút chạy ảnh, bước duyệt cuối vẫn để người dùng quyết định.

Ở **Flow 3 → Tài sản**, chốt mẫu nhân vật, gắn ảnh phụ kiện vào hồ sơ và thêm ảnh phong cách nếu có. Mở **Storyboard** để đối chiếu từng khung và sửa lựa chọn phụ kiện. Khi vẽ, Studio tự gửi các mẫu liên quan theo thứ tự và ghi rõ từng vai trò trong prompt. Khi sửa, ảnh hiện tại đi trước các mẫu.

Một chi tiết có thể thay đổi theo cảnh. Chẳng hạn, vòng kim cô vừa rời khỏi đầu và vòng đang đeo cần hai chỉ dẫn khác nhau. Trong **Khung và kiểm định**, kiểm tra đúng trạng thái, khuôn mặt, tỷ lệ cơ thể, tư thế và ánh sáng trước khi duyệt. Mẫu và kiểm định giúp giảm sai lệch, nhưng không bảo đảm mọi lần vẽ đều đúng.

[Hướng dẫn các bước trong Studio](docs/web-studio.md) · [API và ảnh tham chiếu](docs/tich-hop.md) · [Sao lưu và khôi phục dữ liệu](docs/van-hanh.md#sao-lưu-và-khôi-phục-dữ-liệu)

## Giọng đọc, dòng lệnh và kiểm thử

- Thêm `-Voice` khi chạy `setup.ps1` để cài Piper hoặc `-VieNeu` cho giọng Ngọc Huyền và Quỳnh Anh. Có thể nhập âm thanh đã tạo bên ngoài.
- Các script [cả bộ](flow-01-ca-bo.md) và [từng chương](flow-02-tung-chuong.md) dùng chung kho dữ liệu. Script dừng ở các bước cần duyệt hoặc nhập ảnh. Mở Web Studio để tạo ảnh qua 9Router. [Hướng dẫn CLI](docs/huong-dan.md)
- Sao lưu cả `data/`, bao gồm `project.sqlite3` và tài nguyên của từng bộ. Nếu chuyển máy, cấu hình lại 9Router trên máy mới.
- [Kiến trúc và dữ liệu](docs/kien-truc.md) · [Kiểm tra bản cài](docs/van-hanh.md#kiểm-tra-bản-cài) · [Nghiệm thu](docs/nghiem-thu.md)

Sau khi cài môi trường riêng, chạy bộ kiểm thử bằng lệnh sau. Các bài thử kết nối dùng nhà cung cấp mô phỏng.

```powershell
$env:PYTHONPATH = (Resolve-Path .\src).Path
.\.runtime\venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests -v
```
