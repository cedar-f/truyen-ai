# Truyện AI Studio v8.0

**[Sổ tay bàn giao v8](docs/ban-giao-v8/README.md) · [Ghi chú phát hành](RELEASE_NOTES.md) · [Sao lưu và khôi phục](docs/ban-giao-v8/06-du-lieu-va-khoi-phuc.md) · [Kiểm thử và nghiệm thu](docs/ban-giao-v8/09-nghiem-thu.md)**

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

### Quy mô và hình thể 7.8

- World Bible → Quy mô sự kiện và thần thông hiển thị trích đoạn, ý nghĩa, mốc tỷ lệ, cơ chế, phản ứng và dấu vết. Flow 3 → Storyboard cũng hiển thị các quyết định này theo khung. Sáu mức quy mô mô tả ảnh hưởng của hành động, tách riêng khỏi cấp năng lực.
- Khi có EPUB cùng chương, cùng vị trí và đủ trùng khớp, Studio dùng các đoạn liên quan để kiểm tra chủ ý và hệ quả ở bước kịch bản. Xung đột nghiêm trọng giữa hai nguồn cần người dùng quyết định. Truyện sáng tác mới và chế độ không kế thừa bỏ qua đối chiếu này.
- Flow 3 → Khung và kiểm định → Kiểm tra hình thể hiển thị từng vai cho ảnh Director tạo mới. Cảnh động dùng bốn vùng cắt từ ảnh gốc. Tư thế khó hoặc có nghi vấn được đối chiếu độc lập nếu cần. Không duyệt khi còn lỗi giải phẫu hoặc báo cáo thiếu. Ảnh cũ giữ nguyên kết quả đã duyệt.
- Khung con chỉ kế thừa chuyển bối cảnh ở nhịp đầu. Nếu đã đổi phương án góc phụ mà vẫn lỗi, Director có thể dàn lại các khung chưa duyệt từ nền chính. Giữ nguyên các ảnh và chỉ dẫn đã khóa. Mọi khung thay thế cần được vẽ và duyệt lại trước khi dựng.

### Đạo diễn không gian 7.7

Trong World Bible → Địa danh, mở **Mặt bằng** để xem công năng, chủ nhân, quy mô, trục kiến trúc, cao độ và căn cứ thiết kế theo cảnh. Khóa địa danh được ưu tiên khi phân cảnh lại. Flow 3 → Storyboard → **Mặt bằng và góc máy** cho biết góc nhìn của khung, vị trí mốc và lý do dùng thêm ảnh nền.

Director thiết kế và kiểm tra mặt bằng theo nhóm trước storyboard. Chỉ khi cần thấy vùng khuất, Studio mới tạo thêm tối đa hai góc từ mẫu chính đã duyệt. Mỗi khung chờ đúng nền, góc phụ, mẫu nhân vật và khung trước có liên quan. Hồ sơ phân biệt trạng thái ban đầu với thay đổi trong từng nhịp.

Khi tiếp tục tự động một chương 7.6 chưa có bản dựng, Studio đối chiếu ảnh nền hiện tại qua 9Router. Bộ ảnh có khóa hoặc chỉ dẫn thủ công được bảo vệ. Kế hoạch cũ lưu ở `versions/pre-v7.7-*`. Ảnh cũ được dùng để giữ nhân vật khi thay kiến trúc. Chương đã xuất bản hoặc có video chờ duyệt không tự chuyển.

### Hồ sơ nhân vật 7.6

World Bible → Nhân vật hiển thị từng hình thái, vai trò, lý do chọn bộ đồ, phụ kiện, nguồn và kết quả duyệt thiết kế. Flow 3 → Storyboard → Hồ sơ nhân vật hiển thị trạng thái ở góc máy cụ thể, mẫu tham chiếu và quyết định khi chuyển phiên bản. Dùng khóa dữ kiện của tác giả để ưu tiên thiết lập riêng của truyện.

Director lập và kiểm tra hồ sơ theo nhóm trước storyboard. Khi dựng từng khung, Studio áp dụng trạng thái theo thời kỳ và góc máy, kiểm tra prompt tại máy và dùng các mẫu phù hợp. Các nhóm độc lập chạy tối đa năm luồng. Khung phụ thuộc vẫn đợi ảnh trước được duyệt.

Khi tiếp tục tự động chương 7.5 chưa dựng xong, Studio đối chiếu cả ảnh đã duyệt. Ảnh khóa và chỉ dẫn thủ công được giữ. Chi tiết từ nguyên tác gây xung đột với khung khóa sẽ nhường cho lựa chọn của người duyệt. Studio lưu bản kế hoạch trước khi chuyển trong `versions/pre-v7.6-*`. Ảnh đề nghị sửa được dùng làm mẫu chỉnh cục bộ. Các chương đã có bản dựng chờ duyệt hoặc đã xuất bản không tự chuyển.

### Hồ sơ địa danh 7.5

Mở **World Bible → Địa danh** để kiểm tra từng khu vực, mốc nhận diện, công năng, kiến trúc, lịch sử, nguồn và độ tin cậy. Chỉ dẫn mỹ thuật đã khóa được ưu tiên khi phân cảnh lại. **Flow 3 → Tài sản → Bối cảnh chương** hiển thị ảnh chuẩn, điểm kiểm định và danh sách khung dùng mỗi nền.

Director lập hồ sơ và đối chiếu thiết kế theo nhóm trước khi vẽ. Nguồn gồm thiết lập tác giả, truyện hiện tại, mẫu đã duyệt, các đoạn EPUB có số chương xác định tới chương đang dựng và tư liệu nền theo chế độ kế thừa. Với phóng tác có thể bổ sung tư liệu đã đối chiếu vào `world-bible/location-sources.json` của bộ truyện. Mỗi mục trong mảng có `base` (tác phẩm nền), `name` (địa danh), `start` (chương bắt đầu), `citation` (xuất xứ) và `text` (mô tả mỹ thuật). Không dùng tư liệu nền cho truyện sáng tác mới hoặc khi tắt kế thừa.

Khi chạy tiếp tự động một chương v7.1–7.4 chưa có bản dựng, Studio lưu kế hoạch cũ vào `versions`, thay nền mâu thuẫn nghiêm trọng và dùng ảnh cũ để chỉnh riêng phần nền nếu có. Cụm có ảnh khóa hoặc chỉ dẫn thủ công được giữ lại. Mốc cố định và thiết kế mới tạo phiên bản nền riêng. Điểm kiểm định giúp so sánh ảnh. Lỗi nhận sai địa danh, sai thời kỳ hoặc mất mốc bắt buộc vẫn chặn duyệt dù điểm tổng cao.

### Tạo hình theo hoàn cảnh 7.4

Ở **Flow 3 → Storyboard**, chọn khung rồi mở **Tạo hình theo hoàn cảnh** để xem dịp xuất hiện, thời kỳ, phục trang, điểm nhận diện và căn cứ của từng vai. Hai cảnh cùng có lời thoại vẫn có thể là sinh hoạt riêng hoặc nghi lễ. Director lập kế hoạch chung trước khi chia khung. Khi vẽ và kiểm định, Studio chỉ dùng các vai trong hình và phân biệt chi tiết hiện diện, ngoài khung, vắng mặt hoặc chưa rõ. Các gợi ý mỹ thuật có thể bỏ qua nếu không phù hợp với góc máy.

Khi tiếp tục tự động một chương v7 đang dựng dở, Studio giữ nguyên ảnh đã tạo, các prompt tự chỉnh và lời đọc. Phần chuyển đổi chỉ áp dụng cho khung chưa vẽ còn dùng mẫu tự động. Studio sao lưu storyboard cũ vào thư mục `versions` của chương và không chuyển các chương đã có bản dựng hoặc đã bàn giao.

### Prompt Compiler 7.3

Mở **Flow 3 → Storyboard** hoặc **Khung và kiểm định**, chọn một khung rồi mở **Prompt Compiler**. So sánh mô tả gốc với nội dung cần vẽ và điều kiện cần tránh. Bên dưới có danh sách ảnh tự gắn. Với ảnh từ bản trước, đây là bản xem trước cho lần tạo mới. Các chỉ dẫn riêng khi tạo hoặc sửa và hướng dẫn đóng gói ảnh của 9Router được thêm khi gửi.

Studio biên soạn tiếng Việt tại chỗ cho từng khung. Mô tả, góc máy, tạo hình và ngoại trang của khung quyết định nội dung. Gợi ý về cả chuỗi được tách khỏi một khoảnh khắc. Hiệu ứng phụ thuộc nhịp và vai hiện diện. Khi chuyển cảnh, Studio bỏ tư thế và dư âm tạm thời từ cảnh cũ. Chỉ dẫn chỉnh tay thay thế mô tả tự động, các mẫu và ràng buộc tạo hình vẫn được giữ.

Khi phân cảnh mới, lượt kiểm định storyboard sẵn có nhận thêm gợi ý sẽ dùng để vẽ và có thể loại gợi ý sai nhịp. Không có lượt AI riêng cho Compiler. Dữ liệu bổ sung có thể tăng lượng văn bản xử lý. Trước khi gửi, Studio so khớp các trường nguồn, mẫu và điều cần tránh với prompt. Nếu đối chiếu thất bại, khung đó trở về cách ghép cũ và hiện cảnh báo. So khớp văn bản không phát hiện được mọi mâu thuẫn ngữ nghĩa. Kiểm định ảnh và mạch truyện vẫn chạy như trước.

**Tiếp tục** giữ ảnh, đánh giá và storyboard đã lưu. Compiler áp dụng khi tạo mới hoặc sửa hình. Các khung đã vẽ chỉ dùng định dạng mới sau khi được tạo lại. Thay đổi phiên bản không tự chạy lại chương.

### Hành động và môi trường trong v7.1

Khi lập storyboard mới bằng Director qua 9Router, Studio phân loại từng đoạn lời kể, chọn khu vực, ánh sáng và trạng thái của địa danh. Dấu tích lâu dài ở cùng khu vực và thời kỳ được lưu từ những tranh đã duyệt. Hiệu ứng thoáng qua chỉ mô tả trong từng khung. World Bible hiển thị trạng thái môi trường và phong cách chuyển động của các vai theo thời kỳ.

Trong **Flow 3 → Chuẩn bị tạo hình**, chọn mật độ nhịp hành động. Số khung còn phụ thuộc số từ, thời lượng và ý nghĩa lời kể. Tăng mật độ có thể tăng số lượt tạo và kiểm định qua 9Router. Bố cục trang truyện dùng ô chéo, ô đôi và khung tràn trang. Ở chế độ một ảnh toàn màn hình, Studio vẫn giữ chuyển cảnh nhanh và hiệu ứng máy ngắn. Có thể tắt hiệu ứng trong cấu hình bước dựng video.

Với chương đã làm, chọn **Flow 3 → Storyboard → Dàn lại một đoạn**, chọn khung đầu và điểm kết thúc cụm, nhập chỉ dẫn nếu cần. Nút **Dàn lại và tạo ảnh đoạn này** dùng 9Router, sao lưu kế hoạch vào thư mục `versions/pre-7.1-…` trong chương rồi thay tranh trong đoạn đã chọn, gồm cả tranh đã duyệt. Ảnh gốc vẫn còn trong thư mục tài sản. Các khung có chỉ dẫn thủ công được bảo vệ. **Tiếp tục đoạn đã chọn** chạy những việc còn thiếu và kiểm định lại chuỗi. Thao tác này dừng ở phần ảnh. Muốn dựng đến bản xem thử, dùng nút chạy tự động của chương.

Điểm 0–10 được tính cho từng nhóm có hành động, có một khung chồng giữa hai nhóm để kiểm tra mối nối. Trọng số gồm nhận diện 20%, diễn biến 20%, lực 15%, vật lý 15%, đa dạng 10%, góc máy 10% và hiệu ứng 10%. Dưới 6,5 cần chỉ rõ bằng chứng và khung cần sửa. Mọi lỗi nội dung quan trọng vẫn được xử lý độc lập với điểm. Kiểm định đoạn không thay thế kiểm định cả chương trước khi dựng.

Nhịp mặc định hướng tới khoảng 2,5–3,5 giây cho một tranh hành động. Khi chia nhỏ một nhịp, Studio giữ tối thiểu 2 giây ước tính cho mỗi phần và không chia câu quá ngắn. Khi dựng, Studio căn lại các điểm cắt theo giọng thật, tính cả khoảng nghỉ cuối câu. Nếu câu ngắn hơn dự kiến và không đủ 2 giây mỗi khung, các ảnh chia đều thời gian còn lại trong câu. Lời và phụ đề không bị kéo dài.

### Combat Director 7.2

Sau khi duyệt kịch bản, vào **Flow 3 → Storyboard → Thiết lập chương** hoặc **Chuẩn bị tạo hình → Combat Director**. Chọn mức sáng tạo, độ hoành tráng, cường độ hiệu ứng trong tranh và giới hạn cấp độ. Mặc định Studio tự nhận diện nơi diễn ra giao đấu hoặc thi triển năng lực. Có thể chỉ định thêm mã cảnh cần nhấn mạnh. Mỗi cấu hình đi với bản kịch bản đã duyệt của riêng chương đó. Lưu không gọi 9Router và không vẽ lại ảnh. Khi kịch bản thay đổi, Studio dùng lại giá trị mặc định.

**Chạy tự động đến bản xem thử** lập kế hoạch ở bước phân cảnh qua 9Router. Với storyboard đã có, **Tiếp tục** giữ nguyên công việc đã làm. Muốn áp dụng thiết lập mới cho một phần của chương, chọn **Dàn lại một đoạn**. Bản sao của đoạn được lưu trong thư mục `versions/pre-7.2-…`. Chế độ ngoại tuyến không chạy Combat Director. Tắt biên đạo chỉ giữ bước phân cảnh theo nhịp và môi trường như v7.1.

Trong **World Bible → Năng lực nhân vật**, hồ sơ ghi phong cách, màu sắc, trạng thái và giới hạn theo thời kỳ. Mỗi kỹ năng có nguồn đối chiếu. Gợi ý của AI và sách nền chỉ để tham khảo. Muốn xác nhận, vào **Thêm thiết lập tác giả**, chọn **Năng lực**, dùng tên nhân vật làm chủ thể và đặt mốc hiệu lực, hé lộ, kết thúc. Chế độ **Bám sát lời** chỉ cho dùng kỹ năng có dẫn chứng trong chính nhịp ấy. **Mở rộng hợp lý** và **Điện ảnh** cho phép thể hiện năng lực đã có căn cứ với bố cục và hiệu ứng đa dạng hơn trong giới hạn của truyện.

Mỗi lần phân cảnh có thêm một lượt lập kế hoạch, có thể thêm một lượt sửa khi sai dữ liệu. Từng trận được kiểm định riêng theo thứ tự khung, bên cạnh kiểm định mạch truyện. Các lượt này dùng 9Router và tận dụng bộ nhớ đệm. Điểm nhân vật, diễn biến, bản sắc, sức mạnh, hiệu ứng mỗi mục chiếm 15%, đa dạng và môi trường mỗi mục 10%, nhịp và cao trào 5%. Tổng dưới 6,5/10 hoặc một trong bốn mục bản sắc, đa dạng, hiệu ứng, nhịp đạt từ 4 trở xuống cần chỉ ra khung yếu và bằng chứng để Director sửa. Kiểm định kỹ thuật và lỗi nội dung vẫn áp dụng.

### World Bible

Mở **World Bible** cạnh ba tab Flow. Chọn loại truyện, tác phẩm nền, mức kế thừa và chế độ đọc. Có thể gắn EPUB, tra cứu theo tên hoặc từ khóa, xem câu dẫn và khóa thiết lập của tác giả theo mốc có hiệu lực và chương hé lộ. Xem [cách lưu và dùng bộ nhớ](docs/world-bible.md).

### Chạy Flow 3 trong v8

Lần chạy tự động đầu với storyboard v6 sẽ đối chiếu phần hình đã duyệt qua 9Router. Studio lưu bố cục cũ, giữ mẫu và âm thanh còn phù hợp, rồi thay khung có lỗi. Mục **Đối chiếu v7** ghi lý do từng thay đổi và các khung có chỉ dẫn thủ công được giữ lại. Với storyboard mới, Director lập hồ sơ theo thời kỳ trước khi phân cảnh.

Sau khi duyệt kịch bản ở Flow 2, vào **Flow 3 → Chạy đến Đọc truyện**. Studio dùng 9Router để tạo và kiểm tra từng ảnh, sau đó khóa khung đạt. Tại **Đọc truyện**, bạn có thể thay, chèn, xóa và hoàn tác ảnh. Bấm **Tiếp tục** để tạo giọng và dựng MP4. Nếu muốn chạy liền mạch, chọn **Đến bản xem thử** từ đầu. Bạn duyệt video cuối. Xem [hướng dẫn Flow 3](docs/web-studio.md#flow-3-trong-studio-v8).

Chọn **Tạm dừng** để Studio lưu kết quả các yêu cầu đang chạy. Bấm **Tiếp tục** để xử lý phần còn thiếu. Khi có lỗi cần quyết định, mở mã ảnh trên thanh tiến độ. Với khung truyện, có thể **Chỉnh storyboard và phụ kiện → Lưu và tiếp tục tự động**. Bấm **Director đã sửa … ảnh** để đối chiếu lý do, chỉ dẫn và ảnh trước, sau mỗi lần thay đổi.

### Chạy riêng phần hình ảnh

1. Bấm **Chuẩn bị tạo hình**. Khi 9Router đang bật, Studio đọc toàn chương để lập danh sách vai, thời kỳ, vị trí và trạng thái đạo cụ. Từng đoạn lời đọc được chia theo thời lượng WAV nếu đã có, hoặc theo số từ khi chưa có tiếng. Ở mục **Storyboard**, xem lời của từng khung, diễn biến, vai ngoài khung và kết quả kiểm định. Chế độ **Ngoại tuyến** giữ một khung mỗi cảnh.
2. Vào **Khung và kiểm định → Chỉ chạy phần hình ảnh → Chạy tất cả ảnh chương**. Studio xử lý tuần tự. Mẫu theo thời kỳ đợi mẫu gốc. Từng khung đợi các mẫu, nền và mốc cần thiết trước khi tạo. Nếu 9Router báo lỗi kết nối trong lúc tạo, kiểm tra lịch sử trước khi khởi động lại để tránh tính phí trùng.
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
