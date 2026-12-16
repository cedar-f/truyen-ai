# 04 · Director, kiểm định ảnh, trình đọc và video

## Một đoạn có thể sinh bao nhiêu ảnh?

Đoạn nguồn `d001` phục vụ đọc và viết. Cảnh `s001` có câu `s001-l01`. Khi chia lời thành các nhịp có thể vẽ, khung có thể mang mã `s001-b01` và nhịp hành động có thể có hậu tố phụ. Không suy ra số khung từ số câu, không tự ghép mã để sửa. Xác định mã thật qua Storyboard và tệp kế hoạch. Khung chèn ở trình đọc có thể mang mã `edit-…`.

`director.beats` dùng độ dài WAV phù hợp khi đã có tiếng, nếu thiếu thì ước lượng theo số từ, khoảng 3,5 từ mỗi giây và tối thiểu một giây mỗi lượt ở bước chia ban đầu. Độ dài bản dựng cuối dựa vào âm thanh. Đây là lý do việc chèn ảnh không kéo dài câu theo một số giây cố định.

## Chuỗi ra quyết định

| Lớp | Câu hỏi | Mã cần xem |
|---|---|---|
| Thế giới hình | Ai ở thời kỳ nào, ai hiện diện thật, ai ngoài khung? | `director.world_plan`, `character_design` |
| Bối cảnh | Nơi này phục vụ việc gì, ai sở hữu, dấu tích nào còn lại? | `location_bible`, `scene_design`, `environment` |
| Không gian | Trục, vị trí, góc nhìn, mốc cố định và tầm che có hợp lý? | `spatial`, `view_fallback` |
| Hình thái | Nhận diện, bộ đồ, phụ kiện riêng, biến thể, mẫu gốc? | `character_art`, `design_library`, `visual_locks` |
| Cao trào | Đâu là chủ thể, tỷ lệ, tác động, phản ứng, dư âm? | `combat`, `event_direction`, `action_direction` |
| Storyboard | Một khoảnh khắc có vẽ được và ăn khớp câu đang đọc? | `director.stage`, `reconcile`, `scene_art` |
| Liên tục | Khung nào phải lấy lại trạng thái từ đâu? | `continuity`, `production` |
| Lời nhắc | Điều gì phải vẽ, điều gì phải loại trừ, ảnh nào đi kèm? | `prompt_compiler`, `visual_prompts`, `workflow.image_request` |
| Kết quả | Chất lượng ảnh riêng lẻ và liên kết có đủ căn cứ? | `image_review`, `anatomy`, `frame_policy`, `director_repair` |

### Dựng tài sản

- Duy trì **một danh tính** cho nhân vật qua các biệt danh. Mẫu phụ mô tả thay đổi thực sự về hình thái, thời kỳ hoặc trang phục. Bản phân thân thông thường kế thừa nhận diện, chỉ đổi nhẹ màu nếu phù hợp. Kiểm tra người ở xa, ngoài khung và người chỉ được nhắc đến.
- Dùng ảnh phong cách để giữ nét, ảnh nhân vật để giữ nhận diện, bảng chi tiết để giữ vật dụng và ảnh nền để giữ mốc không gian. Kiểm tra đúng biến thể và quyền hiển thị của chi tiết trong cảnh. Không ép mọi vật thường có vào mọi ảnh.
- Nền gốc giữ cấu trúc. Biến thể có thể đổi góc, thời điểm, ánh sáng hoặc tình trạng môi trường. Ví dụ quay lại một khu vườn sau mưa phải giữ cổng, lối đi và gốc cây khi cùng thời kỳ, nhưng có thể có mặt đất ướt. Chủ nhân đang thiết triều cần vị trí đúng công năng. Khi góc phụ không đạt, Director có thể đổi góc dựa trên nền chính và kiểm tra ảnh mới.
- Kiểm tra chuỗi hành động theo kết quả nhìn thấy được, phản ứng, dấu tích và mức độ đã được truyện xác nhận. Không lạm dụng ảnh chuyển động sát nhau làm người xem không kịp đọc. Giới hạn mật độ là quyết định phân cảnh, không phải lệnh dịch chuyển thời lượng tiếng.

### Prompt Compiler

`compile_frame` trong `prompt_compiler.py` chạy cục bộ. Tại mốc này `FORMAT=4` là phiên bản định dạng nội bộ. Prompt gốc, mô tả khung, lớp thiết kế, chỉ dẫn về nhịp, loại trừ và ảnh đính kèm được xử lý theo vai trò. Khi có chỉnh tay hoặc shot override, giữ chỉ dẫn và bỏ các gợi ý diễn xuất/hiệu ứng tự động của bước compile. Khi cắt thời gian hoặc reset, không kéo dấu vết cũ sang hình mới. Có cảnh báo không đồng nghĩa với QA hình đã đạt.

Để truy nguyên một ảnh sai, so cùng phiên bản qua bốn nơi. Đọc lời và shot, xem prompt tác giả, xem prompt thực thi cùng negative, cuối cùng đối chiếu đúng tệp tham chiếu đã ghép. Một danh sách dài có thể được ghép thành bảng. Adapter ảnh có tối đa 4 tệp đính kèm sau gom nhóm và ngân sách 16 MiB cho dữ liệu ảnh đầu vào trước mã hóa. Nếu mặt quá nhỏ trên bảng, điều chỉnh mẫu hoặc góc, không chỉ kéo dài negative. Negative làm giảm rủi ro, không bảo đảm hình thể.

### Quan hệ giữa các khung

`continuity` kiểm tra storyboard trước khi sinh. Cạnh mang nguồn, điều giữ và điều đổi. Dùng `previous` cho tiền nhiệm, `return` khi quay lại tuyến cũ, `chapter` khi lấy mốc chương trước, `set` cho mốc không gian. Không chép tư thế chỉ vì tên trùng. Điều kiện tự tìm mốc dựa vào địa điểm, thời kỳ, lịch sử có thật và những vai liên quan. Có giới hạn ứng viên và kết quả AI nên vẫn cần kiểm tra.

Ví dụ A đang nói trong phòng → B là ký ức → C trở lại phòng. C cần giữ hướng và vị trí đã xác lập ở A. B không được thay nền của C. Nếu A thuộc chương 2, C nằm ở chương 5, xem lịch sử hình đã duyệt, cùng thời kỳ, mốc trở về và tệp nguồn. Nếu mốc hỏng, xử lý tham chiếu trước.

## Vòng tạo và kiểm định v8

1. `production.ordered` sắp phụ thuộc theo thứ tự topo. Ưu tiên mẫu, nền rồi khung đủ điều kiện. Gặp chu trình thì dừng, không chọn ngẫu nhiên. `drive` xử lý một mục mỗi lượt. Các job chạy lô độc lập, worker phân tích và phiên bản cũ có hành vi riêng.
2. Nếu ảnh đã lưu chờ QA, kiểm tra ảnh đó trước. Nếu cần tạo mới, gửi prompt cùng tham chiếu và mục tiêu kích thước. Ảnh trả về có thể khác khổ mong muốn. Khi cần vẫn có bước chuẩn hóa kích thước cục bộ.
3. QA xem đúng vai, nhận diện, hình thể, phụ kiện, hành động, nền và mức độ ảnh hưởng. Những lỗi gốc identity, anatomy, accessory, event ở chính sách khung có thể thành lỗi 10. Sai khác dàn cảnh nghệ thuật nhẹ chỉ được hạ thành lưu ý trong điều kiện cho phép, không được bỏ qua ràng buộc tay.
4. Khi ảnh đạt, Director đối chiếu mốc và ngữ cảnh. `production.check` chuyển các vấn đề Director ảnh hưởng từ 7 trở lên sang xử lý. Đây là ngưỡng riêng, không phải ngưỡng người dùng của mọi phép QA. Ảnh đã đạt và chốt được ghi vào kế hoạch theo trạng thái, không tự vẽ lại các khung sau đã khóa chỉ vì một ảnh trước thay đổi.
5. `image_review.MAX_REPAIRS=2` áp dụng cho sửa tự động trực tiếp. Director có thể đổi phương án, kiểm lại, hoặc giữ chờ người quyết định. `frame_policy` nhóm lỗi theo nguyên nhân, đo lỗi nghiêm trọng, đỉnh và tổng. Khi có hai lần không cải thiện so với trạng thái tốt nhất, có cơ chế chặn lặp, ngoại lệ khi cùng nhóm lỗi đã tốt hơn. Không suy ra tổng số lần gọi AI tối đa từ số 2.
6. Khi kẹt, xem lịch sử và bằng chứng lỗi. Nút duyệt tay cho ảnh đang chờ hoặc chọn một phiên bản hợp lệ là quyết định của người xem. Vẫn cần đúng chương, đúng bản, có tệp, đủ phụ thuộc và chưa khóa. Lựa chọn bản cũ ở khung v8 dùng tệp thuộc khung trong thư mục assets. Không đổi đuôi, tráo tệp hoặc sửa số revision. Một bản được người xem chốt không phải kết quả QA tự động.
7. Nếu đã khóa nhưng muốn thay trong video, vào Đọc truyện sau khi đủ hình. **Báo cáo liên tục toàn chương** là chức năng riêng có thể tiêu tốn lượt và không phải cổng trước voice. Kiểm tra báo cáo có khớp timeline mới không.

## Biên tập tại Đọc truyện

| Thao tác | Điều kiện | Kết quả và cách kiểm tra |
|---|---|---|
| Thay | Chọn bản lưu, ảnh tải lên hợp lệ hoặc đề xuất AI đã chọn | Giữ lời và vị trí. Xem mép nối hai phía |
| Chèn trước/sau | Có điểm chia nằm trong phần lời của khung | Hai ảnh chia lời theo vị trí từ. Nếu cắt giữa câu, phần khoảng âm thanh được chia theo tỷ lệ |
| Xóa | Còn khung kề hợp lệ trong cùng cảnh | Chuyển toàn bộ lời sang khung nhận. Khung duy nhất không xóa được |
| Hoàn tác | Còn mục trong `reader_edits` | Bỏ thao tác cuối rồi dựng lại thứ tự |
| Đặt làm mốc | Chỉ chọn khi hình mới là trạng thái muốn kế thừa | Kiểm tra ảnh dùng làm mốc ở chương tiếp, tránh dùng minh họa ẩn dụ |

Thao tác yêu cầu plan có Director, revision còn đúng, không còn ảnh thiếu duyệt. Nhật ký nằm trong `image-jobs.json`. `reader.project` dựng phiên bản dùng để kết xuất. `sequence_review.verify_coverage` kiểm đủ lời và tệp trước khi lưu. AI đề xuất ảnh phát sinh lượt. Thay từ tệp không mặc nhiên yêu cầu gọi AI hay tái kiểm định toàn chương. Ảnh tự nhập cần được chủ truyện kiểm tra chất lượng và quyền dùng.

## Giọng, phụ đề và bản xuất

- `voices.json` chọn giọng bộ và ngoại lệ theo mã người nói. `tts_text_vi` dùng khi cần đọc khác chữ hiển thị. `audio.json` và WAV cho phép dùng lại những lượt phù hợp. Khi thay một câu, so đúng mã lời và giọng trước khi quyết định tạo lại. Đừng xóa cả thư mục âm thanh.
- VieNeu v3turbo chạy CPU. Piper cần cặp tệp model. Vbee dùng `export-vbee` và `import-vbee`, giữ tên và thứ tự theo gói xuất. Kiểm tra WAV nhập, giọng, cách đọc và quyền sử dụng. Nghe mẫu trên máy mới vì danh mục giọng chỉ chứng minh đã phát hiện thư viện hoặc tệp.
- `media.py` xử lý 24.000 mẫu mỗi giây, 24 khung hình/giây, tương ứng 1.000 mẫu mỗi tick. Có khoảng ngắt theo biên cảnh, `SCENE_GAP` bằng 1/3 giây. Phần chèn ước tính theo từ, không đánh dấu âm vị. Nghe thử các điểm chèn, các câu rất ngắn và cuối phim.
- Video 720p hoặc 1080p, bố cục comic/plain, nhãn cảnh và hiệu ứng theo cấu hình. FFmpeg tạo H.264, âm thanh AAC, phụ đề mov_text và SRT riêng. `studio/candidate.json` trỏ bản xem thử, `published.json` trỏ bản đã duyệt. Đường dẫn tương đối tính từ data. Thay đổi hình, giọng hoặc cấu hình có thể làm bản cũ không còn hiện hành.
- Trước khi bàn giao tệp, mở từ đúng manifest, kiểm đầu/giữa/cuối, các điểm chuyển tuyến, chữ Việt, âm lượng, lời cuối, số cảnh và bản quyền. Nếu đã bàn giao trước đó, ghi rõ bản thay thế, hash và người nhận. Không ghi đè lên bản đã giao mà không giữ lịch sử.
