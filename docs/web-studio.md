# Truyện AI Studio

Studio chạy trên máy Windows và dùng chung dữ liệu với app desktop, Flow 1 và Flow 2 PowerShell. Mở PowerShell tại thư mục repo sau khi [cài runtime](van-hanh.md#cài-đặt-và-khởi-chạy).

```powershell
.\scripts\run.ps1 web --open
```

Mở `http://127.0.0.1:8765/` nếu trình duyệt chưa tự mở. Giữ cửa sổ PowerShell trong lúc làm việc. Dừng server bằng Ctrl+C. Dùng `web --port 8766 --open` nếu muốn đổi cổng. Để tiếp quản công việc trên máy khác, mở bản sao dữ liệu bằng `--data`. [Quy trình khôi phục](van-hanh.md#sao-lưu-và-khôi-phục-dữ-liệu).

## Quản lý dự án và Thùng rác

- Chọn dự án ở cột trái và mở **Phong cách hình ảnh** để sửa phong cách chung, kể cả khi chưa nhập chương. Sau khi đổi, chạy lại **Chuẩn bị tạo hình** và xử lý các bước phụ thuộc. Các video đã xuất vẫn có trong thư viện.
- **Xóa dự án** chuyển dự án vào **Thùng rác** cùng toàn bộ nội dung. Mở **Thùng rác** để khôi phục hoặc xác nhận xóa vĩnh viễn. Khi khôi phục mà tên đã có, Studio thêm `(2)`, `(3)` hoặc số còn trống. Studio cấp mã có hậu tố nếu khi tạo mới, mã nhập vào đang nằm trong Thùng rác. Sau khi xóa vĩnh viễn, có thể dùng lại mã đó.
- Nút **Nhập chương** dùng được khi đang xử lý một chương khác. Studio thêm chương vào danh sách và giữ màn hình hiện tại nếu còn công việc đang chạy.

## Dự án, chương và hai flow

- Cột trái mở các bộ và chương đã có. Dùng dấu cộng để tạo bộ hoặc đưa văn bản UTF-8 vào chương. Mỗi bộ có hồ sơ nhân vật, flow và giọng riêng.
- **Flow 1 · Cả bộ** mở hồ sơ nhân vật và thư viện bối cảnh, gọi Flow 2 cho chương đã chọn rồi xem kết quả bàn giao. **Chương kế tiếp** tìm chương đầu tiên còn việc theo mục lục.
- **Flow 2 · Từng chương** đọc hiểu, biên kịch, kiểm định, duyệt kịch bản, chuẩn bị tạo hình, duyệt mẫu nhân vật, dựng bối cảnh, duyệt khung, làm giọng, dựng video và duyệt bản dựng.
- Dùng **Chỉnh flow** để thêm, xóa, đổi thứ tự hoặc đổi phụ thuộc. Trong panel bên phải, mở **Bước** rồi chọn **Cấu hình bước** để đổi tên, mô tả, prompt và model. Với các bước có phụ thuộc, đổi các ô **Chạy sau các bước** để dời thứ tự thực thi. **Sao chép flow** lấy một flow từ dự án khác đã có chương. Bấm **Lưu flow** để áp dụng phiên bản mới cho dự án hiện tại.

Bạn có thể lưu **Cấu hình bước** khi bước đang chờ đầu vào hoặc khi flow đang chạy. Studio dùng cấu hình đã lưu từ bước tiếp theo. Tên bước, **Ghi chú hiển thị**, model và mức suy luận dùng cho các lần chạy sau, còn kết quả đã hoàn tất được giữ. Chỉ dẫn trong **Mô tả công việc**, **Prompt của bước** và các tùy chọn tạo đầu ra như nhãn trên video có thể mở lại bước đó và các bước phụ thuộc.

## Sửa văn bản và kịch bản

Mở dự án và chọn chương ở cột trái. Sơ đồ flow và panel làm việc hiển thị cùng lúc trên màn hình rộng.

- **Văn bản** cho phép gõ trực tiếp hoặc dùng **Nhập tệp TXT** để thay nội dung đang soạn. Bấm **Lưu văn bản** để áp dụng. Nếu nguồn thay đổi, chương quay về **Đọc hiểu**. Nguồn và kịch bản trước được lưu trong thư mục `versions/` của chương. Video đã xuất vẫn có trong thư viện.
- **Kịch bản** cho phép sửa từng cảnh, lời đọc, người nói, người nghe, biểu cảm và khoảng nghỉ. Chế độ **JSON** cho phép chỉnh cả cấu trúc. Bấm **Lưu kịch bản**, sau đó chạy **Kiểm định** và duyệt lại nếu có thay đổi. Nếu flow đang chờ một bước trước đó như **Đọc hiểu**, chạy bước được chọn trên sơ đồ rồi tiếp tục. Bản biên tập đã lưu được giữ khi chạy tiếp với cùng cấu hình **Biên kịch**. Nếu chưa có kịch bản, chạy **Đọc hiểu** và **Biên kịch** để tạo bản đầu.
- Nháp đang gõ được giữ khi chuyển tab trong phiên làm việc. Dùng **Nạp bản đã lưu** để lấy bản mới nhất từ đĩa. Nút lưu mở lại khi job sản xuất dừng hoặc hoàn tất.

## Chạy và duyệt

**Chạy toàn flow** tự chạy qua các việc sẵn sàng. Ở **Duyệt kịch bản**, Studio dùng AI sửa lỗi và góp ý, áp dụng bản sửa rồi kiểm định lại. Studio tiếp tục sửa nếu còn lỗi và dừng ở bước duyệt nếu chỉ còn góp ý. Khi báo cáo sạch, Studio tự duyệt kịch bản và tiếp tục đến bước cần bạn xử lý. **Chạy bước** xử lý việc đang chọn khi đủ đầu vào. Sau khi duyệt hoặc nhập tệp, dùng **Tiếp tục Flow 1** hoặc **Tiếp tục Flow 2**.

Rê chuột vào biểu tượng hoặc dùng Tab để hiện tên trạng thái. Dấu ✓ xanh lá là hoàn tất, dấu × đỏ là lỗi, vòng xoay tím là đang chạy và dấu ! màu hổ phách là cần xử lý. Đồng hồ xám báo thiếu đầu vào, chấm xám báo sẵn sàng. Studio giảm chuyển động theo thiết lập hệ điều hành.

Bấm vào một bước rồi mở **Nhật ký** để xem lần thực thi gần nhất, gồm giờ bắt đầu, giờ kết thúc, thời lượng, model, token và thông báo. Với dữ liệu cũ, Studio hiển thị thông tin đã lưu. Khi Codex hết thời gian chờ và lượt trước đã dừng, Studio tự thử lại một lần và ghi vào log.

Mặc định, **Kiểm định** chờ tối đa **20 phút cho mỗi lượt Codex xử lý một đoạn**. Đoạn tiếp theo và lượt thử lại đều bắt đầu với thời gian chờ riêng. Các bước Codex khác có giới hạn mặc định 180 giây mỗi lượt.

### Xem từng kết quả và dừng công việc

- **Đọc hiểu**, **Kiểm định** và **Chuẩn bị tạo hình** hiện kết quả từng đoạn hoặc nhóm prompt ngay khi lưu được. Trong panel **Kịch bản**, **Bản xem trước** hiện các đoạn đã viết trong lúc chạy. Kịch bản hoàn chỉnh được lưu để kiểm định khi viết xong cả chương.
- Muốn chỉnh một đoạn đang xem, bấm **Dừng sau đoạn để sửa**, đợi đoạn hiện tại lưu xong, rồi chọn **Lưu đoạn đã sửa → Viết tiếp**. Studio giữ nội dung bạn sửa và dùng lại kết quả AI có đầu vào còn khớp. Khi lời hoặc tình tiết thay đổi, đoạn sau có thể cần viết lại để nối mạch. Chỉ mở bản xem trước dùng kết quả đã lưu và không phát sinh thêm lượt AI.
- Ảnh xuất hiện khi lưu xong và cảnh báo hình cập nhật khi kiểm tra xong. **Giọng đọc** cho nghe từng lượt đã tạo được. **Dựng video** hiện tiến độ theo cảnh, rồi mở MP4 khi đã ghép xong.
- Bấm **Hủy lượt chạy** ở khu vực tiến độ hoặc mở **Công việc** trên thanh đầu để hủy một job kể cả khi đã chuyển sang tập khác. Studio giữ phần đã lưu. Codex nhận lệnh ngắt, FFmpeg được dừng và giọng cục bộ dừng khi lượt xử lý hiện tại có thể trả quyền điều khiển. Hủy lượt đang chạy vẫn có thể dùng một phần hạn mức đã tiêu thụ.

- Khi đã tự xem bản kịch bản đang lưu, chọn **Bỏ qua kiểm định và duyệt** ở **Kiểm định**, **Duyệt kịch bản** hoặc cuối tab **Kịch bản**. Studio duyệt đúng bản đang xem và mở **Chuẩn bị tạo hình**. Nếu phiên bản đó chưa được kiểm định, sơ đồ và **Nhật ký** ghi **Đã bỏ qua**. Sau khi sửa kịch bản, duyệt lại bản mới.
- Trong **Duyệt kịch bản**, bấm một **Lỗi** hoặc **Góp ý** để mở đoạn và cảnh ghi trong báo cáo. Với nhận xét liên quan nhiều cảnh, chọn cảnh cần sửa từ danh sách. Mỗi lượt lời có số và phần trích để bạn đối chiếu vị trí.
- **AI sửa tất cả lỗi** gửi các mục mức **Lỗi**. **AI sửa tất cả lỗi và góp ý** gửi cả hai loại nhận xét. Mỗi nút áp dụng bản sửa và kiểm định lại một lượt để bạn xem kết quả. Bạn có thể xem đối chiếu trong **Bản sửa đã áp dụng** và hủy khi công việc đang chạy.
- Trong **Chạy toàn flow**, Studio dừng ở bước **Duyệt kịch bản** nếu AI giữ nguyên, trả về một phiên bản đã kiểm định hoặc sau hai vòng liên tiếp số lỗi chưa giảm. Mở báo cáo và **Nhật ký** của bước để xem lý do. Studio dùng lại kết quả kiểm định của các đoạn có đầu vào còn khớp.
- Khi chưa có bản sửa cho mục đang chọn, **Hướng dẫn AI sửa** hiện nội dung đang lưu cạnh gợi ý từ kiểm định. Để trống **Hướng dẫn bổ sung** và bấm **AI sửa theo hướng dẫn** để Codex dùng lỗi hoặc góp ý đang chọn và đối chiếu truyện nguồn. Điền ô này nếu muốn bổ sung yêu cầu. Codex dùng bản nháp bạn đang soạn nếu có. Studio vẫn tự tạo đề xuất cho các cảnh có lỗi. Bạn có thể yêu cầu AI sửa lại một mục đã xử lý.
- **Trước khi sửa** và **Sau khi sửa** chỉ hiển thị những trường thay đổi. Bấm tên trường trong bản so sánh để tới ô sửa. Dùng **Áp dụng cảnh này** để lưu bản đang xem, hoặc đánh dấu các cảnh và bấm **Áp dụng nhóm**. Mục **Bản sửa đã áp dụng** giữ phần đối chiếu cho phiên bản hiện tại, kể cả khi tải lại trang. Bấm **Chạy Kiểm định lại** để kiểm tra bản mới. Nếu đã đọc lỗi và muốn duyệt bản hiện tại, chọn **Duyệt với lỗi còn lại** rồi xác nhận.
- **Giọng đọc** chọn giọng đã cài, nhập câu mẫu và nghe trực tiếp. Gán theo bộ hoặc vai. Khi dùng giọng trên máy, **Chạy tất cả** tạo âm thanh cho các lượt lời cần xử lý. Đặt cách lấy giọng thành **Chờ nhập tệp** nếu muốn dùng Vbee. Tải bộ lời ZIP, làm giọng trong Vbee và nhập WAV/MP3 theo mã lượt.
- **Video** xem ngay trong Studio, chọn phiên bản, tải MP4 và SRT. Studio mặc định ẩn các nhãn thời điểm trên hình. Bấm **Duyệt bản dựng và bàn giao** để chương tiếp theo có thể kế thừa nội dung. Thư viện cũng liệt kê các bản xuất trước từ app và CLI. Nếu lời bàn giao thay đổi, phiên bản bàn giao mới vẫn cần xem và duyệt, kể cả khi có thể dùng lại MP4.

## Dựng và duyệt hình

1. **Chuẩn bị tạo hình** tạo các cụm và điền prompt từ kịch bản đã duyệt. Ở **Cấu hình bước**, tùy chọn tự động dùng Codex nếu đã kết nối. Chọn **Codex soạn prompt** để yêu cầu AI phân cụm và soạn bố cục. Chọn **Từ kịch bản trên máy** để gom khung theo địa điểm, mạch thời gian và lớp kể. Cấu hình của dự án đang làm được giữ khi cập nhật app.
2. **Duyệt mẫu nhân vật** xử lý các mẫu còn thiếu. Dùng **Thêm mẫu nhân vật** để tạo mẫu bổ sung cho bộ khi cần.
3. **Dựng bối cảnh** mở từng cụm cảnh. Trong **Bố trí và biến thể**, chỉnh vị trí, ánh sáng, trục nhìn hoặc chọn biến thể cùng địa điểm. Để trống biến thể để dùng bối cảnh gốc. **Tách cụm** đặt lại nhịp mở từ một khung sau trong cùng địa điểm. Tạo hoặc nhập ảnh chuẩn rồi bấm **Duyệt ảnh** để lưu vào thư viện dùng lại ở **Flow 1 → Hồ sơ bộ truyện**.
4. **Duyệt khung truyện** đặt ảnh chuẩn, khung trước, khung hiện tại và khung sau cạnh nhau. **Ảnh tham chiếu** liệt kê đúng các ảnh gửi theo prompt. Mở **Chỉnh prompt gốc** nếu muốn sửa chỉ dẫn. **Chạy tất cả** tạo các ảnh còn thiếu hoặc cần tạo lại theo thứ tự. Mỗi khung cần bối cảnh và mẫu của các nhân vật có mặt. Nếu một khung trước bị đánh dấu lỗi hình ảnh, Studio tiếp tục dựa vào ảnh chuẩn và ảnh nhân vật.

Trong ba bước duyệt hình, **Tạo trong Studio** gọi ImageGen qua Codex. **Dùng AI khác** cho phép lấy prompt và tải ZIP chứa ảnh tham chiếu rồi nhập kết quả PNG, JPEG hoặc WebP. Sau khi tạo hoặc nhập khung trong Studio, Codex tự kiểm tra ảnh nếu tài khoản sẵn sàng. Nhấn **Kiểm tra bằng AI** để chạy lại khi cần. [Tạo ảnh tích hợp trong Codex](https://learn.chatgpt.com/docs/image-generation).

Ở **Dựng video → Cấu hình bước → Khổ video**, chọn HD hoặc Full HD. Studio so kích thước và tỷ lệ của khung với khổ dựng, gồm mức phóng khi ảnh được đặt vừa trong video. Codex xem thêm độ rõ của gương mặt, sự liên tục của nền, hướng nhìn và diễn xuất. Các lỗi phát hiện hiện cùng **Prompt sửa đề xuất**. Sửa prompt trực tiếp rồi bấm **Áp dụng và tạo lại** để dùng khung hiện tại làm ảnh gốc. **Tăng kích thước ảnh** có thể dùng khi chỉ thiếu điểm ảnh. Nếu ảnh nguồn đã mờ, dùng prompt sửa để tạo lại.

**Duyệt tất cả** áp dụng cho ảnh chờ duyệt chưa có cảnh báo. Mở **Khung cần xem** để xem các ảnh còn lại và dùng **Duyệt ảnh** nếu tự kiểm tra thấy phù hợp. Nếu kiểm tra AI gặp lỗi, ảnh vẫn nằm trong Studio để bạn kiểm tra hoặc thử lại.

Khi thay mẫu nhân vật, bản đang chờ duyệt có thể xem ở **Duyệt mẫu nhân vật**. Chương dùng mẫu cũ cho đến khi bạn duyệt mẫu mới. Sau khi duyệt, **Duyệt khung truyện** hiển thị số khung cần tạo lại. **Chạy tất cả** xử lý các khung cần tạo lại và các khung còn thiếu, rồi bạn duyệt chúng trước khi dựng video. Kịch bản, bối cảnh, khung không có nhân vật đó và các lượt giọng hiện hành vẫn dùng được.

Với chương đã làm trước khi có bước bối cảnh, mở **Dựng bối cảnh → Chuẩn bị lại hình chương** để áp dụng quy trình mới. Ảnh cũ vẫn có thể xem trong lúc duyệt bối cảnh mới và tạo lại các khung tương ứng. Video đã xuất vẫn có trong Thư viện.

## Thư viện video

- Thư viện gom các phiên bản theo tập. Chọn **Lọc tập** hoặc đổi thứ tự **Tập tăng dần / Tập giảm dần**. Trong **Phiên bản**, chọn xem tất cả, chỉ bản mới nhất hoặc ẩn bản mới nhất của mỗi tập. Bản mới nhất tính theo thời điểm xuất, dấu ✓ cho biết bản đã duyệt.
- Dùng **Xóa video** trên một bản hoặc chọn từng bản hay **Chọn cả tập**. Lựa chọn được giữ khi đổi bộ lọc trong cùng dự án, nên có thể chọn nhiều tập rồi bấm **Chuyển vào Thùng rác** một lượt.
- Mở **Thùng rác → Video** để khôi phục phiên bản. Bản bàn giao của video đã duyệt vẫn được dùng để nối mạch chương sau. Nếu dựng lại cho ra đúng bản đang trong Thùng rác, khôi phục bản đó để xem lại.

## ChatGPT và model

Mở **ChatGPT** ở góc trên để xem trạng thái kết nối hoặc bắt đầu đăng nhập. Trình duyệt mở trang xác thực chính thức của OpenAI. Codex dùng phiên đăng nhập trên máy và Studio đọc trạng thái sau khi bạn quay lại. [Tài liệu Codex App Server](https://learn.chatgpt.com/docs/app-server)

**Cài đặt dự án** đặt model mặc định. Cấu hình bước và tab **Chat AI** chọn model và mức suy luận riêng. Danh sách lấy từ tài khoản đang kết nối.

Ở tab **Chat AI**, dùng **Chat mới** để mở cuộc trò chuyện riêng cho chương. Chọn cuộc trò chuyện trong danh sách để xem lại hoặc bấm **Xóa chat** để xóa lịch sử đó trong Studio. Cuộc chat từ bản Studio trước xuất hiện dưới tên **Cuộc chat trước**. Chọn một bước trên sơ đồ để đổi ngữ cảnh. **Gửi Codex** mở lượt tư vấn theo bộ, chương và bước đã chọn. **Chạy bước đang chọn** và **Chạy Flow 1** hoặc **Chạy Flow 2** khởi động một lượt sản xuất cùng chỉ dẫn trong ô tin nhắn. Sơ đồ và khung chat nhận tiến độ theo thời gian thực. Bấm **Mở bước đang chờ** trong chat để vào Studio khi flow dừng ở bước cần duyệt hoặc nhập ảnh.

Thanh đầu hiện phần trăm hạn mức tài khoản Codex đã dùng. Bấm vào thanh để xem thêm các cửa sổ hạn mức và thời điểm đặt lại. Token vào và ra của từng lượt chat hoặc job cập nhật khi Codex gửi sự kiện. Chỉ số ngữ cảnh tính trên dữ liệu của model nếu có. Lịch sử chat, định nghĩa flow, trạng thái và cấu hình từng lượt chạy lưu dưới thư mục `studio/` của bộ hoặc chương. Video được giữ theo phiên bản.

Web dùng Codex App Server cho xác thực và các lượt AI, còn phần hình, giọng và FFmpeg dùng logic hiện có của Truyện AI. Đây là ứng dụng cá nhân trên loopback, dùng phiên tài khoản Codex của máy. Phần kết nối nhà cung cấp có thể bổ sung Claude ở lượt phát triển sau.

