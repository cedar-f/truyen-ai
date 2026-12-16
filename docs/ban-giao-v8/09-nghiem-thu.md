# 09 · Kiểm thử và nghiệm thu

## Kết quả có bằng chứng

| Hạng mục | Kết quả tại mốc bàn giao | Giới hạn |
|---|---|---|
| Mã ứng dụng `f1bb2ea` | Trích bằng git archive, chạy từ thư mục sạch Windows ngày 16/12/2026 | Dùng runtime đã có trên máy |
| unittest discovery | 312/312 đạt, 404,134 giây ở lần tuần tự. Không có skipped trong lần đó | Thời gian tham khảo. Các test dùng fixture và mock ở nhiều nhánh |
| Trình duyệt | Playwright 1.65.2 với Edge. Có ca kiểm tra xem dàn ý, nguồn, sửa đổi, escape HTML và thao tác Đọc truyện | Không chứng nhận mọi trình duyệt |
| Chẩn đoán | `doctor` và `voices` trả đúng môi trường và các giọng cục bộ | Chưa chứng minh cài từ đầu trên máy đích |
| API mẫu | Tạo bộ, thêm chương tiếng Việt và GET view trên server tạm bằng ví dụ tài liệu | Không gửi yêu cầu AI thật |
| SQLite | `quick_check` ba cơ sở dữ liệu trả ok khi đọc | Phản ánh thời điểm đọc, không thay thế backup |
| Kiểm tra bản sao | 5 tình huống trên bộ nhỏ. Khớp, chọn nhầm cùng cây, sai byte, lệch revision và thiếu video đều cho kết quả dự kiến | Chưa chuyển kho sản xuất sang máy nhận |
| Dữ liệu thực | Đã có kịch bản qua Flow 2 biên tập, kế hoạch v8 qua Đọc truyện và bản xem thử | Chi tiết nằm ở phiếu riêng. Chủ truyện tự quyết định chất lượng video |

## Tái lập bộ tự động

Đứng ở gốc mã sạch, dùng dữ liệu tách biệt. Tắt các biến môi trường trỏ về dữ liệu sản xuất. Nếu cần chạy test UI, dùng môi trường kiểm thử riêng có Playwright và Edge, kiểm các test không bị bỏ qua. Có thể cài Playwright vào venv thử bằng `.\.runtime\uv.exe pip install --python $Python playwright==1.65.2` sau khi dựng runtime thử. Không tự nâng phụ thuộc vận hành.

```powershell
$Python = (Resolve-Path '.\.runtime\venv\Scripts\python.exe').Path
$env:PYTHONUTF8 = '1'
$env:PYTHONPATH = "$PWD\src;$PWD\tests"
& $Python -B -m unittest discover -s tests -v
if ($LASTEXITCODE -ne 0) { throw 'Kiểm tra tên ca lỗi trong log' }
```

Nếu chạy từ worktree sử dụng chung runtime, đặt `$Python` bằng đường dẫn interpreter đã xác minh. Chạy nhóm hẹp trước rồi cả bộ. Danh sách đầy đủ ở [phụ lục kiểm thử](16-kiem-thu.md).

```powershell
& $Python -B -m unittest -v test_editorial test_world_bible
& $Python -B -m unittest -v test_v8 test_frame_recovery
& $Python -B -m unittest -v test_studio test_workflow
```

Ghi lại số lượng, skipped, lỗi, OS, phiên bản công cụ, commit và giờ chạy. Nếu thiếu Edge, test UI có thể lỗi hoặc bị bỏ qua tùy môi trường. Không ghi “đạt toàn bộ” chỉ dựa trên exit code khi thiếu nhóm quan trọng.

## Bộ dữ liệu thử gợi ý

Bộ tự sáng tác ngắn, có hai người và một địa điểm dễ kiểm tra. Chương 1, Mây ngồi ở bến, nhận khăn xanh từ Lam. Chương 2, Mây nhắc kỷ niệm năm trước ở vườn khi còn chưa nhận khăn, rồi trở lại bến. Một người báo Lam đã đi xa, chưa ai nhìn thấy. Chương 3 trở về bến sau mưa, Mây vẫn giữ khăn. Thêm một thiết lập tác giả có thời điểm hé lộ ở chương 3. Không dùng sách hoặc người thật nếu không cần thiết.

## Kịch bản nghiệm thu trên máy nhận

Cột phí mô tả khả năng phát sinh lượt ngoài. Thao tác gọi AI cần ngân sách và dữ liệu đã được phép. Có thể ký phần offline trước và để trống phần dịch vụ đến khi đủ quyền.

| ID | Thao tác | Tiêu chí đạt | Phí |
|---|---|---|---|
| A01 | Clone đúng ref, chạy doctor, mở UI | Hash có bản vá, đường dẫn đúng, HTTP 200 | Không |
| A02 | Khôi phục thử, so SHA-256 | Đủ tệp, SQLite đọc được, không có lệch chưa giải thích | Không |
| A03 | Nhập văn bản có dấu, đổi chương liên tục | Header, nội dung và kết quả cùng chương, không mất bản nháp | Không |
| A04 | Kiểm tra router và danh sách model | URL đúng, model và effort chọn được, không lộ key | Dịch vụ |
| A05 | Tạo dàn ý và kịch bản mẫu | Đủ đoạn, không gán nhân vật đang kể vào hồi tưởng sai mốc, không ép lời bình | Có |
| A06 | Tạo xung đột có chứng cứ ở bản sao | QA ghi đúng trường, đúng nguồn, không tự duyệt lỗi nghiêm trọng chưa giải quyết | Có |
| A07 | Duyệt tay ở chương thử | Approval manual đúng hash, không mạo nhận AI pass | Không với riêng thao tác duyệt |
| A08 | Kiểm tra World Bible theo chương | Không lộ bí mật sớm, tin báo vẫn reported, thiết lập tác giả còn sau build | Có khi build |
| A09 | Tạo storyboard và hai khung phụ thuộc | Mẫu đúng vai, chốt khung trước rồi mới tới khung sau, đúng cảnh trở về | Có |
| A10 | Dừng sau ảnh đã lưu rồi tiếp tục | Dùng lại ảnh hiện có khi hợp lệ, không vẽ lại ảnh khóa vô cớ | Có thể |
| A11 | Chọn ảnh cũ trên khung đủ điều kiện | Chỉ nhận đúng tệp của khung, mã revision cũ bị từ chối | Không với thao tác chọn |
| A12 | Đến Đọc truyện, thay, chèn, xóa và undo | Không mất hoặc lặp câu, không xóa ảnh duy nhất, undo đúng một bước | Tùy nguồn ảnh |
| A13 | Tạo báo cáo mạch hình tùy chọn | Không tự sửa ảnh. Không bắt buộc báo cáo trước voice | Có |
| A14 | Nghe thử và gán voice theo người | Đúng giọng, xử lý câu dài, phụ đề không lẫn chỉ dẫn phát âm | Local có thể tải model |
| A15 | Dựng, xem và duyệt trên bộ mẫu | Đủ lời, hình, SRT. Candidate tách khỏi published đến khi xác nhận | Cục bộ nếu đủ đầu vào |
| A16 | Mở lại sau restart sạch | Không chạy job trùng, hiển thị đúng bản chốt và bước còn thiếu | Không |
| A17 | Phục hồi bản trước trong thư mục khác | Mở được dữ liệu, đối chiếu hash và các mốc đúng phiên bản | Không |

## Ký nhận

Đánh dấu từng dòng bằng **Đạt**, **Lỗi**, **Chưa thử** hoặc **Không áp dụng**, kèm bằng chứng, người chịu trách nhiệm và hạn xử lý. Không nghiệm thu chuyển máy nếu thiếu dữ liệu chính, bản sao không mở được, bí mật bị đưa sai nơi hoặc chưa nhận diện được bản phát hành. Không ký duyệt nội dung thay chủ truyện. Khi một mục phụ thuộc tài khoản chưa được cấp, nêu rõ phạm vi bàn giao tạm thời và người chốt lại.
