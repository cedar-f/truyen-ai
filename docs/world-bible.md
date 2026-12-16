# Bộ nhớ truyện trong Studio v7

> Với v8, ưu tiên [sổ tay bàn giao](ban-giao-v8/README.md), [quy trình biên kịch và World Bible](ban-giao-v8/03-bien-kich-world-bible.md) và [ghi chú phát hành](../RELEASE_NOTES.md). Nội dung bên dưới được giữ để đối chiếu với phiên bản cũ.

## Bắt đầu

Chọn bộ truyện và chương rồi mở **World Bible** cạnh ba tab Flow. Mọi tra cứu mặc định dừng ở chương được chọn. Đổi chương để nhìn lại những gì độc giả được biết tại mốc đó.

- **Thiết lập bộ truyện** ghi nguồn cảm hứng, loại sáng tác, mức kế thừa và các nguyên tắc áp dụng cho toàn bộ tác phẩm. Với truyện mới, để trống tên tác phẩm nền. Không đặt chi tiết tiết lộ muộn trong ghi chú chung.
- **Thêm thiết lập tác giả** ghi riêng mốc sự kiện có hiệu lực, mốc hé lộ, chương hết hiệu lực và những người biết. Dùng ô thời kỳ để phân biệt hồi ức và hiện tại. Lưu một thiết lập mới rồi ẩn thông tin sai trong phần nguồn và chỉnh sửa của dòng cũ.
- **Cập nhật các chương** dùng ChatGPT qua 9Router. Kết quả theo từng phần được lưu để chạy tiếp. Thay đổi nguồn hoặc phê duyệt kịch bản mới sẽ đánh dấu chương cần cập nhật. Khi chưa có bản duyệt, dữ kiện từ văn bản nguồn của một chương không được dùng làm diễn biến đã chốt ở chương kế tiếp.
- **Đối chiếu hình chương này** dùng ảnh thực tế và hồ sơ tạo hình để tìm khung chưa khớp. Nút này có thể sửa storyboard, đánh dấu khung cần vẽ lại và tạo công việc cho nền còn thiếu. Xem báo cáo trước khi bấm **Chạy tự động đến bản xem thử**.

## Phạm vi ba chế độ

| Chế độ | Dữ liệu tự động sử dụng |
| --- | --- |
| Theo chương | Chương hiện tại và những chương trước đã duyệt. Không truy vấn bản EPUB khi viết. |
| Kết hợp | Bổ sung trích đoạn liên quan ở các chương trước của EPUB nếu bật kế thừa và bộ truyện có nguồn nền. |
| Toàn bộ chương đã nhập | Tạo chỉ mục cho toàn bộ các chương trong Studio. Mốc chương vẫn giới hạn thông tin trả về. |

Có thể lập chỉ mục EPUB ở phần thiết lập. Tệp được đọc theo thứ tự trong sách, lưu phần văn bản vào SQLite trên máy. Các chương nguồn cần có tiêu đề bắt đầu bằng Chương hoặc Chapter và số. Tra cứu tự động bỏ qua số trùng, tiêu đề không xác định và phần vượt cả giới hạn số chương hoặc thứ tự đọc. Một số bản dịch có thể khác phân chương, nên kiểm tra tiêu đề và đoạn dẫn trước khi dùng. Tìm kiếm toàn văn EPUB không tạo hàng trăm chương sản xuất hay chạy mô hình cho từng mục trong sách.

## Từ văn bản tới video

Trong **Vật phẩm và phụ kiện**, mở từng vai để xem các thời kỳ, danh sách khung có mặt, mốc thay đổi và dẫn chứng. “Ngoài khung” chỉ mô tả điều nhìn thấy. “Chưa rõ” giữ nguyên sự bất định khi truyện chưa cho biết kết quả. Mục **Đạo cụ trong storyboard** nhóm chỉ dẫn trùng theo mã khung và tách chúng khỏi mốc sự kiện. Hồ sơ trong `world-bible/costumes` giữ cả trang phục ở mẫu gốc đã dùng khi không có bản phân tích riêng cho mẫu đó.

Với truyện có nguồn nền, mức kế thừa Cao và chế độ Kết hợp hoặc Toàn bộ, bước tạo hồ sơ mỹ thuật có thể tra cứu riêng trong toàn cuốn EPUB. Tên và biệt danh dùng để chọn một số đoạn liên quan cho 9Router. Bộ lọc giữ cụm từ ngắn có trong đoạn được dẫn và khớp với tên đang tra. Gợi ý vẫn có thể sai vai hoặc thời kỳ. Studio hiển thị chúng riêng, kèm vị trí trong sách. Không sử dụng chúng để xác nhận sự kiện, chuyển chủ hay yêu cầu vẽ lại tranh cũ. Với một storyboard có sẵn, nút **Tra cứu tạo hình trong EPUB** chỉ cập nhật phần tham khảo. Muốn chốt một chi tiết cho truyện, thêm thiết lập tác giả với mốc áp dụng tương ứng.

Flow 1 dùng hồ sơ chung trong ngữ cảnh AI và điều phối cập nhật. Flow 2 đưa thông tin đã mở theo thời gian vào đọc, viết, kiểm định và sửa. Flow 3 lập hồ sơ theo thời kỳ, phân biệt vật ngoài hình với thất lạc, kiểm tra trạng thái từng cảnh trước khi chuyển sang tạo hình. Phần lời kể và kịch bản đã duyệt có ưu tiên hơn suy luận về nguyên tác. Chi tiết được AI trích xuất vẫn có thể sai. Có thể xem dẫn chứng và lưu đính chính của tác giả.

Bản xem thử lưu mẫu và trạng thái thị giác để dùng ở những chương sau. Mẫu chỉ tự gắn lại khi khớp nhận diện gốc, thời kỳ, thiết kế và phong cách. Hình ảnh được kiểm định riêng và theo chuỗi. Tác vụ Flow 3 dừng ở bản xem thử, giữ bản bàn giao cũ tới khi người dùng duyệt video mới.

Khi ảnh khóa cuối một nhóm vẫn minh họa phần cuối câu trước và thiếu một diễn biến, Director có thể chia thời gian hiển thị câu trước cho hai ảnh đã duyệt, rồi thêm tranh riêng cho câu còn thiếu. Studio kiểm tra thứ tự từ và thời gian trước khi lưu. Prompt và ảnh khóa không thay đổi. Nếu có một lỗi hình thể nhỏ lặp lại từ mẫu, Studio có thể sửa vùng đó trên khung truyện, giữ nguyên mẫu gốc và kiểm định lại hình đã sửa.

Khi nhiều lỗi dàn cảnh cùng liên quan một khung đã khóa, Director có thể đối chiếu ngược với ảnh đã duyệt của cùng nhóm bối cảnh và cùng hình thái nhân vật. Ảnh mốc dùng cho tư thế và vị trí, không thay lời kể. Studio gắn bản chụp tại thời điểm đối chiếu để tránh vòng phụ thuộc và vẫn kiểm tra lại chuỗi sau khi sửa.

## Dữ liệu và khôi phục

Sao lưu toàn thư mục data khi Studio đang rảnh. Mỗi bộ có world-bible/memory.sqlite3, settings.json, thư mục art và chỉ mục source.sqlite3 nếu có EPUB. Hồ sơ trích xuất, báo cáo và cache lưu tại studio trong mỗi chương. Khi di chuyển dữ liệu sang máy khác cần cấu hình lại kết nối trong Windows Credential Manager. Thư mục versions/pre-v7-* lưu bản image-jobs.json trước đối chiếu. Các tệp tranh và video cũ vẫn nằm trong thư mục chương. Không sao chép chồng dữ liệu giữa các bản Studio đang chạy.
