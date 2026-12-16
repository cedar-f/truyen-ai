# 03 · Biên kịch, kiểm định và bộ nhớ truyện

## Ba tầng căn cứ

1. **Tác giả và bản chuyển thể**. Thiết lập tác giả có mốc hiệu lực, quy tắc chuyển thể và kịch bản đã duyệt là căn cứ vận hành. Tôn trọng thời điểm khán giả được biết và phạm vi của người biết.
2. **Nguồn chương và sách**. Văn bản nhập quyết định phạm vi kể. EPUB hỗ trợ so ý, tên riêng và thông tin nền khi chế độ cho phép. Chủ ý phóng tác có thể khác nguyên tác. Không tự lấy chương sau làm cách giải thích.
3. **Suy diễn và gợi ý**. Lời buộc tội, phỏng đoán, mệnh lệnh chưa thi hành, gợi ý phục trang cần được ghi đúng tư cách. Một câu “hãy đến nơi X” chứng minh có lệnh, chưa chứng minh người nhận đã tới X.

## Vòng đời World Bible

| Thời điểm | Xử lý | Phát sinh lượt |
|---|---|---|
| Nạp EPUB | Tách theo thứ tự trong sách, ghi chỉ mục cục bộ `source.sqlite3` | Lập chỉ mục cục bộ |
| Bắt đầu Flow 1, chạy toàn luồng hoặc bước Đọc/Viết/Review/Art có 9Router | `Studio._build_bible` lọc chương theo cấu hình và dấu tệp | Chỉ yêu cầu trích xuất với dữ liệu cần cập nhật, có cache |
| Trước khi có bản duyệt | `document` dùng đoạn nguồn, gắn lớp `source` | Có thể cần trích xuất |
| Trong biên kịch | Tra bộ nhớ trước chương và hồ sơ tác giả hợp lệ, dùng trích đoạn cùng sự kiện nếu có | Truy vấn SQLite cục bộ. Prompt lớn hơn có thể tăng token |
| Lưu duyệt | `_save_approved` lưu bàn giao và đánh dấu chỉ mục chương cần làm mới | Cổng tự duyệt cập nhật ngay. Duyệt tay chờ lần dựng phù hợp tiếp theo |
| Khi có bản duyệt | `document` lấy các cảnh trong `approved.json`, tách lời thuật, bỏ lời bình | Trích xuất lại theo bản chốt |
| Chuẩn bị storyboard | Tra lịch sử hình, hồ sơ nhân vật, địa danh, mẫu và sự kiện | Lập kế hoạch, QA và truy vấn sách mỹ thuật có thể gọi AI |
| Dựng video, đối chiếu hoặc sửa lịch sử | `remember_art` ghi snapshot hình theo chương, gồm trạng thái từng thời kỳ và đường dẫn tài sản | Ghi nhớ trạng thái không nhân bản toàn bộ ảnh |
| Sửa văn bản nguồn hoặc thiết lập bộ | Hủy chỉ mục chương hoặc làm cũ dấu chương. Dữ kiện tác giả được quản lý riêng | Lần chạy kế tiếp có thể phải dựng lại nhiều chương |

**Dấu tệp.** `file_stamp` dựa trên kích thước và thời gian sửa độ phân giải nano giây của `source.txt` và `approved.json`. Khi build còn có revision theo hướng dẫn, schema, thiết lập, lớp và nội dung. Sao chép mất timestamp có thể khiến Studio kiểm tra lại. Sửa trực tiếp SQLite/JSON hoặc giữ mốc cũ trong khi đổi nội dung có nguy cơ làm bộ nhớ sai. Đổi prompt trích xuất trong mã cũng cần xem lại các mục đã được bộ lọc file bỏ qua.

**Chi phí và phạm vi.** Nút **Cập nhật các chương** yêu cầu xem xét toàn bộ chương đã nhập. Một chương đã có revision và dấu hợp lệ có thể được bỏ qua. `build_many` mặc định 3 worker, giới hạn 5 trong hàm. Đây là xử lý các tài liệu bộ nhớ. Vòng sản xuất ảnh v8 vẫn chốt lần lượt. Không bấm cập nhật toàn bộ chỉ vì chuyển sang chương kế.

## Chính sách và giới hạn truy xuất

| Thiết lập | Cách dùng |
|---|---|
| `original` | Truyện độc lập. Bỏ đối chiếu EPUB cùng đoạn |
| `adaptation`, `retelling`, `source` | Cải biên, kể lại hoặc theo nguồn. Có thể so đoạn cùng chương khi đủ điều kiện |
| `prequel`, `sequel`, `parallel` | Tiền truyện, hậu truyện hoặc tuyến song song. Không suy ra hai chương cùng số là một sự kiện |
| `incremental` | Theo chương. Không tự tra cứu đoạn EPUB song song qua `parallel_passages` |
| `hybrid` | Cập nhật chương đang làm và các chương trước có bản duyệt khi cần. Dùng sách tham khảo theo loại và mức kế thừa |
| `full` | Xem xét toàn bộ chương đã nhập khi build. Giới hạn tiết lộ vẫn áp dụng lúc lấy dữ kiện |
| `none / low / medium / high` | Mức kế thừa. `none` tắt đường đối chiếu sách này. Tra cứu mỹ thuật toàn sách đòi hỏi mức cao và các điều kiện khác |

- `world_bible.retrieve` xét chương, mốc hé lộ, mốc hết hạn, vị trí, lớp, cờ ẩn và loại gợi ý. Truy vấn mặc định tối đa 25 kết quả. Call site có thể đặt giới hạn khác. Ưu tiên thiết lập tác giả, tra FTS theo chủ đề và bổ sung kết quả gần đây.
- `current=False` không dùng sự kiện lớp source chưa duyệt của chương trước làm diễn biến chốt. Hướng dẫn toàn chương cho Director dùng `current=True`. Truy vấn `for_scenes` dùng mốc cuối của nhóm cảnh và giới hạn 14. Không có bảo đảm mọi lời nhắc chỉ nhìn thấy một khung duy nhất. Cần kiểm tra tiết lộ trong cùng nhóm.
- `known_by` được truyền cho AI để kiểm tra tri thức nhân vật. Đây không phải bộ lọc phân quyền theo từng câu. Quy tắc toàn bộ truyện hoặc hồ sơ không nên chứa bí mật chưa lộ.
- Tìm kiếm sách tham khảo thông thường giới hạn theo cả số in và thứ tự trước chương, loại số trùng. So sánh cùng chương chỉ khi có đúng một mục khớp số và vị trí, đoạn tối đa 2.400 ký tự, tối thiểu 5 cặp từ chung và đạt 16% số cặp của đoạn sách. Dàn ý có thể lấy đến 24 đoạn ứng viên cho mỗi phần. Đầu vào thường lấy 4 đoạn. `align_evidence` bổ sung đoạn phù hợp nhất cho quyết định chuẩn hóa, trung hòa hoặc cần xác nhận khi trùng ít nhất 3 cặp từ với trích dẫn và hướng xử lý.
- Đường tra cứu tạo hình riêng có thể dùng mô tả ở phần sau của sách và gửi trích đoạn cho 9Router. Các gợi ý hình ảnh không xác nhận tình tiết tương lai. Tắt kế thừa hoặc không tải sách nếu quyền sử dụng không cho phép.

## Ghi dữ kiện thủ công

Vào **World Bible → Thiết lập tác giả**. Chọn đúng loại trong `character, relationship, event, location, rule, secret, state, item, design, ability`. Ghi tên chuẩn, mô tả một ý, thời kỳ, có từ chương, hé lộ từ chương, hết hiệu lực và người biết. `reveal` trống mặc định bằng `start`. `until` trống nghĩa là không ấn định kết thúc. Dữ kiện tác giả lưu `layer=author`, `status=locked`. Sửa một thông tin sai bằng cách ẩn mục cũ rồi thêm mục đúng. Kiểm tra không còn hai mục khóa cùng thời kỳ mâu thuẫn.

Ví dụ một nhân vật đã được trao huy hiệu từ chương 2, đến chương 5 độc giả mới biết, hết giữ ở chương 8. Điền start 2, reveal 5, until 7 nếu từ đầu chương 8 không còn giữ. Ghi thời kỳ cũ khi dựng hồi tưởng. Chuyển chủ cần một sự kiện riêng, tránh suy luận từ một lần không thấy trên hình.

## Flow 2 ở cấp mã

1. `ChapterRun.read_source` chia đoạn kỹ thuật, mặc định 1.600 ký tự và lưu `segments.json`. Kết quả đọc có diễn biến, vai và điểm chưa chắc. Đọc có thể dùng worker hoặc batch. Chỉ kết quả đủ đoạn, khớp hash mới dùng để viết.
2. `editorial.plan` nhận mạch, hồ sơ giọng, vai, quyết định nguồn và 1–8 nhịp mỗi đoạn. Kiểm tra thứ tự, mục đích, hình minh họa và trích dẫn liên tục trong đúng đoạn. Khi văn bản dài hơn 50.000 ký tự, có thể rút gọn phần chắc chắn thành sự kiện và đầu cuối đoạn. Không hứa đọc nguyên mọi chữ trong một yêu cầu.
3. `_write_sections` chạy theo thứ tự. Chuyển sang phần sau kèm cảnh cuối, hai lời cuối, mô tả hình, danh tính và chỉ dẫn biên tập. Giới hạn động lấy số lớn hơn giữa hạn mức mặc định và số nhịp cộng 2, chặn ở 12. Số cảnh không có chỉ tiêu cố định. Đoạn sửa tay ở bản xem trước được bảo toàn. Cùng một người có thể xuất hiện ở nhiều thời kỳ.
4. `prior_visual` đưa căn cứ cho thay đổi đồ dùng và trang phục từ các phần trước. Bỏ trạng thái minh họa suy nghĩ/hồi tưởng khi tìm mốc hiện hành. Giới hạn đến 12 mốc và 4 đoạn nguồn. Kiểm định dùng phạm vi nhân vật có mô tả liên quan. Chỉ trích dẫn nguồn được dùng như chứng cứ gốc.
5. `editorial.polish` biên tập một lần toàn chương. Được chỉnh lời, shot hoặc xóa lời bình dư với đúng địa chỉ và giá trị trước đó. Không xóa lời duy nhất của cảnh, không đè đoạn khóa, không tự thêm trường tùy ý. Trích dẫn của dấu báo được điều chỉnh lại sau khi bỏ lời bình. Dàn ý và biên tập có thể thử lại một lần với lỗi xác thực nội dung có đánh dấu. Không coi đó là cơ chế retry cho mọi lỗi mạng.
6. `ScriptAuditor` trong đường chạy tự động kiểm theo đoạn, xét hai biên lân cận. Phân biệt kiểm định độc lập dùng `run.review`. Báo cáo tự động có `qa.rounds`, `ledger` và lý do giữ khi cần. Xác minh bản vá kiểm phần chạm và hàng xóm nếu sửa cảnh biên. Đồng thời cập nhật events, revealed và open_threads cho đoạn thay đổi có metadata.
7. Cổng duyệt tự động tối đa 3 lượt kiểm định gồm lần đầu và đến 2 lượt vá. Điểm so sánh ưu tiên số lỗi nghiêm trọng, số mục chặn, tổng mức ảnh hưởng. Nếu kết quả không tốt hơn, giữ bản tốt hơn. `manual_reason`, trích dẫn không kiểm chứng được hoặc bất đồng nặng với sách có thể cần con người. Bí ẩn có chủ ý thuộc `open_threads`, không tự sinh lỗi.
8. Bản chốt lưu kịch bản, phương thức duyệt, báo cáo và bàn giao. Bản duyệt tay có thể chưa có kết quả kiểm định. `events` là điều đã diễn ra, `revealed` là điều khán giả biết, `open_threads` là điều chưa rõ. Bộ nhớ còn tách `explicit`, `reported`, `suggestion` và khóa tác giả. Các dòng ở lớp suy nghĩ hoặc được đánh dấu reported không được nâng thành explicit chỉ vì model trả nhãn đó cho chính dòng ấy.

## Khi có bất đồng

Xem cả lời thoại, chủ ngữ, cảnh trước và sau. So với đúng đoạn EPUB, giữ nguyên chủ ý đã xác nhận. Nếu chưa rõ thiệt hại vật chất, chỉ tả ảnh hưởng quan sát được. Nếu tranh chấp tác động thân phận, sống chết, phe phái hoặc thay đổi vĩnh viễn, lưu dấu cần xác nhận. Ghi quyết định và phạm vi hiệu lực. Một quyết định cho riêng một chương không trở thành quy tắc cho mọi truyện. Đối chiếu cả bước duyệt, chỉ mục và bàn giao sau khi sửa.

**Giới hạn quan trọng.** Dàn ý không biến toàn bộ EPUB thành bộ nhớ cấu trúc. Matching có thể bỏ sót đoạn dịch quá khác hoặc đánh số lệch. Nút cập nhật dữ kiện không tự vẽ lại ảnh đã chốt. Với hình cũ, kiểm tra trước rồi mới cân nhắc **Đối chiếu hình chương này** trên bản sao vì chức năng đó có thể đánh dấu khung phải thay.
