# 10 · Bảo trì và quy trình phát hành

## Quyết định kiến trúc cần bảo toàn

| Quyết định | Lý do | Tác động khi thay |
|---|---|---|
| Dữ liệu ngoài Git, tệp media theo phiên bản | Giữ lịch sử lớn riêng, tránh phát tán nội dung | Mọi thay đổi cần kế hoạch backup và đối chiếu đường dẫn |
| Máy chủ local và Credential Manager | Phù hợp một người dùng Windows | Bản nhiều người dùng cần thiết kế lại xác thực, quyền, bí mật và khóa |
| Kịch bản được duyệt là mốc bàn giao trước khi dựng xong video | Cho phép chuẩn bị nội dung chương sau sớm | Phải theo dõi revision bàn giao và dữ liệu hình đến sau |
| World Bible theo mốc và bằng chứng | Hạn chế lộ nội dung, tránh biến suy đoán thành sự kiện | Kiểm riêng truyện gốc, kế thừa và tiết lộ muộn |
| Dàn ý, biên tập rồi QA | Tách chất lượng câu chuyện khỏi lỗi có chứng cứ | Tăng lượt AI, cần cache, giới hạn và bảo toàn sửa tay |
| Tạo khung tuần tự trong đường Director v8 | Giảm chi phí làm lại khung phụ thuộc khi ảnh gốc sai | Thời gian dài hơn, cần checkpoint và chặn lỗi lặp |
| QA khung và Director nối mạch riêng | Một ảnh riêng có thể đẹp nhưng sai với khung trước | Cần phân biệt lỗi căn cước, hình thể, sự kiện và sở thích dàn cảnh |
| Duyệt tay và nhật ký Đọc truyện | Chủ truyện có quyền chốt và sửa chính xác | Phải ghi nhận quyết định, giữ phủ lời và kiểm timeline |
| Tách bản xem thử và phát hành | Cho phép người phụ trách xem trước | Không tự xác nhận thay người dùng khi job render xong |

## Quy trình thực hiện thay đổi

1. Tái hiện trên mã đúng ref với dữ liệu tối thiểu. Ghi bug bằng kết quả thực và mong đợi. Đo số lượt AI, thời gian chờ, số tệp đổi nếu vấn đề liên quan hiệu năng.
2. Xác định lớp gây lỗi trước khi vá. Sai nguồn cần xử lý ở biên tập hoặc dữ kiện. Sai lựa chọn góc do thiết kế. Prompt bị mất yêu cầu do compiler. Ảnh có sẵn mà vẫn tạo tiếp có thể do revision, trạng thái hoặc mất cache.
3. Tạo branch riêng từ mốc đã xác nhận. Giữ nguyên thư mục dữ liệu dự phòng. Nếu dùng worktree, xác nhận `.git` có thể là con trỏ và runtime dùng chung không kéo theo data.
4. Viết test tái hiện trước. Dùng mock provider và dữ liệu giả. Khi cần dịch vụ thật, đặt phạm vi và mức chi phí trước khi thực hiện. Không để test gọi dịch vụ ngoài theo mặc định.
5. Thay đổi nhỏ theo phạm vi. Kiểm chương cũ, phiên bản đang chạy, tên tệp Unicode, dấu tiếng Việt, nhiều người cùng danh xưng, thư mục có dấu cách và resume sau khi lỗi giữa bước. Không gài mã chương thật vào implementation.
6. Kiểm UI và backend cùng nhau. Khi thêm endpoint, xem Host, Origin, token, loại dữ liệu, kích thước, revision, xử lý busy, hủy, lỗi, logging và chi phí. Khi thêm UI, escape nội dung truyện, giữ lựa chọn và trạng thái chưa lưu.
7. Với prompt mới, lưu ví dụ đầu vào và kỳ vọng, đối chiếu đầu ra có bị cắt, sai vai hoặc thêm điều chưa biết. Kiểm schema, bằng chứng, hạn mức retry, cache và khả năng đọc phiên bản cũ.
8. Chạy nhóm liên quan, bộ đầy đủ và kiểm tra diff. Cập nhật hướng dẫn, bảng API, ghi chú chuyển đổi và release notes. Commit theo thay đổi đã kiểm thử.

## Đặc biệt khi đổi dữ liệu

- Thêm trường mới với giá trị mặc định hoặc lớp đọc tương thích. Tách phiên bản ứng dụng, schema kế hoạch, compiler và flow. Một trường version nội bộ thấp hơn 8 chưa đủ để kết luận chạy nhầm mã.
- Trước khi đổi hash, viết phép thử đọc dữ liệu cũ và thử trên bản sao. Liệt kê ảnh nào có nguy cơ mất hiệu lực. Tránh ép tạo lại toàn chương nếu có thể vận chuyển metadata cũ.
- Khi đổi mẫu, kiểm quan hệ mẫu chính, hình thái, góc nền, ảnh khóa, ảnh ngoại lệ và bản dựng đã giao. Đừng dùng một bản snapshot SQLite để thay toàn bộ thông tin mới hơn.
- Xử lý batch cần khả năng tiếp tục, idempotence ở phần có thể lặp và ghi đúng nguồn phát sinh chi phí. Với phía dịch vụ không cam kết idempotence, không retry mù thao tác tạo ảnh.
- Kiểm luồng từ trạng thái cũ với `scene_upgrade`, `location_upgrade`, `character_upgrade`, `spatial_upgrade`, `world_migration` và `continuity.install`. Xem điều kiện eligible của từng nhánh trước khi lập kế hoạch. Không giả định mọi migration chạy đồng thời hoặc chạy được ngược.

## Phát hành Git

```powershell
git status --short --branch
git fetch origin
git log --oneline origin/studio-v8..HEAD
git rev-list --left-right --count origin/studio-v8...HEAD
git diff --check
git diff --cached --check
git diff --cached --name-status
```

Đầu ra trái/phải là số commit chỉ ở remote và chỉ ở local. Nếu bên trái khác 0, xem các thay đổi và tích hợp trên nhánh phù hợp, kiểm thử lại. Kiểm bí mật, dữ liệu riêng và tệp lớn cả trong lịch sử sắp đẩy. Không push `data`, `outputs`, `.runtime`, tài khoản hay tệp nguồn không được phép. Chỉ push sau khi chủ dự án cho phép và xác định đúng đích.

```powershell
git push origin HEAD:refs/heads/studio-v8
if ($LASTEXITCODE -ne 0) { throw 'Chưa phát hành thành công' }
$Local = git rev-parse HEAD
$Remote = ((git ls-remote origin refs/heads/studio-v8) -split '\s+')[0]
if ($Local -ne $Remote) { throw 'Remote không khớp HEAD' }
```

Ghi cả commit ứng dụng và commit tài liệu cuối vào phiếu bàn giao. Không thay main, không force push, không tự tạo tag phiên bản mới cho bản vá giữ 8.0.0. Trước khi nạp mã mới vào máy đang chạy phải kiểm tra job, dừng an toàn và đối chiếu port. Python nạp module lúc khởi động. Asset JS/CSS có thể đổi trước backend nên tránh triển khai nửa chừng. Cập nhật riêng tài liệu không cần restart.

## Việc cần theo dõi sau bàn giao

- **Tốc độ mở chương lớn.** Đo thời gian trả view, số tệp đọc, payload và DOM trước khi thay đổi cache. Chưa có SLA hoặc cam kết tối ưu.
- **Truy hồi bằng chứng.** Kiểm các trường hợp đánh số sách lệch, tên dịch khác và bí mật lộ trong cùng nhóm. Theo dõi số lần giữ chờ hợp lệ so với cảnh báo giả.
- **Vòng sửa và chi phí.** Ghi số call tạo ảnh, QA và Director theo mỗi khung đạt, thời gian chờ và tỷ lệ chọn tay. Đo riêng cache hit và lỗi bên ngoài.
- **Chất lượng người xem.** Lấy mẫu cảnh hành động, đối thoại, đám đông, chuyển tuyến và cận diện. Đánh giá tính liên tục, giải phẫu, nhịp và khả năng hiểu chuyện. Đạt QA máy không phải cam kết thẩm mỹ.
- **Dung lượng và khôi phục.** Theo dõi assets, renders, phiên bản và cache. Không xóa tài sản chỉ vì không thấy ở chương hiện hành. Một chương khác có thể đang tham chiếu. Tổ chức diễn tập khôi phục theo lịch thống nhất.
