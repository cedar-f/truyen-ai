# 02 · Quy trình vận hành một bộ truyện

## Bản đồ công việc

| Khu vực | Đầu vào | Kết quả cần có | Ai chốt |
|---|---|---|---|
| Hồ sơ bộ | Nguồn, phạm vi quyền, tên bộ, phong cách, quy tắc | Mã bộ, chương UTF-8, hồ sơ, ảnh chuẩn nếu có | Chủ bộ |
| Flow 1 | Các chương liên tiếp, cấu hình dùng chung | Dãy bàn giao nội dung theo thứ tự | Điều phối viên |
| Flow 2 | Văn bản chương, các bàn giao trước, tài liệu tham khảo hợp lệ | Kịch bản duyệt đúng hash và bàn giao mới | Biên tập hoặc cổng tự duyệt |
| Flow 3 · Storyboard và tài sản | Kịch bản đã chốt, phong cách, lịch sử | Kế hoạch, nhận diện, nền, phụ kiện, liên kết | Director và người quản lý hình |
| Khung và kiểm định | Mẫu hợp lệ, ràng buộc và khung trước cần thiết | Ảnh theo nhịp, QA, quyết định, khóa | QA, Director hoặc người duyệt tay |
| Đọc truyện | Các ảnh đã chốt và câu đọc | Dòng thời gian đã biên tập | Người xem |
| Giọng, video | Dòng thời gian, giọng, âm thanh, cài đặt video | Bản xem thử, sau đó bản phát hành nội bộ | Người có quyền duyệt video |

`Flow 3` là cách Web tách phần sản xuất ra khỏi đồ thị chương. Trong log có thể thấy `scope="2"` ở khâu sản xuất. Xem thêm `phase`, `stepAction`, ID công việc và số chương trước khi kết luận chạy nhầm.

## Mở ca

1. Kiểm tra đúng URL, mã truyện, chương và trạng thái công việc. Nếu có job chạy, theo dõi đúng ID. Không mở thêm tiến trình Studio trên cùng data.
2. Xem phiên bản mã và người đang giữ quyền quyết định. Kiểm tra dung lượng, quyền sử dụng ảnh/giọng, kết nối và hạn mức. Ghi ảnh nào cho phép sửa, có được tạo video hay chỉ dừng tại Đọc truyện.
3. Ghi bốn dấu mốc khi làm tiếp chương cũ. Bản nguồn, kịch bản đã duyệt, kế hoạch ảnh và bản xem thử. Mỗi dấu mốc có thể mới hơn hoặc cũ hơn phần còn lại.
4. Với thao tác có thể làm mất hiệu lực kết quả, tạo bản sao an toàn trước. Ưu tiên thao tác hẹp nhất ở bảng cuối phần này.

## Tạo hoặc tiếp nhận bộ

- Tạo bộ mới hoặc chọn đúng bộ hiện hữu. Mã định danh kỹ thuật dùng chữ thường không dấu, số và gạch nối, tối đa 60 ký tự. Tên hiển thị giữ tiếng Việt. Chương là số nguyên dương. Kiểm tra tiêu đề và thứ tự trước khi nhập nhiều chương.
- Trong hồ sơ bộ, xác định phong cách, ảnh phong cách chuẩn, tên nhân vật chuẩn, biệt danh, đại từ và cách phát âm. Giữ ảnh phong cách và ảnh định danh tách biệt. Chỉ dùng tài sản được phép. Đặt quy tắc chung mang tính ổn định, không chèn diễn biến chương sau.
- Nhập văn bản chương, kiểm tra đầu cuối, dấu câu, xuống dòng và lời dẫn bị lẫn. Sách EPUB trong World Bible là tài liệu đối chiếu. Việc lập chỉ mục sách không tự tạo danh sách chương sản xuất.
- Với truyện kế thừa, chọn loại tác phẩm, mức kế thừa, chính sách và giới hạn của tác giả. Với truyện gốc, bỏ trống nguồn nền và dùng chế độ sáng tác. Đặt giọng cả bộ trước, xem lại ngoại lệ theo người nói.

## Flow 1 · Chạy theo dải chương

Trên Web chọn chương đầu và cuối. Các số cần liên tục, mọi chương phải đã nhập. Biểu mẫu chạy cụm kịch bản gửi `contentOnly=true`. Mỗi chương cần bàn giao nội dung trước khi chương kế dùng nó. Khi cổng duyệt dừng, mở đúng chương trong danh sách thay vì bấm chạy thêm một dải chồng lên. Máy chủ có hỗ trợ nhánh sản xuất cho cụm, nhưng thao tác cụm nội dung trên Web không mặc nhiên xuất hàng loạt video.

Đối chiếu bàn giao đã dùng nếu người khác vừa sửa chương trước. Studio lưu phiên bản bàn giao để biết đầu vào trước đây. Một chương đã làm xong có thể vẫn mang bản bàn giao cũ. Đánh giá tác động theo sự kiện, nơi chốn và thời kỳ trước khi quyết định tái biên tập.

## Flow 2 · Chốt nội dung một chương

1. Vào **Đọc hiểu**. Xem đoạn nguồn, nhân vật, đối tượng lời nói, biến cố và điểm nghi vấn. Nếu đầu vào sai, sửa nguồn trước. Thao tác đó tác động cả chuỗi.
2. Vào **Biên kịch**. Khi có 9Router, Studio lập dàn ý rồi viết tuần tự, biên tập toàn chương trước khi lưu. Bản đang viết có bản xem theo đoạn. Muốn can thiệp, dừng sau đoạn, sửa và lưu đoạn, kiểm tra bản đã sửa rồi Viết tiếp. Phần sau có thể phải viết lại nếu ngữ cảnh thay đổi.
3. Mở **Dàn ý và biên tập** tại Biên kịch hoặc tab Kịch bản. So lời đọc với hình dự kiến, tên người nói, mốc chuyển tuyến và lý do từng sửa đổi. Nếu đang xem bản nháp, chuyển sang bản đã lưu. Kịch bản cũ hoặc đã sửa tay sang hash khác có thể chưa có mục này.
4. Chạy **Kiểm định**. Phân biệt chạy bước độc lập và chạy tự động có cơ chế bằng chứng. Đọc nguyên văn câu bị đánh dấu, nguồn trích và trường đề nghị sửa. Đánh giá khác biệt giữa bản dịch, EPUB và chủ ý phóng tác.
5. **Duyệt kịch bản**. Nếu AI chưa thể xác nhận, ưu tiên sửa đúng câu, lưu rồi kiểm định. Duyệt thủ công dùng chính bản đang xem, có thể bỏ qua kiểm định. Ghi lý do vào phiếu giao ca. Việc duyệt tay không tạo chứng cứ QA mới.
6. Xác nhận bốn bước nội dung hoàn tất, đúng chương có trạng thái sẵn sàng chuẩn bị hình. Nếu chỉ bàn giao kịch bản, dừng tại đây.

## Flow 3 · Từ kịch bản đến bản xem thử

1. Chọn chương đã duyệt. Trong phần điều khiển sản xuất xác định điểm dừng. Chế độ mặc định dừng ở **Đọc truyện** trước khi tạo giọng khi chạy tự động theo luồng v8. Chế độ chạy thẳng đến bản xem thử bỏ lần dừng này. Kiểm tra lựa chọn mỗi lần bắt đầu. Nút chạy lẻ, chạy ảnh hàng loạt hoặc CLI có phạm vi khác.
2. Kiểm tra mục Storyboard. Mỗi khung cần có câu, thời kỳ, mốc không gian và những vai thực sự xuất hiện. Xem chỉ dẫn, prompt, prompt loại trừ, ảnh đính kèm. Nếu nhập phác thảo hoặc yêu cầu tay, xác nhận nội dung dùng cho chính khung.
3. Kiểm tra Tài sản. Duyệt ảnh chính trước ảnh phái sinh. Xem cả nền, góc phụ và hình thái theo thời kỳ. Các nút Tiếp/Trước giúp chuyển item, không đồng nghĩa với duyệt. Khi nút mờ, kiểm tra trạng thái, tệp, ảnh phụ thuộc và công việc đang chạy.
4. **Khung và kiểm định** hiển thị tình trạng từng khung. Khi bị giữ, xem lỗi và So sánh phiên bản. Chọn khóa bản tốt hoặc chỉnh mục tiêu rồi chạy tiếp. Đã chốt là quyết định giữ khung hiện hành, không bảo đảm mọi khung khác tự đúng.
5. **Đọc truyện**. Đọc theo thứ tự video. Xem câu dưới hình, người nghe, nhân vật xuất hiện từ đâu, tư thế, đạo cụ và cảnh chuyển ra sao. Thay, chèn hoặc xóa theo [quy tắc dòng thời gian](04-hinh-va-tieng.md). Báo cáo toàn chương là tùy chọn. Không cần chờ báo cáo để tiếp tục. Lượt báo cáo vẫn có thể phát sinh phí.
6. Bấm **Tiếp tục** từ điểm dừng để tạo giọng và dựng. Kiểm tra giọng mặc định, ngoại lệ và phần đọc thay thế. Nếu cuối lượt đã có bản xem thử, chuyển sang xem video. Tránh bấm chạy mới khi chỉ muốn mở kết quả có sẵn.
7. Duyệt video riêng sau khi người phụ trách đồng ý. Kiểm tra tệp MP4 và SRT, vị trí lưu và phiên bản. Duyệt trong Studio ghi nhận bản đã chốt nội bộ. Việc đăng lên nền tảng bên ngoài là một công việc khác.

## Khi muốn đổi một chi tiết

| Yêu cầu | Can thiệp ít nhất | Kiểm tra sau đó |
|---|---|---|
| Câu sai nội dung | Sửa kịch bản, duyệt lại | Bàn giao, World Bible, hình và giọng liên quan |
| Chỉ sai cách đọc | Cách phát âm hoặc `tts_text_vi` đúng phạm vi | Phân biệt phụ đề với tiếng. So lại hash và trạng thái audio |
| Ảnh hỏng, lời đúng, đã đến Đọc truyện | Thay phiên bản trong trình đọc | Lời không đổi, kiểm tra mốc liên kết và render |
| Muốn đổi một góc trước khi chốt | Chỉnh brief, prompt hoặc phác thảo đúng khung | Ảnh phụ thuộc, trạng thái khóa, QA |
| Cảnh quá ít hình | Chèn ảnh và chia lời bên trong khung đủ dài | Thời lượng hai phần, không hụt câu |
| Một khung không cần thiết | Xóa, chọn hàng xóm hợp lệ nhận lời | Đủ lời trong cùng cảnh |
| Thay thiết kế nhân vật hàng loạt | Chốt hồ sơ, đánh giá ảnh phụ thuộc trên bản sao | Chi phí, khóa, các chương đã xuất |
| Đổi video từ 720p sang 1080p | Đổi ở bước dựng và xem bước nào mất hiệu lực | Kích thước ảnh, xử lý cục bộ, bản xem thử mới |

## Đóng ca

Đợi lưu tại điểm an toàn, ghi ID công việc và trạng thái, chụp lại bằng chứng đã lược thông tin nhạy cảm. Tách danh sách mục đã duyệt tay, mục chờ tác giả và đầu việc được phép dùng thêm lượt. Kiểm tra người nhận có truy cập được đường dẫn, không sao chép data trong lúc job đang ghi.
