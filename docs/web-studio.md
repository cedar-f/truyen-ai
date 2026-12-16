# Truyện AI Studio v8.0

> Tài liệu liên quan cho v8 gồm [sổ tay bàn giao](ban-giao-v8/README.md), [quy trình biên kịch và World Bible](ban-giao-v8/03-bien-kich-world-bible.md) và [ghi chú phát hành](../RELEASE_NOTES.md).

## Dàn ý và biên tập trong Flow 2

Trong Studio khi kết nối 9Router, bước **Biên kịch** lập dàn ý từ văn bản, kết quả Đọc hiểu, World Bible và những đoạn sách tham khảo đủ căn cứ của cùng chương. Sau đó Studio viết các đoạn theo thứ tự, mang theo cảnh cuối và lời trước đó. Nhịp kể quyết định số cảnh. Khi minh họa hồi tưởng, nhân vật đang nói có thể nằm ngoài hình. Lời bình là tùy chọn.

Studio dùng thêm hai lượt AI chính cho cả chương để lập dàn ý và biên tập. Mỗi lượt có thể thử lại một lần nếu dữ liệu đối chiếu sai. Kết quả hợp lệ được lưu theo nội dung đầu vào. Lượt biên tập chỉ sửa đúng trường còn khớp với bản nháp hoặc bỏ lời bình dư. Các đoạn bạn đã sửa trong bản xem trước được giữ nguyên. Kiểm định xử lý bản sau biên tập. Nếu còn mâu thuẫn trọng yếu cần quyết định, Studio dừng tự duyệt. Bạn vẫn có thể duyệt tay.

Mở **Flow 2 → Biên kịch → Dàn ý và biên tập** để xem nhịp cảnh, cách xưng hô, căn cứ, lời thuật và các thay đổi. Mục này chỉ hiện với bản đã lưu khớp phiên bản biên tập. Kịch bản đã duyệt trước đây vẫn dùng được. Để áp dụng cho một chương cũ, chạy lại từ Biên kịch và kiểm định trước khi chuyển sang Flow 3. Viết lại có thể làm hình và tiếng cũ không còn khớp.


Studio dùng [ChatGPT qua 9Router](#chatgpt-và-model) để tạo và sửa ảnh. Ở bước đọc hiểu, bạn có thể chọn Gemini qua Antigravity. Bật kết nối 9Router trước khi chạy nhánh hình.

Studio chạy trên máy Windows và dùng chung dữ liệu với app desktop, Flow 1 và Flow 2 PowerShell. Mở PowerShell tại thư mục repo sau khi [cài runtime](van-hanh.md#cài-đặt-và-khởi-chạy).

```powershell
.\scripts\run.ps1 web --open
```

Mở `http://127.0.0.1:8776/` nếu trình duyệt chưa tự mở. Giữ cửa sổ PowerShell trong lúc làm việc. Dừng server bằng Ctrl+C sau khi công việc đã kết thúc. Để tiếp quản công việc trên máy khác, mở bản sao dữ liệu bằng `--data`. [Quy trình khôi phục](van-hanh.md#sao-lưu-và-khôi-phục-dữ-liệu).

## Quản lý dự án và Thùng rác

- Chọn dự án ở cột trái và mở **Phong cách hình ảnh** để sửa phong cách chung, kể cả khi chưa nhập chương. Sau khi đổi, chạy lại **Chuẩn bị tạo hình** và xử lý các bước phụ thuộc. Các video đã xuất vẫn có trong thư viện.
- **Xóa dự án** chuyển dự án vào **Thùng rác** cùng toàn bộ nội dung. Mở **Thùng rác** để khôi phục hoặc xác nhận xóa vĩnh viễn. Khi khôi phục mà tên đã có, Studio thêm `(2)`, `(3)` hoặc số còn trống. Studio cấp mã có hậu tố nếu khi tạo mới, mã nhập vào đang nằm trong Thùng rác. Sau khi xóa vĩnh viễn, có thể dùng lại mã đó.
- Nút **Nhập chương** dùng được khi đang xử lý một chương khác. Studio thêm chương vào danh sách và giữ màn hình hiện tại nếu còn công việc đang chạy.

## Dự án, chương và ba flow

Chọn chương ở cột trái. Lần đầu mở bộ, Studio vào **Flow 2**. Khi đổi chương, tab đang xem vẫn được chọn.

- **Flow 1 · Cả bộ** mở hồ sơ nhân vật và thư viện bối cảnh của bộ. **Chạy cụm kịch bản** xử lý một khoảng chương liên tiếp. Bảng **Bàn giao theo chương** hiển thị trạng thái nội dung và bản dựng riêng cho từng chương.
- **Flow 2 · Kịch bản chương** có Đọc hiểu, Biên kịch, Kiểm định và Duyệt kịch bản. Duyệt kịch bản công bố bản bàn giao nội dung để chương sau dùng. Trong phần **Nguồn nối mạch đã dùng**, mở **Xem bản đã dùng** để đối chiếu phiên bản của chương nguồn.
- **Flow 3 · Dựng hình chương** đọc bản bàn giao của chương đang chọn. Mở **Storyboard**, **Tài sản**, **Khung và kiểm định**, **Bản dựng** hoặc **Các bước sản xuất** để xử lý từng phần.
- Chọn **Cấu hình bước** để chỉnh chỉ dẫn hoặc model. **Chỉnh flow** mở các bước thuộc tab hiện tại để xem và cập nhật cấu hình.

## Chỉnh flow và điều kiện chạy lại

Bạn có thể lưu **Cấu hình bước** khi bước đang chờ đầu vào hoặc khi flow đang chạy. Studio dùng cấu hình đã lưu từ bước tiếp theo. Tên bước, **Ghi chú hiển thị**, model và mức suy luận dùng cho các lần chạy sau, còn kết quả đã hoàn tất được giữ. Chỉ dẫn trong **Mô tả công việc**, **Prompt của bước** và các tùy chọn tạo đầu ra như nhãn trên video có thể mở lại bước đó và các bước phụ thuộc.

| Thay đổi | Bắt đầu lại ở đâu |
| --- | --- |
| Sửa nội dung chương | Lưu trong **Văn bản**, rồi chạy **Đọc hiểu**. Bản nguồn và kịch bản trước vẫn tra được theo phiên bản. |
| Sửa cảnh, người nói hoặc nội dung lời | Lưu trong **Kịch bản**, chạy **Kiểm định** và duyệt bản mới. Ảnh và tiếng được dùng lại ở những mục còn khớp đầu vào. |
| Đổi prompt của một khung | Lưu ở **Duyệt khung truyện**, tạo hoặc nhập và duyệt lại khung đó. Khi hình đã đủ, chạy **Dựng video**. |
| Duyệt mẫu nhân vật mới hoặc đổi ảnh chuẩn | Tạo lại các khung đang tham chiếu mẫu hoặc bối cảnh đã thay. Xem số khung ở **Duyệt khung truyện**. |
| Đổi kiểu trang, nhãn thời điểm hoặc khổ video | Lưu **Cấu hình bước** của **Dựng video** rồi chạy bước đó với ảnh và tiếng đã duyệt. |

Mở **Nhật ký** của bước được đánh dấu để xem điều kiện còn thiếu trước khi chạy lại. [Cách tính phiên bản](kien-truc.md#kế-thừa-và-sửa-từng-phần).

## Sửa văn bản và kịch bản

Mở dự án và chọn chương ở cột trái. Sơ đồ flow và panel làm việc hiển thị cùng lúc trên màn hình rộng.

- **Văn bản** cho phép gõ trực tiếp hoặc dùng **Nhập tệp TXT** để thay nội dung đang soạn. Bấm **Lưu văn bản** để áp dụng. Nếu nguồn thay đổi, chương quay về **Đọc hiểu**. Nguồn và kịch bản trước được lưu trong thư mục `versions/` của chương. Video đã xuất vẫn có trong thư viện.
- **Kịch bản** cho phép sửa từng cảnh, lời đọc, người nói, người nghe, biểu cảm và khoảng nghỉ. Chế độ **JSON** cho phép chỉnh cả cấu trúc. Bấm **Lưu kịch bản**, sau đó chạy **Kiểm định** và duyệt lại nếu có thay đổi. Nếu flow đang chờ một bước trước đó như **Đọc hiểu**, chạy bước được chọn trên sơ đồ rồi tiếp tục. Bản biên tập đã lưu được giữ khi chạy tiếp với cùng cấu hình **Biên kịch**. Nếu chưa có kịch bản, chạy **Đọc hiểu** và **Biên kịch** để tạo bản đầu.
- Nháp đang gõ được giữ khi chuyển tab trong phiên làm việc. Dùng **Nạp bản đã lưu** để lấy bản mới nhất từ đĩa. Nút lưu mở lại khi job sản xuất dừng hoặc hoàn tất.

## Chạy và duyệt

| Nút | Cách dùng trong Phase 1 |
| --- | --- |
| **Chạy bước** | Thực thi bước kịch bản đã chọn và dùng cấu hình đã lưu. |
| **Chạy kịch bản chương** | Chạy Flow 2 của chương đang mở đến bàn giao nội dung. |
| **Chạy cụm kịch bản** | Chọn khoảng chương ở Flow 1. Studio công bố nội dung từng chương và dùng bản bàn giao cho chương sau. |

Trong hộp thoại chạy, chọn **Timeout mỗi lượt AI** tính theo phút và **Ngưỡng ảnh hưởng** từ 0 đến 10. Khi một chương đang chờ chương liền trước đã nhập bàn giao nội dung, Studio hiển thị chương còn thiếu.

### Vòng kiểm định và lịch sử sửa

Lượt tự động dùng tối đa **ba vòng kiểm định**, gồm một lượt kiểm định đầu và tối đa hai lượt xác minh bản sửa. Bản vá được giữ khi cải thiện báo cáo theo thứ tự số lỗi nặng, số mục chặn và tổng điểm mục chặn. Khi cần quyết định thủ công, Studio giữ bản đang dùng để bạn đối chiếu.

Trong **Kiểm định** hoặc **Duyệt kịch bản**, mở **Lịch sử sửa và kiểm định** để xem lỗi, góp ý, nội dung trước/sau, và bản sửa đã giữ hoặc đã loại. **Nhật ký** của bước ghi thông tin thực thi như model, thời gian, token và thông báo.

### Đặt model theo bước

- Với **Đọc hiểu**, chọn Gemini để xem danh sách model Antigravity hoặc dùng model văn bản của kết nối đang bật.
- Kiểm định kịch bản và hình ảnh mặc định dùng **GPT-6.3 Astra** (`cx/gpt-6.3-astra`) ở mức suy luận **Rất cao** (`xhigh`). Studio dùng riêng `cx/gpt-image-2.6-sunburst` để vẽ. Hai loại lượt này có thể có hạn mức khác nhau.

Rê chuột vào biểu tượng hoặc dùng Tab để hiện tên trạng thái. Dấu ✓ xanh lá là hoàn tất, dấu × đỏ là lỗi, vòng xoay tím là đang chạy và dấu ! màu hổ phách là cần xử lý. Đồng hồ xám báo thiếu đầu vào, chấm xám báo sẵn sàng. Studio giảm chuyển động theo thiết lập hệ điều hành.

Bấm vào một bước rồi mở **Nhật ký** để xem giờ bắt đầu, thời lượng, model, token và thông báo. Lượt văn bản hết thời gian có thể thử lại sau khi xác nhận lượt cũ đã dừng. Khi lượt tạo ảnh bị mất kết nối hoặc hết thời gian, Studio dừng chờ và không tự gửi lại yêu cầu đó. Kiểm tra lịch sử 9Router trước khi gửi lại để tránh tạo trùng.

Studio chờ mặc định **60 phút cho mỗi lượt AI**, ví dụ mỗi đoạn kiểm định hoặc mỗi ảnh. Đoạn tiếp theo và lượt thử lại đều có thời gian chờ riêng. Thay thời gian trong hộp thoại chạy kịch bản để lưu cho dự án.

### Xem từng kết quả và dừng công việc

- **Đọc hiểu**, **Kiểm định** và **Chuẩn bị tạo hình** hiện kết quả từng đoạn hoặc nhóm prompt ngay khi lưu được. Trong panel **Kịch bản**, **Bản xem trước** hiện các đoạn đã viết trong lúc chạy. Kịch bản hoàn chỉnh được lưu để kiểm định khi viết xong cả chương.
- Muốn chỉnh một đoạn đang xem, bấm **Dừng sau đoạn để sửa**, đợi đoạn hiện tại lưu xong, rồi chọn **Lưu đoạn đã sửa → Viết tiếp**. Studio giữ nội dung bạn sửa và dùng lại kết quả AI có đầu vào còn khớp. Khi lời hoặc tình tiết thay đổi, đoạn sau có thể cần viết lại để nối mạch. Chỉ mở bản xem trước dùng kết quả đã lưu và không phát sinh thêm lượt AI.
- Ảnh xuất hiện khi lưu xong và cảnh báo hình cập nhật khi kiểm tra xong. **Giọng đọc** cho nghe từng lượt đã tạo được. **Dựng video** hiện tiến độ theo cảnh, rồi mở MP4 khi đã ghép xong.
- Bấm **Hủy lượt chạy** ở khu vực tiến độ hoặc mở **Công việc** trên thanh đầu để hủy một job kể cả khi đã chuyển sang tập khác. Studio giữ phần đã lưu. Codex nhận lệnh ngắt, FFmpeg được dừng và giọng cục bộ dừng khi lượt xử lý hiện tại có thể trả quyền điều khiển. Hủy lượt đang chạy vẫn có thể dùng một phần hạn mức đã tiêu thụ.

### Sửa hoặc duyệt kịch bản

Điểm ảnh hưởng gắn với từng nhận xét trong báo cáo. Studio giữ mã đoạn và cảnh để mở đúng chỗ cần sửa.

| Điểm | Mức ảnh hưởng |
| --- | --- |
| **10** | Lỗi, chẳng hạn sai người nói, sai dữ kiện hoặc đổi trình tự làm sai nghĩa. |
| **7–9** | Góp ý về một điểm khiến người xem khó theo dõi đoạn trọng yếu. |
| **4–6** | Góp ý về diễn đạt, xưng hô hoặc chuyển lớp kể có thể gây nhầm. |
| **0–3** | Góp ý về văn phong, dấu câu hoặc nhịp đọc mà nội dung vẫn hiểu được. |

- Khi đã tự xem bản kịch bản đang lưu, chọn **Bỏ qua kiểm định và duyệt** ở **Kiểm định**, **Duyệt kịch bản** hoặc cuối tab **Kịch bản**. Studio duyệt đúng bản đang xem và mở **Chuẩn bị tạo hình**. Nếu phiên bản đó chưa được kiểm định, sơ đồ và **Nhật ký** ghi **Đã bỏ qua**. Sau khi sửa kịch bản, duyệt lại bản mới.
- Trong **Duyệt kịch bản**, bấm một **Lỗi** hoặc **Góp ý** để mở đoạn và cảnh ghi trong báo cáo. Với nhận xét liên quan nhiều cảnh, chọn cảnh cần sửa từ danh sách. Mỗi lượt lời có số và phần trích để bạn đối chiếu vị trí.
- **AI sửa tất cả lỗi** gửi các mục mức **Lỗi**. **AI sửa tất cả lỗi và góp ý** gửi cả hai loại nhận xét. Mỗi nút áp dụng bản sửa và kiểm định lại một lượt để bạn xem kết quả. Bạn có thể xem đối chiếu trong **Bản sửa đã áp dụng** và hủy khi công việc đang chạy.
- Trong **Chạy toàn flow**, Studio dừng ở bước **Duyệt kịch bản** nếu AI giữ nguyên, trả về một phiên bản đã kiểm định hoặc sau hai vòng liên tiếp số lỗi chưa giảm. Mở báo cáo và **Nhật ký** của bước để xem lý do. Studio dùng lại kết quả kiểm định của các đoạn có đầu vào còn khớp.
- Với **Run all with AI**, Studio đánh giá mức ảnh hưởng còn lại qua các vòng sửa. Studio dừng ở bước duyệt nếu AI giữ nguyên nội dung, quay lại bản đã kiểm định hoặc cùng nhóm nhận xét và điểm số vẫn lặp lại sau hai vòng sửa. Báo cáo cũ có góp ý chưa chấm sẽ được kiểm định lại.
- Khi chưa có bản sửa cho mục đang chọn, **Hướng dẫn AI sửa** hiện nội dung đang lưu cạnh gợi ý từ kiểm định. Để trống **Hướng dẫn bổ sung** và bấm **AI sửa theo hướng dẫn** để Codex dùng lỗi hoặc góp ý đang chọn và đối chiếu truyện nguồn. Điền ô này nếu muốn bổ sung yêu cầu. Codex dùng bản nháp bạn đang soạn nếu có. Studio vẫn tự tạo đề xuất cho các cảnh có lỗi. Bạn có thể yêu cầu AI sửa lại một mục đã xử lý.
- **Trước khi sửa** và **Sau khi sửa** chỉ hiển thị những trường thay đổi. Bấm tên trường trong bản so sánh để tới ô sửa. Dùng **Áp dụng cảnh này** để lưu bản đang xem, hoặc đánh dấu các cảnh và bấm **Áp dụng nhóm**. Mục **Bản sửa đã áp dụng** giữ phần đối chiếu cho phiên bản hiện tại, kể cả khi tải lại trang. Bấm **Chạy Kiểm định lại** để kiểm tra bản mới. Nếu đã đọc lỗi và muốn duyệt bản hiện tại, chọn **Duyệt với lỗi còn lại** rồi xác nhận.

## Flow 3 trong Studio v8

Sau khi duyệt kịch bản ở Flow 2, mở Flow 3. **Dừng ở Đọc truyện** là lựa chọn mặc định cho chương mới. Bấm **Chạy đến Đọc truyện** để tạo hình qua 9Router. Nếu muốn tạo giọng và dựng luôn, chọn **Đến bản xem thử** trước khi chạy. Cả hai chế độ đều chờ bạn duyệt video.

1. Director kiểm tra storyboard mới, tìm các tuyến quay lại sau hồi tưởng, sự kiện xen kẽ và các mốc của chương trước. Mở **Mốc liên kết** ở từng khung để xem ảnh nguồn, điều giữ lại và thay đổi. Khi tiếp nhận chương đang dở, Studio giữ kết quả đã duyệt và nối các mốc có thể xác định từ dữ liệu hiện có.
2. Studio xử lý lần lượt mẫu, bối cảnh và từng khung. Sau khi kiểm định hình ảnh đạt, Director đối chiếu khung với lời và các mốc. Khung được chốt và khóa trước khi xử lý tiếp. Nếu gián đoạn, chọn **Tiếp tục** để dùng lại ảnh và kết quả còn hiệu lực.
3. Khi gặp lỗi, Studio thử sửa có đối chiếu, rồi có thể đổi bố cục. Nếu các lỗi lặp lại mà không giảm mức độ hoặc cần đổi chỉ dẫn thủ công, chương dừng để bạn quyết định. Mở khóa là thao tác chủ động của người biên tập.
4. Sau khi chốt ảnh, Studio v8 mở **Đọc truyện** hoặc đi tiếp đến bản xem thử theo chế độ đã chọn. Studio chỉ tạo giọng sau khi bạn bấm **Tiếp tục** ở chế độ dừng để đọc. Kiểm định từng ảnh và bước Director trước khi khóa vẫn chạy như cũ.

### Khi một khung khó vẽ

**Khung và kiểm định → Vai trò và yêu cầu của khung** ghi rõ ai là vai chính, vai phụ, quần chúng hoặc nhân vật nền tại nhịp này. Kiểm định giữ dữ kiện truyện và yêu cầu tác giả. Với đám đông có thể khuất tự nhiên, số người chia từng hàng và hướng mặt của từng vai vô danh chỉ là gợi ý trừ khi có yêu cầu cụ thể. Nhân vật lạ, nhầm vai và lỗi hình thể vẫn chặn. Studio tách màu và nét từ ảnh phong cách để hạn chế việc đưa nhân vật trong ảnh đó vào cảnh khác.

Nếu việc đổi góc rồi giản lược bố cục vẫn không làm giảm lỗi, Studio lưu các phương án và dừng ở khung đang xử lý. Mở **So sánh phiên bản**, bấm ảnh để xem lớn và đọc nhận xét. Bản ít lỗi nghiêm trọng theo báo cáo có sẵn được đưa lên đầu. Ảnh cũ không còn báo cáo riêng sẽ được ghi rõ. Chọn **Duyệt thủ công và khóa bản đã chọn** nếu bạn chấp nhận cả các cảnh báo còn lại, rồi bấm **Tiếp tục**. Bạn cũng có thể sửa chỉ dẫn của khung. Bấm **Tiếp tục** khi chưa thay đổi gì sẽ không cấp lại lượt sửa cho cùng lỗi đã bế tắc.

### Góp ý liên kết toàn chương

Trong **Flow 3 → Đọc truyện**, bấm **Lấy góp ý liên kết** nếu muốn kiểm tra bản đang đọc qua 9Router. Đây là tác vụ nền tùy chọn, có thể dùng thêm lượt AI. Bạn có thể bấm **Tiếp tục** để tạo giọng và dựng video trong lúc chờ. Báo cáo chỉ ghi nhận xét, không sửa hoặc mở khóa ảnh.

Studio hiển thị tiến độ theo nhóm. Bấm **Dừng báo cáo** để hủy riêng tác vụ này. Khi chạy lại, Studio dùng lại các nhóm có dữ liệu và cấu hình trùng khớp. Nếu bạn thay đổi bản dựng trong lúc kiểm tra, Studio dừng báo cáo cũ và giữ bản biên tập mới. Bấm **Lấy góp ý liên kết** khi muốn kiểm tra lại bản đó.

### Biên tập ở Đọc truyện

- Dùng phím ← →, nút chuyển khung hoặc dải ảnh để đọc theo thứ tự dựng. Mở ảnh lớn bằng cách bấm vào ảnh. Trước khi tạo giọng, thời lượng là ước tính. Khi đã có âm thanh, Studio tính theo số mẫu âm thanh và tốc độ khung hình.
- **Thay ảnh** giữ phần lời hiện tại. **Chèn ảnh** cho chọn trước hoặc sau và điểm chia theo từ. **Xóa ảnh** gộp lời vào một khung liền kề cùng cảnh. Nếu cảnh chỉ còn một khung, hãy thay hoặc chèn trước khi xóa.
- Tải ảnh từ máy, chọn phiên bản đã lưu hoặc nhờ ChatGPT qua 9Router sửa hay tạo mới. Đề xuất AI chỉ được đưa vào bản dựng khi bấm **Áp dụng phiên bản**. Bạn tự quyết định chất lượng ảnh. Tùy chọn làm mốc chỉ ảnh hưởng các chương lập kế hoạch về sau.
- **Hoàn tác** lùi từng chỉnh sửa của chương. Ảnh và lời gốc vẫn được giữ lại. Bấm **Tiếp tục** khi đã đọc xong để tạo giọng và bản xem thử. Mỗi lần sửa hình, Studio kiểm tra phần lời còn đủ và đúng thứ tự trước khi lưu.

Thanh tiến độ cho biết bước đang chạy, số ảnh đã duyệt và số tác vụ đang tạo, đang kiểm định. Có thể **Tạm dừng** rồi **Tiếp tục**. Nếu kết nối mất khi đang gửi yêu cầu tạo ảnh, kiểm tra lịch sử ở 9Router trước khi bấm tiếp tục để tránh yêu cầu tính phí trùng.

Khi có mục **Cần bạn xử lý**, bấm mã ảnh. Với khung truyện, chọn **Chỉnh storyboard và phụ kiện** rồi **Lưu và tiếp tục tự động**. Mở **Director đã sửa … ảnh** để so sánh ảnh và chỉ dẫn từng lần. Khi thấy **Đã dựng video · Chờ bạn duyệt**, bấm **Xem bản dựng**. Studio không tự duyệt hoặc bàn giao video trong chế độ này.

## Dựng và duyệt hình từng bước

1. Ở **Flow 3 → Các bước sản xuất**, chạy **Chuẩn bị tạo hình** để lập storyboard từ kịch bản đã duyệt. Kiểm tra từng vai và mô tả thực sự xuất hiện trong cảnh. Người chỉ được nhắc trong lời thoại nên ở ngoài khung.
2. Ở **Tài sản**, bấm **Gắn ảnh phong cách** nếu bộ truyện có mẫu nét vẽ riêng. Vào **Tạo mẫu nhân vật**, xem diện mạo và tỷ lệ rồi **Duyệt mẫu**. Khi cần đổi mẫu, giữ ảnh đã duyệt làm chuẩn cho đến khi chốt phiên bản mới.
3. Trong **Tài sản → Nhân vật và phụ kiện**, tạo hồ sơ cho vai còn thiếu. Dùng **Gắn ảnh phụ kiện** để thêm ảnh riêng cho từng loại. Chỉ dẫn của khung quyết định phụ kiện nằm ở đâu, được đeo, cầm, đặt xuống hay đã rời khỏi người.
4. Vào **Tạo bối cảnh**, mở **Chỉnh prompt gốc** và mô tả phần không gian tĩnh. Ở **Vật mốc mặt bằng**, ghi mỗi mốc trên một dòng theo mẫu `Bệ sen | Bên phải sàn, cao một bậc`. Giữ thông tin diễn xuất trong storyboard. Studio tách hành động mở cảnh ra khỏi nền và dùng các mốc đã lưu để nối các góc máy. Kiểm tra bố cục, nguồn sáng và góc ảnh trước khi duyệt nền.
5. Mở **Storyboard**, chọn khung và xem **Ảnh tham chiếu**. Studio tự chọn ảnh nhân vật, phụ kiện, phong cách và nền theo dữ liệu đã lưu. Dùng **Chỉnh storyboard và phụ kiện** để sửa lựa chọn của khung. Nếu thiếu người trong danh sách nhân vật lên hình, sửa kịch bản và duyệt lại trước khi chuẩn bị hình.
6. Chọn **Mở prompt và tạo ảnh**. Studio ghép hướng dẫn của cảnh với quy tắc giữ tạo hình và danh sách ảnh đã đánh số. Khi có nhiều hơn bốn tệp, Studio giữ ảnh đầu riêng, ghép các ảnh tiếp theo thành bảng có chỉ dẫn hàng và cột. Bộ ảnh lớn có thể được thu nhỏ hoặc nén trong bản gửi. Tệp nguồn giữ nguyên.
7. Vào **Khung và kiểm định** để xem ảnh mới cạnh thông tin mẫu. Đối chiếu mặt, dáng, phục trang, vị trí và số lượng phụ kiện, tư thế, tiếp xúc với mặt đất, ánh sáng cùng bố cục. Khi cần sửa, ghi rõ phần cần thay đổi và phần phải giữ. Studio gửi ảnh cần sửa ở vị trí đầu, rồi gửi các mẫu tham chiếu.

Ví dụ với cảnh Ngộ Không quỳ dưới chân Như Lai, danh sách vai phải có cả hai người. Ghi rõ khoảng cách giữa kim cô và đầu, hai đầu cuộn của vòng, tư thế quỳ và vị trí chân Như Lai trên bệ. Giữ mặt và trang phục theo hai mẫu đã duyệt. Một ảnh mẫu chỉ ghi nhận diện mạo, còn hành động và trạng thái đạo cụ do cảnh quyết định.

Nếu kiểm định chưa hoàn tất, xem thông báo ở đúng ảnh và chạy lại bước kiểm định khi kết nối đã sẵn sàng. Không cần vẽ lại chỉ vì lượt kiểm định bị gián đoạn.

### Đọc prompt trước khi vẽ

Trong **Xem prompt đầy đủ**, phần **Positive prompt** mô tả nội dung cần vẽ và vai trò từng ảnh. Phần **Negative prompt** nêu những lỗi cần tránh theo loại ảnh. Studio ghép hai phần vào cùng yêu cầu gửi đến ChatGPT qua 9Router.

- **Mẫu nhân vật** giữ các góc mặt và dáng toàn thân đồng nhất. Đạo cụ có ảnh riêng chỉ được ghép khi khung cần đến.
- **Nền** chỉ có không gian, vật liệu, ánh sáng và vật cố định. Giữ riêng một vùng trống cho diễn xuất. Ghi rõ vật quan trọng trong prompt nền hoặc danh sách mốc.
- **Khung truyện** ưu tiên góc máy đã ghi trong storyboard. Mốc chỉ cần xuất hiện khi nằm trong tầm nhìn. Những mô tả như “bên phải” trên ảnh nền tính theo góc gốc. Khi quay sang góc khác, kiểm tra lại hướng nhìn, điểm tựa và tỷ lệ. Dùng phác thảo để chốt bố cục khó.

Để cấu hình cho cả bộ, mở **Phong cách hình ảnh → Thuật ngữ và phát âm**. Trường **Chi tiết cần tránh trong ảnh** bổ sung chỉ dẫn phủ định. Trường **Từ cần tránh trong prompt** lọc các cụm tiếng Anh trong nội dung mô tả và đưa chúng vào phần cần tránh. Kiểm tra lại tên riêng, trang phục và các chi tiết bắt buộc sau khi đổi danh sách.

Ở **Dựng video → Cấu hình bước → Khổ video**, chọn HD hoặc Full HD. Studio yêu cầu ChatGPT tạo bối cảnh và khung truyện mới theo khổ này. Mẫu nhân vật và phụ kiện dùng khổ tự động. Khi sửa, Studio yêu cầu khổ của ảnh hoặc vùng đang chỉnh. Nhật ký ghi khổ yêu cầu và khổ đã lưu.

ChatGPT có thể trả về khổ khác. Studio kiểm định ảnh gốc, tự căn khi dựng video và giữ nguyên những ảnh đã duyệt. Nếu cần phóng hơn 1,25 lần, bảng kiểm định sẽ nhắc bạn xem độ rõ. Bạn vẫn duyệt được ảnh đạt. Nút **Tăng kích thước ảnh** là tùy chọn thủ công, tạo bản mới cần kiểm tra lại. Nếu ảnh đã nhòe hoặc sai chi tiết, chỉnh **Prompt sửa đề xuất** rồi bấm **Áp dụng và tạo lại**.

### Xử lý nhiều ảnh trong một lượt

Trong **Flow 3 → Khung và kiểm định → Chỉ chạy phần hình ảnh**, bấm **Chạy tất cả ảnh chương** một lần để Studio xử lý hình ảnh của chương đang mở. Lượt này dùng ChatGPT qua 9Router và tự duyệt ảnh đạt. Nếu đã có đủ giọng đọc, bạn có thể chọn dựng thêm bản xem thử.

Studio giữ các ảnh đã duyệt và dùng lại báo cáo hợp lệ. Với ảnh còn thiếu hoặc cần tạo lại, Studio tạo ảnh, kiểm định và sửa tối đa hai lần. Mỗi khung chờ đủ mẫu nhân vật và nền đã duyệt. Trong cùng cụm cảnh, khung tiếp theo chỉ được tạo hoặc kiểm định sau khi Studio đã duyệt khung trước và gắn nó làm tham chiếu. Nếu một khung cần bạn xem lại, các khung phụ thuộc tiếp tục chờ, còn những nhánh độc lập vẫn chạy. Sau khi xử lý nguyên nhân, bấm lại **Chạy tất cả ảnh chương** để tiếp tục phần còn thiếu.

Để kiểm soát riêng từng bước, mở **Kiểm định ảnh**. Menu chọn khung hiển thị trạng thái từng ảnh. Màn duyệt mẫu nhân vật và bối cảnh cũng có các nút sau. Số trên mỗi nút tính theo loại ảnh đang mở trong chương. Nhiều cụm cảnh dùng chung một nền chỉ tính một lần.

- **Tạo ảnh đang chờ** tạo ảnh còn thiếu hoặc cần tạo lại do đầu vào thay đổi.
- **Kiểm định ảnh đang chờ** kiểm tra ảnh đã lưu khi chưa có báo cáo hợp lệ hoặc lần kiểm định trước gặp lỗi.
- **Áp dụng và tạo lại tất cả** dùng prompt sửa riêng cho mỗi ảnh còn lỗi, gồm cả phần đã chỉnh trong ô **Prompt sửa đề xuất**. Studio bỏ qua ảnh đạt, ảnh đã duyệt và ảnh cần sửa mẫu gốc. ChatGPT kiểm định từng bản sửa với ảnh cũ. Nếu bản mới không cải thiện kết quả, Studio giữ bản cũ để bạn đối chiếu.
- **Duyệt ảnh đạt** duyệt các ảnh đã kiểm định thành công và hết lỗi chặn. Bạn cũng có thể bấm **Duyệt ảnh** để duyệt riêng một ảnh.

Studio xử lý tuần tự các yêu cầu tạo và kiểm định ảnh. Mỗi biến thể chờ mẫu gốc. Các nút từng bước chỉ thực hiện thao tác được chọn. Để tự kiểm định và chốt liên tục, dùng **Chạy tất cả ảnh chương**.

Khi thay mẫu nhân vật, bản đang chờ duyệt có thể xem ở **Duyệt mẫu nhân vật**. Chương dùng mẫu cũ cho đến khi bạn duyệt mẫu mới. Sau khi duyệt, **Duyệt khung truyện** hiển thị số khung cần tạo lại. **Tạo ảnh đang chờ** xử lý các khung cần tạo lại và các khung còn thiếu, rồi bạn duyệt chúng trước khi dựng video. Kịch bản, bối cảnh, khung không có nhân vật đó và các lượt giọng hiện hành vẫn dùng được.

Với chương đã làm trước khi có bước bối cảnh, mở **Dựng bối cảnh → Chuẩn bị lại hình chương** để áp dụng quy trình mới. Ảnh cũ vẫn có thể xem trong lúc duyệt bối cảnh mới và tạo lại các khung tương ứng. Video đã xuất vẫn có trong Thư viện.

## Giọng đọc

- Khi Studio dùng chung môi trường Python với bản cài đặt khác, Studio cũng tìm giọng Piper trong thư mục `.runtime/voices` của bản cài đặt đó. Nếu hai nơi có cùng giọng, Studio ưu tiên bản của dự án đang mở khi có đủ tệp `.onnx` và `.onnx.json`.
- Chọn giọng đã cài, nhập câu mẫu và nghe trực tiếp. Gán theo bộ hoặc vai. **Chạy tất cả** tạo âm thanh cho các lượt lời cần xử lý khi dùng giọng trên máy. Các lượt nhập từ ngoài dùng lại được khi còn khớp câu đọc.
- Đặt cách lấy giọng thành **Chờ nhập tệp** nếu muốn dùng Vbee. Tải bộ lời ZIP, làm giọng trong Vbee và nhập WAV/MP3 theo mã lượt. Khi sửa lời sau lúc lấy bộ tệp, xuất lại bộ lời để có đúng phiên bản. [Tra giọng và bộ tệp Vbee](huong-dan.md#dùng-hn-ngọc-huyền-của-vbee).

## Dựng trang truyện

**Dựng video → Cấu hình bước → Bố cục video** mặc định là **Trang truyện ghép khung**. Studio ghép tối đa ba khung liền nhau trong cùng bối cảnh và lớp kể, làm nổi khung đang phát. Cảnh đổi địa điểm, đổi lớp kể hoặc đứng riêng được trình bày ở trang khác. Chọn **Một khung mỗi cảnh** để xem từng ảnh. Phiên bản xuất hiện tại tắt bong bóng thoại. Nội dung lời đọc có trong âm thanh và phụ đề SRT. Bật phụ đề trong trình phát MP4 khi cần.

Sau khi duyệt khung mới hoặc đổi bố cục, chọn **Dựng video → Chạy bước** để xuất bản xem từ kịch bản và các lượt âm thanh đã duyệt. Bản xem có trong **Duyệt bản dựng** và **Thư viện video**.

Studio mặc định ẩn nhãn thời điểm trên hình. Chọn **Nhãn thời điểm** ở cấu hình bước nếu cần hiện. Xem đúng phiên bản, tải MP4 và SRT, rồi bấm **Duyệt bản dựng và bàn giao** để chương sau kế thừa. Khi nội dung bàn giao thay đổi, duyệt bản mới kể cả khi Studio có thể dùng lại MP4.

## Thư viện video

- Thư viện gom các phiên bản theo tập. Chọn **Lọc tập** hoặc đổi thứ tự **Tập tăng dần / Tập giảm dần**. Trong **Phiên bản**, chọn xem tất cả, chỉ bản mới nhất hoặc ẩn bản mới nhất của mỗi tập. Bản mới nhất tính theo thời điểm xuất, dấu ✓ cho biết bản đã duyệt.
- Dùng **Xóa video** trên một bản hoặc chọn từng bản hay **Chọn cả tập**. Lựa chọn được giữ khi đổi bộ lọc trong cùng dự án, nên có thể chọn nhiều tập rồi bấm **Chuyển vào Thùng rác** một lượt.
- Mở **Thùng rác → Video** để khôi phục phiên bản. Bản bàn giao của video đã duyệt vẫn được dùng để nối mạch chương sau. Nếu dựng lại cho ra đúng bản đang trong Thùng rác, khôi phục bản đó để xem lại.

## ChatGPT và model

1. Bấm **ChatGPT · 9Router**. Nhập **API URL** và **API key**. Ví dụ cho máy chạy 9Router cục bộ là `http://127.0.0.1:20128/v1`. Nếu gửi qua mạng, dùng địa chỉ HTTPS của máy chủ bạn tin cậy.
2. Bật **Dùng ChatGPT qua 9Router** rồi chọn **Lưu cấu hình**. Khóa nằm trong Windows Credential Manager theo thư mục dữ liệu. Để trống khóa khi giữ nguyên URL sẽ dùng lại khóa cũ. Đổi API URL cần nhập lại khóa.
3. Mở lại và chọn **Kiểm tra cấu hình đã lưu**. Studio đọc danh sách model. Bước này chưa kiểm tra quyền tạo ảnh hoặc khả năng đọc ảnh thực tế.
4. Chọn model cho bước biên kịch và model có thị giác cho bước kiểm định. Đăng nhập trực tiếp bằng **Codex** chỉ là lựa chọn cho văn bản khi tắt 9Router. Khi mất kết nối, Studio sẽ không chuyển yêu cầu ảnh sang nhà cung cấp khác.

**Cài đặt dự án** đặt model mặc định. Cấu hình bước và tab **Chat AI** chọn model và mức suy luận riêng. Danh sách lấy từ tài khoản đang kết nối.

Ở tab **Chat AI**, dùng **Chat mới** để mở cuộc trò chuyện riêng cho chương. Chọn cuộc trò chuyện trong danh sách để xem lại hoặc bấm **Xóa chat** để xóa lịch sử đó trong Studio. Cuộc chat từ bản Studio trước xuất hiện dưới tên **Cuộc chat trước**. Chọn một bước trên sơ đồ để đổi ngữ cảnh. **Gửi Codex** mở lượt tư vấn theo bộ, chương và bước đã chọn. **Chạy bước đang chọn** và **Chạy Flow 1** hoặc **Chạy Flow 2** khởi động một lượt sản xuất cùng chỉ dẫn trong ô tin nhắn. Sơ đồ và khung chat nhận tiến độ theo thời gian thực. Bấm **Mở bước đang chờ** trong chat để vào Studio khi flow dừng ở bước cần duyệt hoặc nhập ảnh.

Thanh đầu hiện phần trăm hạn mức tài khoản Codex đã dùng. Bấm vào thanh để xem thêm các cửa sổ hạn mức và thời điểm đặt lại. Token vào và ra của từng lượt chat hoặc job cập nhật khi Codex gửi sự kiện. Chỉ số ngữ cảnh tính trên dữ liệu của model nếu có. Lịch sử chat, định nghĩa flow, trạng thái và cấu hình từng lượt chạy lưu dưới thư mục `studio/` của bộ hoặc chương. Video được giữ theo phiên bản.

Studio gửi văn bản và báo cáo kiểm định qua Codex App Server. Lượt vẽ gửi thẳng đến API ảnh của 9Router. [Tích hợp và API](tich-hop.md).

