# Bàn giao Truyện AI Studio

Nếu nhận nhánh v3, bắt đầu ở [bàn giao v3](v3.md) và [biên bản chạy thử Chương 1](thu-nghiem-v3-chuong-01.md). Tài liệu này giữ hướng dẫn sao lưu và cấu trúc bàn giao của v2.

Truyện AI Studio chuyển truyện chữ thành video truyện tranh có lời kể, thoại, lời bình và phụ đề. Web Studio là giao diện vận hành chính trên Windows. CLI và ứng dụng desktop dùng chung dữ liệu với Web Studio. Tài liệu này dùng để giao cả mã nguồn lẫn công việc đang sản xuất, hoặc giao riêng mã nguồn để triển khai một bản cài mới.

## Hồ sơ của một lần bàn giao

Với bản v2, đối chiếu hồ sơ tạo hình, vật mốc, liên kết hồi tưởng và tab **Nhật ký token** sau khi khôi phục dữ liệu. [Hướng dẫn v2](v2.md).

| Hạng mục | Thông tin cần giao và cách xác nhận |
| --- | --- |
| Mã nguồn | Địa chỉ repo hoặc tên tệp Git bundle, nhánh, mã commit đầy đủ và ngày bàn giao. Đối chiếu bằng `git rev-parse HEAD` trên máy nhận. |
| Bản sao dữ liệu | Tên và thời điểm sao lưu, đường dẫn chứa `project.sqlite3`, hash SHA-256 của SQLite và toàn bộ cây `stories/`. Mở một bản khôi phục ở cổng riêng để kiểm tra. |
| Công việc đang làm | Mã bộ, số chương, bước gần nhất, những ảnh hoặc lượt tiếng còn thiếu và thông báo dừng nếu có. Với job đã hủy, ghi phần đã lưu và cách tiếp tục. |
| Cấu hình | Phong cách hình ảnh, giọng mặc định và giọng theo vai, model hoặc mức suy luận đã chọn, chế độ tạo ảnh, bố cục và khổ video, timeout và ngưỡng của **Run all with AI**. Các cấu hình đã lưu đi theo bản sao dữ liệu. |
| Tài khoản và nguồn ngoài | Người nhận đăng nhập ChatGPT/Codex và dùng quyền truy cập riêng nếu có bước Gemini hoặc Vbee ngoài Studio. Bàn giao danh sách công cụ, nguồn truyện, tệp gốc và ghi chú sử dụng nội dung đã thống nhất. |
| Sản phẩm | Mỗi video ghi bộ, chương, mã bản xuất và trạng thái **Bản xem** hoặc **Đã duyệt**. Giao cả MP4 và SRT của bản được chọn. Đối chiếu bản bàn giao của chương trong `published.json`. |
| Nghiệm thu | Kết quả `doctor`, bộ kiểm thử, khôi phục dữ liệu và bài thử thao tác thực tế. Ghi rõ lần nào dùng nhà cung cấp AI giả lập và lần nào chạy tài khoản thật. |

`data/` và `.runtime/` được Git bỏ qua. Repo hoặc Git bundle mang theo các tệp đã commit như mã nguồn, tài liệu, script, skill và phần mẫu trong `examples/`. Khi chỉ nhận repo, danh mục dữ liệu ban đầu trống. Khi cần tiếp tục chương đang làm, chuyển riêng cả thư mục dữ liệu. Người nhận cài lại runtime và đăng nhập tài khoản trên máy của họ. Giữ thông tin đăng nhập, token Studio và cache xác thực ngoài gói chuyển giao. [Gói Git và dữ liệu](van-hanh.md#giao-mã-nguồn-bằng-git-bundle).

## Những phiên bản cần phân biệt

| Tệp hoặc màn hình | Ý nghĩa đối với người nhận |
| --- | --- |
| `script.json` | Kịch bản đầy đủ đang lưu, có thể sửa. Các đoạn đang viết dở có thể xem trong Studio và lưu ở `studio/previews/`. |
| `review.json` | Kiểm định cho một hash kịch bản cụ thể. Sau khi sửa lời, chạy kiểm định mới để đối chiếu bản vừa đổi. |
| `approved.json` | Kịch bản đã chốt để tạo hình và giọng. Ghi kết quả kiểm định và cách duyệt nếu có. |
| `image-jobs.json` | Kế hoạch hình, mẫu nhân vật và bối cảnh được dùng, prompt, trạng thái từng công việc và tệp ảnh. |
| `studio/candidate.json` | Bản video hiện chờ xem và duyệt ở Web Studio. Mở tệp MP4/SRT theo đường dẫn trong bản ghi. |
| `published.json` | Bản đã chốt để bàn giao. Chương sau đọc trường `handoff` để lấy các dữ kiện, trạng thái và phiên bản tham chiếu. CLI `render` ghi bản này trực tiếp khi xuất thành công. |
| **Thư viện video** | Các phiên bản còn trên đĩa, gồm bản xem, bản đã duyệt và bản trước. Tuỳ chọn lọc tập và sắp xếp giúp tìm đúng mã bản xuất. |

Sau khi cập nhật hình hoặc kịch bản, bản xem mới có thể cùng tồn tại với bản đã bàn giao trước đó. Nếu mục tiêu là cho chương sau kế thừa bản mới, duyệt đúng video mới trong Studio hoặc dùng **Run all with AI** đến hết bước bàn giao. [Dữ liệu và tiêu chí mở lại bước](kien-truc.md#kế-thừa-và-sửa-từng-phần).

## Quy trình người vận hành cần biết

1. **Flow 1 · Cả bộ** chọn bộ và chương, mở Flow 2, giữ mẫu nhân vật, bối cảnh, giọng và bản bàn giao để chương sau kế thừa. Nếu muốn nối mạch chương mới, kiểm tra chương trước đã có bản bàn giao đúng phiên bản. [Flow 1](../flow-01-ca-bo.md).
2. **Flow 2 · Từng chương** đọc hiểu theo đoạn, viết kịch bản, kiểm định và duyệt, chuẩn bị prompt, chốt mẫu và bối cảnh, duyệt khung, làm giọng, dựng và duyệt video. Có thể chọn một bước, chạy toàn flow qua các cổng duyệt hoặc chạy tự động với AI. [Flow 2](../flow-02-tung-chuong.md).
3. **Run all with AI** chạy từ bước còn việc của chương, dùng lại đầu ra hợp lệ. Mặc định 60 phút cho mỗi lượt AI. Lỗi kịch bản có điểm 10/10. Với ngưỡng 4/10, AI sửa các mục từ 4 điểm trở lên và tiếp tục khi hết lỗi, các góp ý còn lại đều dưới ngưỡng. Studio tự kiểm tra hình và MP4, ghi bản bàn giao khi cả chương đạt. Các cổng thủ công và đầu vào cần nhập vẫn hiện đúng bước cần xử lý. [Các chế độ chạy và điều kiện đi tiếp](web-studio.md#chạy-và-duyệt).
4. **Hình ảnh** dùng Codex khi phiên kết nối hỗ trợ ImageGen. Ở chế độ dùng công cụ khác, xuất ZIP gồm prompt, tệp tham chiếu và mã công việc rồi nhập đúng khung. Chương dùng chung mẫu mặt và ảnh chuẩn bối cảnh, đổi góc máy và cử chỉ theo từng cảnh. Với kế hoạch ảnh cũ, **Chuẩn bị lại hình chương** áp dụng cách tổ chức theo cụm. [Dựng và duyệt hình](web-studio.md#dựng-và-duyệt-hình).
5. **Âm thanh** lấy các lượt lời đã duyệt. Piper và VieNeu chạy trên máy khi đã cài. Với Vbee hoặc tệp đã thu bên ngoài, chọn **Chờ nhập tệp** và đối chiếu mã lượt lời. [Giọng và lệnh CLI](huong-dan.md#nghe-thử-và-chọn-giọng).
6. **Video** mặc định ghép tối đa ba khung liên tiếp cùng bối cảnh và lớp kể trong một trang. Bản xuất hiện hành tắt bong bóng thoại và giữ phụ đề SRT. Bấm **Dựng video → Chạy bước** khi chỉ cần thay bố cục từ ảnh và giọng đã duyệt. [Xuất và chọn bản video](web-studio.md#dựng-trang-truyện).

## Trình tự tiếp quản trên máy mới

1. Mở repo ở commit đã giao. Chạy `setup.ps1`, `doctor` và bộ kiểm thử. Chọn thêm Piper hoặc VieNeu tùy giọng cần tạo. Dùng môi trường dữ liệu thử để chạy nghiệm thu trước. [Cài đặt và khởi chạy](van-hanh.md#cài-đặt-và-khởi-chạy) · [Nghiệm thu bản cài](nghiem-thu.md).
2. Khôi phục bản sao sản xuất sang thư mục mới. Dùng `--data` trỏ đến thư mục chứa trực tiếp SQLite. Mở Studio bằng cổng còn trống. Đối chiếu danh mục, số chương, flow, ảnh chuẩn, âm thanh và video với hồ sơ giao. [Sao lưu và khôi phục](van-hanh.md#sao-lưu-và-khôi-phục-dữ-liệu).
3. Kiểm tra trạng thái ChatGPT trên đúng tài khoản Windows chạy Studio. Chọn một chương thử để kiểm tra model, khả năng tạo ảnh và giọng cần dùng. Khi chạy ngoại tuyến, nghiệm thu phần dữ liệu và media bằng các tệp mẫu trước. [Các kết nối và điều kiện chạy](tich-hop.md#nhà-cung-cấp-và-phạm-vi-hỗ-trợ).
4. Mở bộ và chương đang làm trong bản khôi phục. Xem **Nhật ký** của bước, kịch bản đã lưu, ảnh cần duyệt và phiên bản video. Xác nhận output hiện có đúng rồi chạy phần còn việc. [Web Studio](web-studio.md).

## Danh sách kiểm tra khi ký nhận

- [ ] Mã commit và phạm vi bản giao khớp. Nếu dự kiến bao gồm thay đổi còn ở working tree hoặc vùng staging, người giao đã đưa chúng vào phiên bản chuyển giao.
- [ ] `doctor` in đúng thư mục dự án và dữ liệu. Bộ kiểm thử chạy xong trên runtime của máy nhận.
- [ ] Hash SQLite của bản sao khớp hồ sơ. Mở được bản khôi phục và đối chiếu đúng số bộ, chương, flow và Thùng rác cần giữ.
- [ ] Mở được nguồn, kịch bản, ảnh tham chiếu, một lượt audio và MP4/SRT của các bản cần giao.
- [ ] Xác nhận trạng thái **Bản xem** hoặc **Đã duyệt** của video. Có bản `handoff` đúng chương nếu tiếp tục sản xuất chương sau.
- [ ] Kiểm tra chế độ giọng, model, timeout và ngưỡng ảnh hưởng. Xác định các bước phải dùng quyền truy cập ngoài Studio.
- [ ] Ghi người tiếp quản, bước dừng và việc đầu tiên cần làm. Người nhận biết cách sao lưu, hủy job và mở **Nhật ký** trước khi can thiệp dữ liệu.

## Tra cứu theo vai trò

| Công việc | Tài liệu |
| --- | --- |
| Vận hành chương, biên tập kịch bản và duyệt sản phẩm | [Web Studio](web-studio.md) |
| Cài đặt, quản lý bản sao, khôi phục và chẩn đoán sự cố | [Vận hành và khôi phục](van-hanh.md) |
| Dùng CLI, giọng đọc và trao đổi bộ tệp ảnh hoặc Vbee | [Hướng dẫn lệnh](huong-dan.md) |
| Hiểu cấu trúc lưu trữ, cách nối chương và mở lại bước | [Kiến trúc và dữ liệu](kien-truc.md) |
| Nối công cụ nội bộ hoặc phát triển nhà cung cấp AI | [Tích hợp và API](tich-hop.md) |
| Đối chiếu tính năng, xác nhận bài kiểm tra và bản xuất mẫu | [Nghiệm thu](nghiem-thu.md) · [Bản thử 18 cảnh](thu-nghiem-chuong-01.md) |
