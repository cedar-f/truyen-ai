# Style LoRA và cấu hình dựng ảnh Qwen

## Dùng trong Studio

1. Mở **Style LoRA** ở phần dự án. Nhập tệp `.safetensors`, chọn model đã dùng để train và điền từ khóa kích hoạt nếu có. Bật chia sẻ để bộ khác gắn lại cùng tệp trên host. Kết quả duyệt được lưu riêng theo bộ.
2. Chọn một chế độ thử. Với Edit-2511, mở chương có khung đã duyệt. Bài thử đa tham chiếu dùng ảnh nguồn của khung đó. Bài thử sửa vùng dùng ảnh khung và vùng tọa độ 0–1000 theo thứ tự trái, trên, phải, dưới.
3. Nhấn **Thuê máy và thử ảnh**. Studio giữ cùng model, prompt, seed, ảnh tham chiếu và thông số trong mỗi bài thử. Các ảnh dùng chung một phiên Vast.ai và được tải về host. Mức 0.0 chạy với adapter tắt. Phiên thử tự thu hồi khi xong.
4. So nét tranh, độ giống nhân vật, vật mốc và mép ghép. Chọn một kết quả để bật mức tương ứng. Khi gắn cho bộ khác, duyệt ảnh thử của bộ đó. Mức 0.0 có thể được chọn nếu ảnh đối chứng hợp hơn.
5. Trong **Cấu hình ảnh**, chọn **Qwen 2512 tạo mới + Edit-2511 FP8** và lưu mức giá, phút thuê cùng lựa chọn máy. Cấu hình này chuẩn bị hai checkpoint trên một phiên chung cho chương. Dung lượng tải trọng số khoảng 51 GB khi cache trống.

| Chế độ | Mức thử |
| --- | --- |
| Qwen-Image-2512 tạo mới | 0.0, 0.60, 0.85 |
| Edit-2511 đa tham chiếu | 0.0, 0.50 |
| Edit-2511 sửa vùng | 0.0, 0.40 |

Mỗi kết quả duyệt gắn với mã băm checkpoint và mã lượt thử. Một mức đạt trong đa tham chiếu chỉ áp dụng cho đa tham chiếu. Khi muốn áp dụng LoRA vào một khung đã hoàn thành, mở khung đó và chọn tạo lại.

## Chọn model và bố trí ảnh tham chiếu

- Qwen-Image-2512 dùng graph tạo mới với CLIP `qwen_image`, latent 1664 × 928, AuraFlow shift 3.1, 28 bước, CFG 4.0 và Euler / simple. Bản FP8 scaled tương thích ComfyUI được ghim theo revision và SHA-256. [Checkpoint 2512](https://huggingface.co/ingtellect/qwen-image-2512-fp8-scaled-comfyui)
- Edit-2511 nhận ảnh tham chiếu và xử lý sửa vùng. Mở **Storyboard và khung nguồn** để chọn giữ góc nền hoặc đổi góc theo bản phác, và đánh dấu bản phác bắt buộc khi cần. Depth và OpenPose dùng làm gợi ý storyboard trong đợt này.
- Khi giữ góc, nền được xếp vào Picture 1. Khi đổi góc, bản phác đi trước và nền hướng dẫn vật liệu, vật mốc và ánh sáng. Nếu cảnh tĩnh có nền, phác và hai mẫu nhân vật, Studio đưa nền cùng hai mẫu vào ba cổng. Ca phức tạp giữ nền, phác và mẫu chính ở lượt dựng. QA kiểm riêng người còn lại. Studio tự sửa vùng khi nhận diện được đúng người và vùng mặt.
- Prompt thực thi gắn nhãn Picture theo thứ tự ảnh đã chốt. Có thể đặt Negative prompt và danh sách từ cấm theo bộ trong **Thuật ngữ và phát âm**. Khung có chữ xuất hiện trong cảnh dùng ô chữ riêng.
- Chế độ đã duyệt Style LoRA sử dụng tệp đúng SHA-256, với Character LoRA theo mẫu nhân vật đúng phiên bản khi luồng hiện hành hỗ trợ. Studio lưu tên model, chế độ, vai trò ảnh và adapter đã dùng cùng kết quả khung.

## Mốc thử cho giai đoạn train

25–40 ảnh sạch, đa dạng chủ thể là mốc bắt đầu để thử Style LoRA. Caption mô tả nội dung và bố cục ảnh, kèm trigger nhất quán. Đo một lượt 100 bước để biết VRAM đỉnh và thời gian mỗi bước trên đúng GPU. Trước khi chốt lượt dài cần kiểm tra luồng lưu checkpoint trung gian và tải dần về host.
