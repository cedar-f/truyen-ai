# Ghi chú phát hành Truyện AI Studio v8.0.0

**Ngày đối chiếu 16/12/2026 · Nhánh Git `studio-v8` · Mã ứng dụng `f1bb2ea96a465f63599d219a0a9eb45d62e0984d`**

Đợt bàn giao này giữ số phiên bản **8.0.0**. Bảy commit ứng dụng sau `fb72e50` bổ sung các bản vá hình, duyệt tay, bước giọng và biên tập kịch bản. Tài liệu nằm ở commit kế tiếp. Dùng mã Git để xác nhận phạm vi đã nhận. Các mốc bên dưới là commit, chưa có tag phát hành tương ứng tại lần đối chiếu.

- [Bắt đầu bàn giao](docs/ban-giao-v8/README.md) · [Cài trên máy mới](docs/ban-giao-v8/01-cai-dat.md) · [Các bước vận hành](docs/ban-giao-v8/02-van-hanh.md)
- [Phục hồi dữ liệu](docs/ban-giao-v8/06-du-lieu-va-khoi-phuc.md) · [Nghiệm thu](docs/ban-giao-v8/09-nghiem-thu.md) · [Phiếu chuyển ca](docs/ban-giao-v8/11-giao-ca.md)

## Quyết định cần biết trước khi nâng cấp

| Đang ở đâu | Cách tiếp nhận | Việc cần kiểm tra |
|---|---|---|
| Chưa cài Studio | Clone đúng nhánh, cài theo khóa phụ thuộc, kiểm tra trên bộ mẫu | Python, giọng, dịch vụ AI, thư mục ghi, quyền với tài sản |
| v7.8 hoặc kế hoạch cũ | Giữ nguyên bản đang dùng, sao lưu cả cây dữ liệu đã dừng ghi. Chạy thử trên bản sao độc lập | Thứ tự sản xuất, khóa ảnh, mốc liên tục, ảnh cũ, voice và bản dựng gần nhất |
| v8 tại `fb72e50` | Nhận bảy bản vá ở bảng bên dưới. Mở lại Studio sau khi dừng an toàn nếu đổi mã ứng dụng | Duyệt tay bản hiện tại, báo cáo toàn chương, Đọc truyện, đối chiếu nguồn trong Biên kịch |
| v8 tại `f1bb2ea` | Nhận bộ tài liệu và công cụ kiểm tra bản sao | Không cần khởi động lại nếu chỉ thay tài liệu |
| Đang chạy tác vụ hoặc đã phát hành | Ghi lại checkpoint, phiên bản ảnh, trạng thái duyệt và đường dẫn video. Chờ đến điểm dừng an toàn trước khi đổi mã | Không thay trực tiếp dữ liệu đang ghi. Không tạo lại nội dung đã giao chỉ để đồng bộ số phiên bản |

## Điểm mới từ v7.8 đến v8

### Dựng hình, phụ thuộc và can thiệp của người xem

- Lập chỉ mục lịch sử hình, xác định liên hệ giữa các khung, điểm quay lại bối cảnh cũ và mốc từ chương trước. Quan hệ có thể cách nhiều cảnh hoặc chương. Hồi tưởng và đổi thời kỳ cần đúng mốc, tránh kéo trạng thái ở hiện tại vào quá khứ.
- Khi đi theo Director v8, Studio chọn mục theo thứ tự phụ thuộc. Với một khung, Studio tạo hoặc dùng lại ảnh đang chờ, kiểm định ảnh, kiểm tra mạch qua Director rồi chốt trước khi đi tiếp. Các lệnh độc lập và kế hoạch kế thừa có thể vận hành khác. Kiểm tra kế hoạch thực tế trước khi ước lượng thời gian.
- Ghi lịch sử ảnh, tách lỗi quan trọng và khác biệt dàn cảnh nhỏ. Xử lý các lần sửa lặp, đám đông, tách mẫu phong cách khỏi nhận diện. Khi không tự xử lý tiếp được, xem lý do dừng và các bản đã lưu trước khi gửi lượt mới.
- **Duyệt tay** chốt đúng ảnh đang hiển thị khi đủ điều kiện, bỏ qua kiểm định AI cho lựa chọn đó. Kiểm tra phiên bản, tệp và phụ thuộc vẫn còn hiệu lực. Người duyệt chịu trách nhiệm xem lại chi tiết hình, nhận diện, bố cục và mạch truyện.
- Tách báo cáo liên tục cuối chương thành lựa chọn riêng. Đến bước giọng không tự chạy lại lượt kiểm định toàn chương để cho phép tạo giọng. Nếu đầu vào chưa đầy đủ, xem trạng thái phần thiếu trước khi tiếp tục.

### Đọc truyện và dựng phim

- Mặc định dừng tại **Đọc truyện** để người xem kiểm tra hình theo thứ tự phim và lời đi kèm. Có thể chọn chạy tới bản xem thử. Người vận hành cần phân biệt tạo bản xem thử với xác nhận phát hành.
- Có thể dùng phiên bản ảnh đã lưu, ảnh nhập hoặc đề xuất AI, biên tập bằng thay, chèn, xóa và hoàn tác. Chèn cần đủ lời để chia. Xóa cần ảnh nhận lời hợp lệ cùng cảnh. Chốt thay đổi rồi kiểm tra cả hai bên điểm nối.
- Thời lượng theo lời và âm thanh. Đoạn chia giữa câu ước lượng theo từ. Nghe lại điểm chia ngắn và cuối video. Nội dung thay đổi sau lần dựng trước có thể yêu cầu tạo lại phần bị ảnh hưởng.

### Kịch bản và căn cứ trong World Bible

- Ở đường Biên kịch qua 9Router, lập dàn ý toàn chương trước khi viết theo đoạn, sau đó biên tập tổng thể trước QA. Xem **Flow 2 → Biên kịch → Dàn ý và biên tập** trên bản có dữ liệu tương ứng. Lời bình tùy chọn. Đoạn khóa tay và điều kiện khớp bản nháp bảo vệ sửa tay.
- Giữ thay đổi có căn cứ về ngoại hình và vật mang theo qua cả các đoạn cách nhau. Cho phép người nói ở ngoài hình trong hồi tưởng. Phân biệt sự kiện xác nhận, lời thuật lại, suy nghĩ và điều chưa hé lộ để giảm truyền sai sang chương sau.
- Bổ sung trích đoạn sách có liên quan trong phạm vi chương vào ngữ cảnh viết và kiểm định khi đủ điều kiện. Dữ kiện nhập từ sách phụ thuộc cấu hình, độ khớp và phạm vi tiết lộ. Bất đồng trọng yếu có thể yêu cầu chủ truyện quyết định.
- Kịch bản cũ đã duyệt vẫn dùng được. Nếu muốn hưởng quy trình mới cho chương cũ, thử lại từ **Biên kịch** trên bản sao, kiểm định và đối chiếu ảnh, lời, voice trước khi thay bản đã duyệt. Cập nhật bộ nhớ không tự chuyển toàn bộ kịch bản cũ sang định dạng biên tập mới.

## Sổ thay đổi theo commit

Năm commit đầu là nền v8. Bảy dòng từ `86866f0` đến `f1bb2ea` là phần ứng dụng bổ sung so với `fb72e50`.

| Commit | Thay đổi | Kiểm tra khi nhận |
|---|---|---|
| `027b764` | Lịch sử hình và quan hệ liên tục qua cảnh và chương | Cảnh trở về sau hồi tưởng lấy đúng nguồn |
| `8d3d73c` | Tạo tuần tự, quyết định Director riêng, checkpoint đọc | Tiếp tục ở ảnh chờ và dừng trước voice |
| `e87419d` | Chỉnh sửa có thể hoàn tác, bản đã lưu, đề xuất AI, thời lượng theo voice | Tổng phần lời còn nguyên sau khi chèn và xóa |
| `931cf5e` | Điều khiển Đọc truyện trên web, chế độ dừng và QA hồi tưởng | Đổi chế độ, kiểm tra khung và câu hiện tại |
| `fb72e50` | Hạn chế lặp Director, phục hồi bước kiểm tra trước khi chạy | Dừng có lý do khi không tiến triển |
| `86866f0` | QA khung, đám đông, tham chiếu phong cách, phục hồi qua các vòng | Không bỏ lỗi nhân vật chính, so lịch sử sửa |
| `d548bb5` | Duyệt tay và khóa ảnh đang xem | Đúng phiên bản, không gọi thêm AI khi duyệt |
| `8069b3f` | Báo cáo toàn chương tự chọn, tách khỏi giọng và sửa trình đọc | Tạo giọng không tự khởi chạy báo cáo |
| `b708a88` | Dàn ý và biên tập, kiểm theo nguồn, phân biệt lời thuật | Kiểm dấu nguồn, đoạn khóa và điều kiện dừng |
| `dadbdcf` | Hiển thị dàn ý, quyết định nguồn và lịch sử biên tập | Nội dung hiển thị đúng tiếng Việt, an toàn với ký tự HTML |
| `02ab62d` | Giữ thay đổi ngoại hình và vật mang theo qua đoạn cách xa | Thay đổi còn hiệu lực sau khi chuyển tuyến |
| `f1bb2ea` | Giữ căn cứ sách của đúng chương cho người viết và kiểm định | Có trích dẫn đúng phạm vi, không nhập nhầm chương |

## Tài nguyên, tương thích và giới hạn

- **Chi phí** tăng theo số lượt thực, model, ảnh và lần thử lại. Đường biên tập mới có thêm hai lượt chính cho cả chương. Mỗi lượt có thể thử lại một lần khi xác thực nội dung thuộc trường hợp hỗ trợ. Cache hợp lệ có thể giảm số lượt. Kiểm Nhật ký token và đối chiếu nhà cung cấp. Không có giá cố định cho một chương.
- **Thời gian** dựng hướng tới giảm làm lại các khung phụ thuộc. Chờ tuần tự có thể kéo dài tổng thời gian. Chưa cam kết thời gian xử lý và tốc độ mở chương lớn.
- **Tương thích** phụ thuộc cả revision nội dung, đường dẫn tài sản và phiên bản kế hoạch. Kiểm tra riêng chương đã xuất, chương dở và chương mới. Không xóa dữ liệu cũ để ép chạy migration. Chưa bảo đảm phiên bản thấp hơn đọc được dữ liệu đã ghi bởi v8.
- **Dịch vụ và dữ liệu riêng** cần bàn giao tách khỏi mã. Nhánh này dùng 9Router cho ảnh. Đọc hiểu, biên kịch, kiểm định và giọng có yêu cầu cấu hình riêng. Không chuyển thông tin đăng nhập trong Git. Không mở web nội bộ ra Internet.
- **Chất lượng** vẫn cần người xem xác nhận. QA máy có thể bỏ sót biến dạng, mất liên kết, thay đổi trang phục, nguồn sách lệch hoặc nhịp đọc không tự nhiên. Kiểm duyệt kỹ phần được duyệt tay.

## Kiểm chứng và quay lui

Đã chạy `python -B -m unittest discover -s tests -v` trong bản trích sạch từ `f1bb2ea` trên Windows với runtime hiện có. **312/312 đạt trong 404,134 giây**, không bỏ qua bài nào. Đã kiểm tra `doctor`, `voices`, API PowerShell trên máy chủ thử với dữ liệu tạm và các tình huống kiểm tra bản sao nhỏ. Chưa cài mới trên máy người nhận, chưa phục hồi trọn bộ sản xuất sang máy khác và chưa nghiệm thu nội dung thay chủ truyện. Xem [kịch bản kiểm tra thực tế](docs/ban-giao-v8/09-nghiem-thu.md).

Nếu không mở được bản sao, lệch revision, mất liên kết, phát sinh lượt ngoài dự kiến hoặc sai căn cứ nghiêm trọng, dừng ghi. Giữ log đã che bí mật và bản lỗi riêng. Khôi phục **mã trước đó cùng bản dữ liệu trước chuyển đổi** trong thư mục tách biệt. Cấu hình lại dịch vụ. Đối chiếu bản duyệt, assets và video, chạy thử với bộ mẫu rồi mới chuyển lại người vận hành. Không dùng `git reset` để phục hồi dữ liệu ngoài Git.

## Mốc lịch sử để tìm bản cũ

Các đầu nhánh đã đối chiếu tại thời điểm lập hồ sơ. Tên nhánh có thể tiếp tục di chuyển. Cột chức năng chỉ nêu trọng tâm để tìm bản đối chiếu. Xem toàn bộ diff nếu cần khôi phục một hành vi cụ thể.

| Nhánh origin | Mốc | Trọng tâm |
|---|---|---|
| `studio-v2` | `87c2c2d` | Hồ sơ hình, mốc truyện, kiểm tra tham chiếu. Cùng mốc với `main` lúc đối chiếu |
| `studio-v3` | `7e1acf7` | Quy trình hình và điều khiển GPU |
| `studio-v4` | `c1e7bf2` | Tạo hình theo phong cách và quy trình duyệt của hệ cũ |
| `studio-v5` | `06239b3` | Ảnh qua 9Router, runtime dùng chung và giọng cục bộ |
| `studio-v6` | `9c9d66e` | Director, độ phủ hình, tính liên tục, chuyển chương |
| `studio-v7` | `e9f1f52` | World Bible, đối chiếu tài sản và đánh giá theo nội dung |
| `studio-v7.1` | `3596bb5` | Diễn biến môi trường và cảnh hành động |
| `studio-v7.2` | `8af1c0b` | Hồ sơ kỹ năng, quy mô và hệ quả giữa các nhịp |
| `studio-v7.3` | `a8a4aa5` | Biên dịch prompt, thuật ngữ theo truyện |
| `studio-v7.4` | `f660a0b` | Phụ kiện theo thời kỳ và quan hệ mẫu trước ảnh phụ thuộc |
| `studio-v7.5` | `260e87a` | Hồ sơ địa điểm, nguồn và kiểm từng bối cảnh |
| `studio-v7.6` | `d387a58` | Thiết kế nhân vật, quyết định hiển thị trên World Bible và Storyboard |
| `studio-v7.7` | `2e4eb5e` | Không gian, phân khu và góc máy |
| `studio-v7.8` | `5e515c4` | Tỷ lệ, hình thể, chủ thể bị che và bất đồng dàn cảnh |
