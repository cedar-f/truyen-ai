# Truyện AI Studio v6

Studio dựng video truyện tranh từ văn bản trên Windows. Mỗi bộ truyện có kịch bản, mẫu nhân vật, ảnh phụ kiện, bối cảnh, lời đọc và bản xuất riêng. **ChatGPT trong Studio là ChatGPT qua 9Router.** Tất cả lượt tạo và sửa ảnh tự động đều đi qua kết nối này.

## Mở Studio

Chạy PowerShell trong thư mục dự án. Lần cài mới dùng `setup.ps1` để tạo môi trường Python riêng.

```powershell
.\scripts\setup.ps1
.\scripts\run.ps1 doctor
.\scripts\run.ps1 web --open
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
