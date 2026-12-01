# Bàn giao Truyện AI Studio

Truyện AI Studio là ứng dụng cục bộ trên Windows để chuyển truyện chữ thành video truyện tranh có lời kể, thoại và lời bình. Mỗi bộ có mục lục, flow, phong cách, bộ ảnh nhân vật, thư viện bối cảnh và giọng riêng. Web Studio là giao diện vận hành chính. Ứng dụng desktop và các lệnh PowerShell dùng chung dữ liệu.

## Thứ cần bàn giao

| Hạng mục | Nội dung người nhận cần |
| --- | --- |
| Mã nguồn | Quyền truy cập repo hoặc Git bundle chứa nhánh `main`, kèm mã commit đã kiểm tra. Repo có tài liệu, script cài đặt, kiểm thử, các prompt theo vai và đầu vào demo trong `examples/`. |
| Công việc đang làm | Bản sao nguyên thư mục dữ liệu đang dùng, bao gồm `project.sqlite3` và toàn bộ cây `stories/`. Kèm tên bộ, số chương và bước đang chờ nếu bàn giao công việc giữa chừng. [Sao lưu và khôi phục](van-hanh.md#sao-lưu-và-khôi-phục-dữ-liệu). |
| Tài khoản AI và giọng | Người nhận đăng nhập ChatGPT trong Codex trên máy của họ. Nếu dự án dùng Gemini hoặc Vbee, người nhận dùng quyền truy cập riêng cho các bước ngoài Studio. Ghi lại giọng mặc định, giọng theo vai và những đoạn đã thu bên ngoài nếu cần làm tiếp. |
| Bản xuất cần giao | Ghi rõ chương và phiên bản cần gửi. Lấy MP4/SRT ở **Thư viện** hoặc từ đường dẫn đã ghi trong `published.json`. Thư viện có thể giữ cả bản xem và bản đã duyệt. |

`data/` và `.runtime/` được Git bỏ qua. Khi chỉ nhận mã nguồn, Studio mở với danh mục mới. Để thấy dự án, hội thoại và sản phẩm đã có, dùng bản sao dữ liệu ở trên. Runtime và cache model được cài lại trên máy đích.

## Điểm bắt đầu cho người nhận

1. Mở PowerShell tại thư mục chứa `README.md`. Cài runtime và chạy `doctor`. Thêm Piper hoặc VieNeu nếu cần tạo và nghe thử giọng trên máy. [Cài đặt và kiểm tra](van-hanh.md#cài-đặt-và-khởi-chạy).
2. Nếu tiếp quản bộ đã có, mở một bản sao dữ liệu bằng `--data` và đối chiếu danh sách chương với người bàn giao. Nếu thử app từ đầu, tạo một dự án thử và nhập văn bản UTF-8 từ `examples/hac-am-tay-du/chuong-01.txt`.
3. Mở Web Studio, kiểm tra nút **ChatGPT** nếu dùng AI. Chọn đúng bộ, chương và bước. Dấu chấm than cho biết bước đang cần xử lý. **Nhật ký** cho biết lỗi gần nhất, model và thời lượng nếu có. [Cách dùng Web Studio](web-studio.md).
4. Khi tiếp quản một chương, xem kịch bản đã lưu, ảnh chuẩn trong **Dựng bối cảnh**, các cảnh báo ở **Duyệt khung truyện** và bản video trong **Thư viện** nếu có. Dùng **Tiếp tục Flow** để chạy phần còn lại sau khi đã xử lý bước chờ.

## Quy trình hiện hành

- **Flow 1** chọn bộ và chương, mở Flow 2, giữ giọng, mẫu nhân vật, bối cảnh và bản bàn giao để chương sau kế thừa. [Flow 1](../flow-01-ca-bo.md).
- **Flow 2** đọc hiểu theo đoạn → biên kịch → kiểm định và duyệt → chuẩn bị prompt → duyệt mẫu nhân vật → dựng bối cảnh → tạo và duyệt khung → làm giọng → dựng và duyệt video. Với chương đã có ảnh theo quy trình cũ, mở **Dựng bối cảnh → Chuẩn bị lại hình chương** khi muốn áp dụng nhóm cảnh và ảnh chuẩn. [Flow 2](../flow-02-tung-chuong.md).
- **Hình ảnh** dùng Codex khi phiên kết nối hỗ trợ ImageGen. Cách dùng công cụ khác là tải ZIP chứa prompt và ảnh tham chiếu, rồi nhập kết quả vào đúng mã khung. Studio có thể hiện prompt sửa khi phát hiện vấn đề. Người vận hành vẫn duyệt ảnh và bản dựng. [Dựng và duyệt hình](web-studio.md#dựng-và-duyệt-hình).
- **Âm thanh** có thể tạo bằng Piper/VieNeu đã cài hoặc nhập sẵn theo mã lượt lời. Vbee dùng bộ lời đã xuất và tệp âm thanh nhập lại. [Giọng và lệnh CLI](huong-dan.md#nghe-thử-và-chọn-giọng).

## Kiểm tra khi nhận

- [ ] Xác nhận mã commit và chạy được `doctor` cùng bộ kiểm thử.
- [ ] Chạy `list` với đúng thư mục dữ liệu. Đối chiếu bộ, số chương và cấu hình flow nếu có bản sao dự án.
- [ ] Mở một chương trong Studio. Kiểm tra nguồn, kịch bản, ảnh tham chiếu và một bản video đã có nếu bộ bàn giao có các tệp này.
- [ ] Nếu tiếp tục sản xuất, kiểm tra kết nối ChatGPT và thử AI trên chương thử. Chọn một giọng, nghe thử hoặc nhập một lượt lời theo phương án dự án sẽ dùng.
- [ ] Ghi lại bộ, chương, bước chờ và tên bản video được duyệt để người tiếp quản có điểm bắt đầu rõ ràng.

## Tài liệu theo công việc

| Muốn làm gì | Tài liệu |
| --- | --- |
| Cài máy mới, giữ bản sao, khôi phục hoặc xử lý lỗi khi chạy | [Vận hành và khôi phục](van-hanh.md) |
| Chỉnh flow, làm hình, chat AI và duyệt video trên trình duyệt | [Web Studio](web-studio.md) |
| Chạy desktop hoặc CLI, tạo giọng và trao đổi tệp với Vbee | [Hướng dẫn lệnh](huong-dan.md) |
| Sửa mã, định nghĩa bước, prompt và cách lưu phiên bản | [Kiến trúc và mã nguồn](kien-truc.md) |
| Xem cách minh họa hiện tại, hồi tưởng và suy nghĩ | [Bản thử Hắc Ám Tây Du](thu-nghiem-chuong-01.md) |
