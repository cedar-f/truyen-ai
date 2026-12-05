# Kiểm chứng Style LoRA và duyệt thiết kế hình ảnh trước khi dựng truyện

Áp dụng cho Truyện AI Studio v4, cấu hình **Qwen 2512 tạo mới + Edit-2511 FP8** trên Vast.ai/ComfyUI. Ví dụ dùng Hắc Ám Tây Du. Mỗi dự án có thể thay bộ nhân vật, bối cảnh và Style LoRA, đồng thời dùng cùng quy trình này.

Tài liệu ghi cách Studio đang chạy và tiêu chí duyệt cho lần dùng đầu. Các ca kiểm chứng ở cuối cần có ảnh và log của lần chạy thực tế trước khi đánh dấu đạt.

## 1. Phân vai và đầu ra

| Thành phần | Nhiệm vụ | Đầu ra và phạm vi |
| --- | --- | --- |
| Anima Delta Mix 3.8B 1.1 v5 | Tạo ảnh mẫu phong cách cho tập dữ liệu chưng cất | Ảnh và caption đã chọn trong Train Gallery |
| AI-Toolkit | Huấn luyện Style LoRA trên Qwen-Image-2512 | Adapter `.safetensors`, checkpoint, cấu hình train và báo cáo theo lượt |
| Train Gallery | Kiểm chứng adapter trên Qwen-Image-2512 và Qwen-Image-Edit-2511 | Bản LoRA và strength đã duyệt cho từng mode, dùng được ở nhiều dự án |
| Codex trong Studio | Chuyển thông tin kịch bản thành brief và prompt hình, hỗ trợ kiểm tra ảnh theo cấu hình | Prompt, ghi chú sai khác và đề xuất sửa cho đúng nhân vật, cảnh hoặc khung |
| Qwen-Image-2512 | Tạo ảnh mới từ prompt khi công việc chưa có ảnh tham chiếu | Ảnh mẫu nhân vật, đạo cụ, bối cảnh hoặc khung mới |
| Qwen-Image-Edit-2511 | Dùng ảnh tham chiếu để giữ nhận diện, đổi góc nhìn, tạo biến thể hoặc sửa ảnh | Ảnh biến thể hoặc khung dựa trên những tài sản Studio đã chọn |
| Người duyệt | Chốt lần đầu đối với Style LoRA, mẫu nhân vật chính và Character LoRA | Quyết định có thể đối chiếu với ảnh, cấu hình, phiên bản và lý do |

**Style LoRA** điều chỉnh nét vẽ, bảng màu, ánh sáng và độ tương phản. **Ảnh mẫu** chốt cách nhận ra nhân vật, đạo cụ hoặc địa điểm cụ thể. **Character LoRA** giúp giữ nhận diện của một nhân vật trong dự án, khi vai trò và dữ liệu đã duyệt đủ để train. **Kịch bản và trạng thái nhân vật** quyết định một chi tiết phải xuất hiện ở cảnh nào.

## 2. Train Gallery · Thử adapter trên hai model

### Hai ảnh tham chiếu và preset

Trong **Train Gallery → Chưng cất phong cách → Thử adapter trên hai model**, nhập ảnh theo thứ tự sau.

1. **Ảnh 1 · Nhân vật**. Chọn ảnh có một nhân vật chính, nhìn rõ khuôn mặt và phục trang cần giữ. Có thể dùng ảnh Ngộ Không từ v2 nếu phù hợp với mục tiêu so sánh.
2. **Ảnh 2 · Bối cảnh**. Chọn ảnh thể hiện mặt bằng, góc máy và vật mốc rõ. Tránh nhân vật nổi bật khác nếu cần đo riêng khả năng giữ bối cảnh.
3. Chọn checkpoint để kiểm chứng và chạy. Giữ thứ tự và phiên bản hai ảnh khi đối chiếu các checkpoint. Hai ảnh này thuộc hồ sơ thử của Gallery. Khi làm truyện, lấy tài sản từ hồ sơ và storyboard của dự án.

Có thể dùng hai ảnh khác phong cách để đo khả năng kéo về nét Anima. Ghi nguồn và style của mỗi ảnh để đọc đúng kết quả. Nếu muốn biết yếu tố nào gây lệch, đổi một ảnh mỗi lần ở một lượt so sánh riêng và giữ prompt, checkpoint, seed cùng các tham số còn lại.

**Preset** là cấu hình lưu theo lượt trong `parameters.json`. Phần `verification` có prompt mẫu và ma trận so sánh. Người vận hành chọn ảnh và checkpoint trên màn Thử adapter. Prompt lấy từ cấu hình đã lưu của lượt. Mẫu đang dùng mô tả một chiến binh cầm đèn trên cầu đá của một ngôi chùa đổ nát, có sương và trụ đá gãy. Vì vậy, đèn hoặc chi tiết cầu có thể xuất hiện trong ảnh Edit ngay cả khi ảnh tải lên có nội dung khác.

| Chế độ | Dữ liệu model nhận | Câu hỏi kiểm chứng |
| --- | --- | --- |
| `NEW_2512` | Prompt mẫu, seed và LoRA của biến thể đang thử. | Khi tạo từ chữ, adapter có tái hiện ánh sáng, màu và nét vẽ mục tiêu không? |
| `EDIT_2511` | Hai ảnh đúng thứ tự, prompt mẫu và chỉ dẫn giữ người ở ảnh 1, bối cảnh ở ảnh 2. | Khi áp style, model giữ mặt, phục trang chính, vật mốc và tỷ lệ được đến đâu? |

Để tra **prompt và tham số thực chạy**, mở graph lưu cùng mẫu trong `distillation_report.json`. Trong worker hiện tại, nhánh Edit ghép chỉ dẫn theo vai trò của hai ảnh với `verification.prompt`. Trường `verification.editPrompt` nằm trong preset nhưng chưa được đọc độc lập khi dựng graph. Cấu hình Native thấy trong graph là `1664×928`, `28 steps`, `CFG 3.8`, `euler / simple`, shift `2.5` cho nhánh tạo mới và `3.1` cho Edit. Graph kiểm chứng Edit dùng Lanczos khoảng `1.6 MP` và kiểm tra hai latent VAE theo đúng thứ tự.

### Ma trận và cách đọc

- Mỗi chế độ dùng hai seed `102401` và `204802`. Mỗi seed có ảnh đối chứng strength `0`, không nạp adapter.
- Mỗi checkpoint có các mức `0.5`, `0.8` và `1.0`. Mỗi mức thử cả bật và tắt trigger. Mặc định của lượt Anima này là `hdtd_dark_style`. Một checkpoint cho tổng cộng 28 ảnh ở hai chế độ, gồm bốn ảnh đối chứng chung. Mỗi checkpoint thêm vào bổ sung 24 ảnh.
- So trong cùng **mode + seed**. Bắt đầu từ đối chứng và xếp cạnh các bản có LoRA. Ở cùng strength, đặt cặp bật và tắt trigger cạnh nhau. Mở ảnh toàn kích thước để xem mặt, tay, đường viền và vật mốc. Dùng contact sheet để rà tổng thể.
- Chấm **kỹ thuật** và **hình ảnh** riêng. Log sạch cho biết bài thử không phát hiện lỗi nạp adapter hay lỗi kiểm tra tham chiếu tương ứng. Quyết định dùng trong truyện còn cần ảnh giữ đúng nội dung và đạt nét vẽ mong muốn.
- Với ảnh tham chiếu khác style, có thể thấy style Anima rõ hơn, kết quả pha trộn, hoặc đầu ra giữ phần lớn style gốc. Ghi mức lực style cùng sai khác nhận diện và bối cảnh ở từng mẫu. Strength cao có thể tăng lực đổi nét đồng thời làm đổi mặt hoặc mất vật mốc.

| Tiêu chí | Đạt khi | Dấu hiệu giữ lại để xử lý |
| --- | --- | --- |
| Kỹ thuật | Graph đúng model, LoRA đúng checkpoint, trạng thái kiểm tra sạch. Edit ghi đủ hai vị trí tham chiếu. | Khóa LoRA bị bỏ qua, lỗi kiểm tra shape hoặc thiếu ảnh trong báo cáo |
| Phong cách | Ánh sáng viền, sắc độ tối, bảng màu và nét cọ nhất quán với ảnh chuẩn Anima đã duyệt. | Nét gốc lấn át, ảnh pha style rõ hoặc mất chi tiết vùng tối |
| Nhận diện trên Edit | Mặt, dáng, tỷ lệ và đặc điểm chính đọc được là cùng người. | Đổi chủng loại, khuôn mặt, hình thể hoặc mất dấu hiệu nhận diện |
| Bối cảnh trên Edit | Vật mốc, cấu trúc và tỷ lệ có thể đối chiếu với ảnh 2. Thay đổi chủ ý từ prompt được ghi nhận. | Tự thêm, bỏ hoặc dời vật mốc làm đổi địa điểm hoặc gây sai nối cảnh |
| Độ ổn định | Cấu hình định duyệt đạt các tiêu chí bắt buộc ở cả hai seed. | Một seed đẹp, seed còn lại hỏng mặt, sai bố cục hoặc lỗi giải phẫu đáng kể |

### Duyệt và bàn giao vào dự án

1. Mở **Duyệt Style LoRA**, chọn một checkpoint và strength có kết quả kỹ thuật sạch cho từng chế độ đạt. Chọn mức cho style đủ rõ và giữ được nội dung cần thiết. Có thể để trống một chế độ nếu chưa đạt. Lưu căn cứ cho lựa chọn riêng của từng mode.
2. Màn duyệt hiện lưu **strength theo mode**, kèm checkpoint và lịch sử thử. Trạng thái bật/tắt trigger được lưu ở từng ảnh thử. Khi dựng truyện, Studio ghép trigger khai báo trong adapter vào prompt nếu có. Vì vậy hãy kiểm tra bản **trigger bật** ở strength sẽ dùng. Nếu chỉ bản **trigger tắt** đạt, ghi rõ sai khác này và đối chiếu prompt của một khung pilot trước khi dùng cho cả cụm.
3. Chọn Style LoRA đã duyệt khi tạo hoặc cấu hình phong cách dự án. Kiểm tra model và adapter trên một ảnh mới hoặc một khung Edit thử. Cấu hình tương thích được xét theo mode. Nếu chưa duyệt Edit, xác nhận với pilot chất lượng của nhánh đó trước khi dựng hàng loạt.
4. Giữ `parameters.json`, `run.json`, `verify/<lần>/inputs.json`, `verify_contact_sheet.jpg` và `distillation_report.json` ở thư mục lượt trong kho Studio. Ghi ID lượt, checkpoint, SHA-256, mode, strength, ảnh đối chứng, ảnh được chọn và lý do duyệt vào biên bản. Các ảnh đã tải, dữ liệu train và trọng số LoRA lưu cùng kho Studio.

## 3. Dựng truyện · Tạo và chốt bộ ảnh chuẩn

### 3.1. Chốt brief trước khi vẽ

Từ kịch bản đã duyệt, xác định cho từng nhân vật **đặc điểm nhận diện ổn định**, **trạng thái theo mạch truyện** và **phụ kiện có điều kiện**. Mỗi chi tiết quan trọng cần gắn cảnh nguồn hoặc ghi rõ là quyết định tạo hình. Cảnh hồi tưởng theo thời điểm sự kiện được nhắc lại. Thiếu căn cứ về trạng thái thì ghi cần đối chiếu trước khi cho phụ kiện vào prompt.

| Đối tượng | Thông tin cần chốt | Ảnh mẫu và nơi dùng |
| --- | --- | --- |
| Nhân vật chính | Mặt, dáng, tỷ lệ, chiều cao tương đối, hình thái, khí chất, dấu hiệu nhận diện. Phục trang và đồ đeo theo trạng thái. | 1–2 mẫu chuẩn như cận mặt và toàn thân. Chốt riêng từng đạo cụ quan trọng. Dataset Character LoRA cần thêm ảnh đa góc và biểu cảm đã rà soát. |
| Nhân vật phụ ngắn hạn | Tạo hình đủ phân biệt trong các cảnh xuất hiện, có thể gộp trang phục và đạo cụ ổn định. | 1–2 mẫu gộp nếu cần nối nhiều khung. Dùng tham chiếu khi render. |
| Nhân vật phụ dài hạn | Chốt nhận diện và các mốc hình thái nếu có. | Mẫu gộp trước. Cân nhắc Character LoRA từ dataset đã duyệt khi vai trò và số cảnh cần giữ nhận diện đủ lớn. |
| Quần chúng | Tỷ lệ, trang phục, số nhóm và hành động trong cảnh. | Mô tả trong prompt. |
| Đạo cụ quan trọng | Người sở hữu, người sử dụng theo cảnh, kích thước tương đối, hình dáng, vật liệu, họa tiết và mốc có mặt. | Ảnh riêng để đối chiếu hoặc dùng làm tham chiếu. Xác nhận quyền sở hữu bằng nguồn kể. |
| Bối cảnh | Mặt bằng, vị trí và tỷ lệ của vật mốc, hướng cửa và lối đi, nguồn sáng, trạng thái môi trường. | Một ảnh chuẩn và các biến thể đã duyệt. Góc máy mới có thể thay đổi phần thấy được của cùng mặt bằng. |

### 3.2. Tạo hoặc nhập mẫu và duyệt

1. Trong **Flow 2**, chạy **Chuẩn bị tạo hình** sau khi duyệt kịch bản. Rà prompt và danh sách nhân vật, bối cảnh, đạo cụ đã chuẩn bị. Gắn ảnh nhập vào đúng mục thay vì dùng một ảnh có nhiều tài sản khó phân biệt.
2. Dùng **Tạo mẫu nhân vật** và **Tạo bối cảnh** để tạo ảnh trên Vast.ai, hoặc mở mục ảnh và dùng **Nhập ảnh** để đưa mẫu đã có vào. Ảnh v2 hoặc từ công cụ khác có thể dùng làm điểm xuất phát. Nếu cần chuyển phong cách, thử một bản Edit có LoRA với chỉ dẫn giữ nhận diện và đối chiếu với ảnh gốc.
3. Ở **Duyệt mẫu nhân vật**, đối chiếu ảnh toàn thân và cận mặt với brief. Kiểm mặt, tỷ lệ, khí chất, ngoại trang và đạo cụ. Ở **Dựng bối cảnh**, đối chiếu mặt bằng và vật mốc trước khi chốt nền cùng biến thể. Chỉ bấm **Duyệt ảnh** cho bản đáp ứng điều kiện của mục.
4. Với nhân vật cần train, đưa ảnh đã duyệt vào dataset, bổ sung góc mặt, góc người, ánh sáng và biểu cảm theo phạm vi đã chốt. Kiểm lại ảnh bổ sung trước khi chạy train. Duyệt Character LoRA lần đầu trên ảnh/cảnh giữ riêng ngoài dataset. Một hai ảnh mẫu chỉ là chuẩn nhận diện ban đầu.
5. Trong cấu hình Qwen hai nhánh, Studio lấy tham chiếu từ công việc và trạng thái cảnh. Khung tạo mới không có tham chiếu đi vào `NEW_2512`. Khung có tham chiếu hoặc sửa ảnh thường dùng Edit. Kiểm **Ảnh tham chiếu** và manifest để biết ảnh nào thực sự được chọn, nhất là cảnh có nhiều người và bố cục phức tạp. Bài thử Gallery quy định đúng hai ảnh theo thứ tự, còn nhánh dựng truyện gán vai trò theo nhu cầu của từng khung.

### 3.3. Chọn cách sửa đúng phạm vi

| Tình trạng | Thao tác | Kiểm trước khi duyệt |
| --- | --- | --- |
| Mẫu đúng người, sai một chi tiết | Chỉ định bộ phận cần sửa và phần cần giữ. Nếu có vùng sửa phù hợp, dùng Edit để xử lý vùng đó. Khi Studio có **Prompt sửa đề xuất**, kiểm nội dung rồi dùng **Áp dụng và tạo lại**. | Khuôn mặt, tỷ lệ, quần áo và các phần ngoài vùng sửa giữ đúng. Món đồ mới khớp brief. |
| Mẫu sai thiết kế tổng thể | Giữ lại ảnh làm bằng chứng. Sửa brief hoặc prompt và tạo lại mục ảnh. Nếu vẫn lệch, nhập mẫu gốc phù hợp hoặc thử Edit từ mẫu đó. | Đối chiếu mặt, dáng người và silhouette trước, sau đó đến trang phục, đạo cụ và phong cách. |
| Mẫu gốc đúng, một khung dùng sai | Mở khung để kiểm ảnh được chọn, trạng thái thời gian, quyền sở hữu đạo cụ, prompt đã biên dịch và danh sách LoRA. Sửa đúng mục rồi chạy lại khung liên quan. | Các khung khác giữ nguyên kết quả nếu đầu vào của chúng vẫn hợp lệ. |
| Mẫu gốc được thay bằng phiên bản mới | Duyệt phiên bản thay thế rồi kiểm danh sách khung dùng mẫu cũ. Chạy lại phạm vi bị đánh dấu. Nếu LoRA nhân vật gắn với phiên bản cũ, rà lại tương thích hoặc train bản mới khi cần. | So sánh trước/sau. Xác nhận riêng ảnh hồi tưởng, phiên bản cũ còn dùng hợp lệ và bản dựng thật sự phụ thuộc. |
| Nhận xét lặp lại sau lần sửa | Ghi mã khung, lỗi, nguồn và phiên bản. So bản gần nhất với bản tốt nhất. Nếu lỗi còn nguyên hoặc chạm giới hạn vòng review, dừng tại bước duyệt để quyết định lại phương án. | Tìm được nguyên nhân ở brief, dữ liệu mẫu, hướng dẫn chi tiết, model hoặc quy tắc nối cảnh trước khi chạy tiếp. |

Trong lần duyệt theo điểm của dự án, mặc định **dưới 5 điểm** có thể đi tiếp, **từ 5 điểm trở lên** cần xử lý. Cổng duyệt tay lần đầu áp dụng cho các tài sản chuẩn nêu ở trên. Lỗi như sai người, sai phụ kiện qua mốc truyện hoặc đổi bối cảnh vô cớ cần được ghi cụ thể vào lịch sử, kể cả khi ảnh đẹp.

## 4. Ví dụ áp dụng · Ngộ Không

| Tài sản hoặc trạng thái | Chi tiết cần chốt | Cách kiểm tại khung |
| --- | --- | --- |
| Mẫu nhận diện Ngộ Không | Khuôn mặt, vóc dáng, tỷ lệ cơ thể và khí chất từ mẫu đã duyệt. Có thể đối chiếu bản v2 nếu nhập lại. | Cận mặt và toàn thân nhận ra cùng người. Các góc đứng, nghiêng và kể chuyện giữ cùng nhận diện. |
| Vòng kim cô | Dáng vòng mở với hai đầu cuộn hướng vào trong theo ảnh mẫu người dùng gửi. Tăng độ dày, bề rộng và họa tiết kim loại để có cảm giác chắc và nặng. | Duyệt một mẫu vật riêng. Chỉ cho vòng xuất hiện khi trạng thái của cảnh xác nhận đang đeo. Kiểm tỷ lệ vòng khi lên đầu. |
| Gậy Như Ý / Kim Cô Bổng | Dáng gậy có lực, thân và đầu gậy có tỷ lệ rõ, chất liệu và trọng lượng biểu hiện qua cách cầm. Gán tài sản đúng chủ sở hữu. | Nếu gậy xuất hiện, đối chiếu người đang cầm và hành động theo kịch bản. Một khung sai người cầm thì rà liên kết đạo cụ của khung trước khi thay ảnh mẫu nhân vật. |
| Sân dùng cho cảnh kể chuyện | Chốt mặt bằng và những vật mốc hiện diện sau khi đối chiếu tác phẩm. Tạo các góc máy và tư thế khác nhau từ cùng nền đã duyệt. | So cặp góc liền kề. Nếu một tảng đá xuất hiện, xác định nó đã có trong mặt bằng và chỉ vừa lọt vào góc nhìn, hay ảnh đã tự thêm vật mốc. |
| Hồi tưởng | Gắn cảnh gốc, thời điểm được nhớ lại và phiên bản nhân vật, địa điểm, phụ kiện tương ứng. Ví dụ cảnh bị đè dưới núi dùng lại mặt bằng hoặc khung gốc đã chốt nếu đã có. | Khi đoạn kể nhắc lại chuyện cũ, vị trí nhân vật và dấu mốc địa hình khớp cảnh gốc. Kiểm vòng kim cô theo thời điểm được kể. |

Ảnh tham khảo bên ngoài có thể giúp xác định tỷ lệ, vật liệu hoặc đặc điểm tạo hình. Ghi nguồn và chi tiết đã tham khảo trong brief. Kịch bản vẫn là căn cứ cho sự kiện, quyền sở hữu vật và thời điểm xuất hiện.

## 5. Pilot và mẫu ghi kết quả

Thực hiện theo thứ tự và dừng ở điều kiện chưa đạt. Dùng các trường dưới đây trong biên bản cho mỗi lần thử.

| Ca | Thao tác | Bằng chứng và điều kiện đạt |
| --- | --- | --- |
| VIS-01 · Kiểm ma trận | Thử một checkpoint trên hai model với hai ảnh đã tải. | 28 ảnh có nhãn mode, seed, strength và trigger. Mỗi mode có hai đối chứng. Chỉ Edit gắn hai vai trò ảnh đã chọn. |
| VIS-02 · Thử chuyển style | Chọn ảnh tham chiếu khác style. Đối chiếu bốn ảnh cùng seed gồm đối chứng và một số bản có LoRA. | Có ảnh trước/sau và nhận xét riêng về nét Anima, mặt, tỷ lệ và vật mốc. Bản được chọn đạt với cả hai seed. |
| VIS-03 · Mẫu sai | Dùng một mẫu sai mặt hoặc sai dáng và một mẫu chỉ sai vòng, giáp hoặc gậy. | Trường hợp sai tổng thể có bản tạo lại hoặc mẫu thay thế. Trường hợp lỗi vùng có cặp trước/sau giữ được phần đúng. |
| VIS-04 · Nối cảnh | Vẽ một khung kể chuyện, một khung khác góc cùng bối cảnh và một khung hồi tưởng có ảnh/cảnh gốc để đối chiếu. | Hồ sơ lưu đúng tài sản, trạng thái, prompt và phiên bản dùng. Vật mốc và đặc điểm nhận diện không đổi ngoài thay đổi đã chỉ định. |
| VIS-05 · Sửa có giới hạn | Đổi một mẫu đã duyệt đang dùng trong một số khung. Mở lại các chương liên quan. | Chỉ chạy lại khung và bản dựng thật sự dùng phiên bản vừa đổi. Có thể tra ảnh cũ để so sánh. |
| VIS-06 · Pilot trước khi nhân rộng | Gắn cấu hình LoRA vào dự án, tạo mới một mẫu và render một khung Edit. | Graph/manifest ghi đúng adapter, mode, strength và trigger. Duyệt bằng mắt đạt ở cả tài sản và khung trước khi chạy nhiều chương. |

| Ngày / người duyệt | Lượt Gallery / project / chương / cảnh | Đầu vào và phiên bản | Graph, ảnh trước/sau, log | Quyết định và lý do |
| --- | --- | --- | --- | --- |
| … | … | Checkpoint, SHA-256, mode, seed, strength, trigger, ảnh mẫu, trạng thái | ID ảnh đối chứng, ID ảnh được chọn, đường dẫn báo cáo | Chưa chạy / Đạt / Cần sửa / Cần thêm dữ liệu |

Luồng thao tác đang bàn là **xem kết quả Thử adapter → đối chiếu cùng seed → chốt mode/strength đạt → tạo hoặc nhập mẫu Ngộ Không, vòng và gậy → duyệt bằng mắt → dựng thử các góc cùng bối cảnh → mới chạy hàng loạt**. Mở thêm khung hồi tưởng khi có cảnh nguồn phù hợp.
