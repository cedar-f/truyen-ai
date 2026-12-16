# 08 · Chẩn đoán và xử lý sự cố

## Trình tự chung

1. Giữ nguyên hiện trường. Ghi thời gian, checkout, mã truyện, chương, node, job, mã khung hoặc dòng, revision và hành động gần nhất. Xác định có người khác đang chạy không. Tránh click lặp.
2. Kiểm tra `active-jobs` và job chi tiết, sau đó xem snapshot chương. So log với `studio/flow-status.json` và `step-runs.json`. Khi job đang chạy, tệp tổng kết có thể còn là lượt cũ.
3. Tách lỗi giao diện, điều kiện bước, dữ liệu, AI, voice và FFmpeg. Không gỡ chốt hoặc xóa cache hàng loạt để thử.
4. Ưu tiên cách phục hồi ít ảnh hưởng. Lỗi dữ liệu cần bản sao. Lỗi sở hữu, nguyên tác hoặc nội dung không rõ chuyển chủ truyện. Lỗi dịch vụ cần đối chiếu chi phí trước khi gửi lại.
5. Xác minh bản cũ còn truy cập được và bước tiếp theo thật sự sẵn sàng. Ghi kết quả cùng yếu tố còn rủi ro.

## Bảng xử lý nhanh

| Biểu hiện | Cần kiểm tra | Cách xử lý và tiêu chí xong |
|---|---|---|
| Không vào được Web | Lệnh có `web`, port, tiến trình lắng nghe, console | Dùng đúng hostname, đúng checkout. Nếu port bận xác định tiến trình trước, không kill theo tên Python. HTTP 200 và đúng danh mục |
| Vào được nhưng không thấy bộ | `doctor` trả data nào, kích thước SQLite, thùng rác | Dừng thao tác ghi. Mở đúng đường dữ liệu đã phục hồi, kiểm tra số bộ và chương |
| Nút bấm không phản hồi sau restart | Token cũ, JS cache, request lỗi, job đang chạy | Lưu bản nháp riêng nếu có. Tải lại trang, chọn lại chương. Không dùng token máy chủ cũ |
| Mở chương chậm hoặc chuyển xong thấy chương cũ | Network view, phiên đang chọn, dung lượng plan và ảnh, tải nền | So mã chương trong view với header. Đợi request, thử trang mới sau khi lưu nháp. Nếu tái hiện, ghi thời gian và đầu vào trên bản sao |
| `403` | Host và Origin khác nhau, thiếu X-Studio-Token | Mở cùng một địa chỉ, lấy phiên mới. Không hạ cơ chế xác thực |
| `400` kèm “vừa thay đổi” | Revision không khớp hoặc bước đã thay đổi | Lấy view và phiên bản mới, so lại thay đổi của người khác rồi áp dụng đúng mục |
| `409`, Access denied, WinError 5/32 | Tệp JSON hoặc media đang mở, thư mục đồng bộ, dung lượng và ACL | Đóng chương trình giữ tệp, chờ tác vụ đang ghi. Dùng thư mục local có quyền. Kiểm byte và kế hoạch trước khi resume |
| `500` | Stderr và traceback theo thời điểm | Lưu bản log đã lược bí mật, thử trên dữ liệu mẫu. Không lặp POST gây phí |
| Lượt AI lâu, log không đổi | Thời điểm bắt đầu, timeout từng lượt, request đang chạy, hàng đợi dịch vụ | So nhật ký call với ID, đọc số lần thử và nguyên nhân. Chờ hoặc yêu cầu dừng đúng loại. Không suy đoán từ đồng hồ UI |
| `401/403` từ router | URL, key, quyền trên model, đường dẫn data mới | Cấu hình lại trên máy đích. Kiểm models, chữ, QA ảnh, ảnh riêng |
| Model không có hoặc sai effort | ID đầy đủ, alias trùng, danh sách mới, cấu hình node | Chọn ID thật và effort được hỗ trợ trên bộ thử. Ghi bản thay đổi |
| Models thành công nhưng agent lỗi | `codex app-server`, quyền thực thi, quyền tạo scratch, Responses | Kiểm app-server hỗ trợ stdio, đường dẫn và tương thích router |
| `429`, timeout hoặc mất kết nối khi tạo ảnh | Quota, log nhà cung cấp, tệp đã ghi, trạng thái job | Chờ theo nhà cung cấp. Không tự lặp POST ngay. Chỉ chạy lại phần thiếu sau khi kiểm tra |
| Gemini đọc lỗi | Antigravity, `agy.exe`, tài khoản và model | Đăng nhập lại, kiểm danh mục. Nếu chuyển bộ đọc, xác nhận chi phí và phạm vi chạy lại |
| World Bible thiếu chương | Chính sách, lớp source/approved, stamp, chỉ mục, mốc reveal, cờ hidden | Chọn đúng chương, tìm theo tên chuẩn. Dựng lại phạm vi cần thiết và so dữ kiện với nguồn |
| EPUB không tìm ra đoạn | Thứ tự spine, số chương trùng, khác bản dịch, thể loại và kế thừa | Kiểm sách có text và đúng tập. Đọc so tay nếu cần. Không dùng ảnh gợi ý để chốt tình tiết |
| Chương trước sửa nhưng chương sau chưa đổi | Bàn giao được chụp theo revision | So bản gốc và bản hiện hành. Chỉ chạy lại phần cần ảnh hưởng, giữ bản đã phát hành |
| Biên tập không hiện | Đang xem nháp, script cũ, chỉnh tay, hash nguồn đổi | Chọn bản đã lưu. Kiểm `versions/editorial`. Chỉ viết lại nếu chấp nhận thay đổi |
| Kịch bản mãi chờ duyệt | `issues`, `manual_reason`, `qa.hold`, bản sửa không cải thiện | So bằng chứng rồi xử lý tác giả. Duyệt tay chỉ theo quyết định rõ ràng |
| Một ảnh lặp nhiều lần | Mã khung, lịch sử lỗi gốc, mức ảnh hưởng, chỉ dẫn tay, nguồn tham chiếu | So bản tốt nhất. Sửa gốc nếu cần. Có thể chọn khóa phiên bản hợp lệ hoặc đổi bố cục. Kiểm job chuyển sang khung kế |
| Mẫu, nền hoặc ảnh không duyệt được | Tệp có thật, revision, cấp phụ thuộc, ảnh khóa, trạng thái QA và busy | Xử lý mẫu gốc, đúng item. Phân biệt chọn phiên bản khung v8 với duyệt loạt tài sản. Không tự đổi cờ approved |
| Vòng lặp phụ thuộc | ID cạnh previous/return/chapter/set, nguồn có tồn tại, trạng thái đã duyệt | Dừng tại preflight. Xem khung tham chiếu có trỏ về tương lai hay chính nó. Sửa kế hoạch trên bản sao |
| Sai người, sai đồ hoặc biến dạng lọt QA | Kịch bản, cast, lớp hình, form, ảnh đính kèm và đánh giá hình thể | Cô lập nguyên nhân ở dữ kiện, thiết kế hay ảnh. Nếu chỉ một khung đã chốt, thay tại Đọc truyện |
| Dừng ở Đọc truyện | `readerReady`, `stopAtReader`, còn job ảnh hay không | Đây có thể là điểm dừng chủ động. Kiểm tra thứ tự và bấm Tiếp tục đúng lượt |
| Không chèn hoặc xóa được | Lời quá ngắn, điểm cut, hàng xóm cùng cảnh, file variant, plan revision | Chọn điểm tách khác, dùng thay nếu là ảnh duy nhất. Kiểm số từ và toàn bộ câu sau thao tác |
| Đang tạo tiếng mà vẫn thấy rà ảnh | Job khác có kind sequence, log lịch sử, plan cũ hoặc ảnh mất điều kiện | Phân biệt báo cáo tùy chọn với chốt ảnh. So footprint ảnh và job ID. Không bấm chạy toàn chương để thử |
| Voice sai giọng, mất tiếng hoặc thiếu DLL | Gán giọng từng vai, `voices`, model, VC runtime, cache, tệp WAV | Nghe câu mẫu bằng đúng ID. Cài lại đúng nhóm, kiểm âm thanh của dòng bị lỗi trước khi chạy tiếp |
| Dựng dừng hoặc thiếu phụ đề | FFmpeg, ổ trống, quyền ghi, hash âm thanh, ảnh, SRT UTF-8 | Xác nhận đủ tệp và phụ thuộc. Dựng lại candidate trên đúng phiên bản, kiểm cả câu cuối |
| MP4 còn nhưng không thấy trong thư viện | Bản candidate/published, thư mục renders, thùng rác và version | Mở manifest và lịch sử. Khôi phục đúng phiên bản, không đổi tên thủ công |
| Khởi động lại thấy interrupted | Nhật ký cũ ở trạng thái running khi server mở | So artifact thật. Khôi phục theo checkpoint và chỉ tiếp tục một lượt |

## Gói bằng chứng tối thiểu khi báo lỗi

Bàn giao ID và chuỗi thao tác, điều mong đợi và thực tế, ảnh minh họa đã che thông tin riêng, thời gian, số lần xảy ra, thao tác khôi phục, mã HTTP hoặc tên exception, log rút gọn, mã commit, số chương và phiên bản. Đính kèm tối thiểu một đoạn giả lập nếu có thể. Không đưa toàn bộ data, toàn văn bản quyền, nội dung credential, dump biến môi trường hay file cache xác thực lên issue công khai.

**Khi nghi lộ khóa**, dừng gửi yêu cầu, báo quản trị dịch vụ để thu hồi hoặc đổi khóa, rà usage theo thời gian, cập nhật credential đúng máy và kiểm tra lại. Xóa nội dung hiển thị trong một file không làm mất bí mật đã vào lịch sử Git. Tách xử lý sự cố khỏi phát hành và báo chủ dữ liệu nếu có nội dung bị gửi sai đích.
