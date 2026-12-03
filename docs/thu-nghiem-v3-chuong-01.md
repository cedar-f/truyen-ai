# Chạy thử Hắc Ám Tây Du, Chương 1 trên Studio v3

Ngày thử 03/12/2026. Repo chạy từ worktree `studio-v3` tại `C:\Data\truyen-ai-v3`. Hai bộ dữ liệu thử dùng bản sao tách riêng. `thu-chuong-01` chạy lại phần văn bản từ nguồn Chương 1 đã lưu. `thu-chuong-01-anh` dùng kịch bản, mẫu nhân vật và tiếng Chương 1 đã có để thử tạo khung và ráp video trong lúc bản viết mới chờ duyệt.

## Đọc, biên kịch và kiểm định

| Bước | Model và phạm vi | Thời lượng | Token báo về |
| --- | --- | ---: | ---: |
| Đọc hiểu | Gemini Hydrogen Medium qua Antigravity, 7 đoạn trong một lượt | 53,42 giây | 25.222 |
| Biên kịch | GPT-6.2 Sol Medium, 7 đoạn và 26 cảnh | 412,79 giây | 210.744 |
| Kiểm định lần đầu | GPT-6.2 Sol Medium, 7 đoạn | 351,50 giây | 175.686 |

Gemini báo 14.638 token đầu vào, 10.584 token đầu ra và 0 token đọc từ cache. Codex báo lần lượt 56.704 và 20.352 token đầu vào cache cho Biên kịch và Kiểm định. Các cột là số đo provider ghi theo lượt; số đọc cache đã nằm trong token đầu vào.

Kiểm định toàn chương báo 8 lỗi trên thang 10 và 16 góp ý. Studio đã áp dụng lượt sửa hàng loạt rồi lưu tiến độ kiểm định lại. Codex trả thông báo chạm hạn mức ở đoạn `d005` khi đã kiểm tra lại 4/7 đoạn. Bản kịch bản viết mới vẫn ở bước duyệt. Bản xem video dùng lời đọc của kịch bản đã có.

## Tạo ảnh và rà hình

Phép thử tạo 5 ảnh riêng `s003`, `s015`, `s017`, `s018` và `s025` ở 1280 × 720. Tất cả vào đúng công việc của Chương 1. Studio dùng RTX 3090 và FLUX.2 Klein 4B FP8. Máy được thu hồi trước khi chạy 5 lượt kiểm tra thị giác bằng Codex. Thời gian inference cộng dồn 25,26 giây. Tiền thuê máy ước tính của lượt này là 0,0267 USD theo giá 0,2047 USD/giờ, chưa cộng lưu lượng.

Một lần ghép hai ảnh trong lượt thử đầu bị khác kích thước tensor. Studio lùi về batch một, tiếp tục và lưu đủ ảnh. Lượt tải model đầu tiên cũng gặp mất SSH và Studio đã xác nhận hủy máy. Sau đó bước tải được chuyển sang tác vụ nền chạy trên máy thuê và được theo dõi qua SSH. Một lượt tải chậm hơn đã chạm giới hạn 13 phút và máy được thu hồi.

Lượt đo lại ở `data/thu-chuong-01-batch` tạo 6 ảnh ở 1280 × 720 với batch **1 → 1 → 2 → 2** sau khi sửa phần ghép điều kiện FLUX.2. Render riêng ở batch 1 sau khi làm nóng mất 5,97 giây. Hai batch 2 mất 9,98 và 9,62 giây, tương đương 4,90 giây/ảnh trong lần đo này. Thời gian khởi tạo 149,80 giây, inference 30,71 giây và xác nhận hủy trong 6,72 giây. Lượt cuối đo việc lưu ảnh và cho phép duyệt thủ công khi phiên Codex đã chạm hạn mức ở luồng kịch bản.

Tổng tiền thuê ước tính của 5 lượt là **0,1251 USD** trước phí lưu lượng. Vast.ai xác nhận thu hồi cả 5 máy và danh sách API còn 0 máy thử. Nhật ký của mỗi kho nằm tại `_studio/vast/`. Mẫu tài nguyên của lần đo cuối ghi VRAM đỉnh 13.043 MiB và RAM đỉnh 14.260 MiB. Vast.ai trả GPU utilization bằng 0 theo các mẫu mạng của lượt đó dù ComfyUI đã ghi thời gian inference. Mã bàn giao thêm đọc GPU trực tiếp mỗi giây bằng nvidia-smi, đã kiểm thử bộ đọc dữ liệu trên máy phát triển.

Báo cáo Codex đánh dấu sai khác về bố trí và nhận diện ở 5 khung thử đầu. Ví dụ `s017` có thêm góc mặt từ tờ mẫu, `s015` có điểm cần đối chiếu với mẫu ngoại trang. Lượt ghép batch cho `s017` vẫn lặp góc mặt. Prompt bàn giao nêu rõ mỗi nhân vật trong khung xuất hiện một lần và mang cùng nhận diện từ tờ mẫu. Các ảnh thử giữ trạng thái chờ duyệt. Có thể mở từng báo cáo trong **Duyệt khung truyện**.

### Lượt kiểm tra chất lượng Qwen BF16

Qwen-Image-Edit-2511 BF16 chạy 40 bước ở 1792 × 1008 trên RTX PRO 6000 96 GB. Đối chiếu sáu mã khung trùng lượt FLUX. Với S017–S018, đầu vào chỉ có nền trống và hai crop giữ được bảng màu nhưng sai vị trí, sai hướng tay và sinh thêm đài sen. Khi dùng khung v2 làm bố cục hành động, cùng nền và một crop Ngộ Không, hai khung giữ trục trái–phải và chuyển đúng từ tay ngửa sang tay úp lên vai. Mức ổn định của các mốc nền còn phụ thuộc góc nhìn và vật che khuất. Bốn khung còn lại giữ bố cục v2, làm rõ người đứng khuất sau cột, tích trượng, kim cô theo thời điểm và lễ giáp Sa Tăng.

Các khung đạt được dựng từ bố cục sẵn có, nên phép thử đo khả năng hoàn thiện ảnh theo bố cục và nối khung. Mỗi khung ba tham chiếu mất khoảng 235 giây, batch một. GPU trung vị 100% theo mẫu trình điều khiển trong lúc thực thi, đỉnh VRAM khoảng 56 GiB. Vast.ai xác nhận máy đã thu hồi sau khoảng 38 phút 32 giây, với tiền máy ước tính 0,98 USD trước phí lưu lượng. Bản so sánh và nhật ký chi tiết lưu ở kho thử riêng `data/thu-chuong-01-chat-luong`.

Bộ hướng dẫn chung và preset xuất graph dùng lại giữa các chương nằm trong [skill chuẩn bị hình](../.agents/skills/chuan-bi-hinh/references/lien-tuc-khung.md).

## Bản xem có tiếng

Bản xem kỹ thuật dài 1 phút 30 giây, gồm 5 khung thử, 16 lượt lời VieNeu Ngọc Huyền từ bản đã làm và phụ đề có thể bật hoặc tắt. Video đã qua kiểm tra giải mã bằng FFmpeg. Tệp đặt dưới `data/thu-chuong-01-anh/stories/hac-am-tay-du/chapters/001/previews/xem-thu-chuong-01-v3.mp4`. Đây là các đoạn trích để xem chuyển từ đầu ra ComfyUI sang video. Bản dựng đầy đủ theo kịch bản viết mới còn chờ duyệt kịch bản và hình.

Các lệnh dưới đây mở đúng các bộ dữ liệu khi đã có bản sao local và môi trường Python.

```powershell
$env:TRUYEN_AI_PYTHON = 'C:\Data\truyen-ai\.runtime\venv\Scripts\python.exe'
.\scripts\run.ps1 --data .\data\thu-chuong-01 web --port 8767
.\scripts\run.ps1 --data .\data\thu-chuong-01-anh web --port 8768
```

Chạy mỗi lệnh web ở một cửa sổ PowerShell. [Studio phần văn bản](http://127.0.0.1:8767/) · [Studio phần ảnh](http://127.0.0.1:8768/) · [Bản xem MP4 khi Studio phần ảnh mở](http://127.0.0.1:8768/media/stories/hac-am-tay-du/chapters/001/previews/xem-thu-chuong-01-v3.mp4).

## Prompt Chương 2

Đã xuất 44 prompt của Chương 2 ra Markdown ở kho `data/prompt-chuong-02`, trong `stories/hac-am-tay-du/chapters/002/prompts/images/31ed0948958fb499/`. Để xuất tương tự từ dữ liệu đang dùng, chạy `export-prompts hac-am-tay-du 2`. [Quy tắc lưu và chỉnh prompt](v3.md#prompt-theo-chương).

## Kiểm tra bản phát triển

- Bộ kiểm thử tự động gồm 65 ca, bao gồm đọc theo cụm, đối soát đúng máy thuê khi thu hồi, xử lý khi API lỗi, hồi quy các flow v2, tính batch và cách lưu prompt theo bản kịch bản.
- Kiểm thử trình duyệt trên Edge ở desktop và 390 px đã mở được hộp Gemini, thấy phiên Google đã đăng nhập, đổi và lưu provider cùng model Đọc hiểu, chỉnh cấu hình Vast cho bước chưa chạy, đọc Nhật ký GPU và phát MP4.
- Đã khóa và đóng gói được wheel 3.0.0. Mẫu prompt và graph ComfyUI đi cùng gói Python.

[Hướng dẫn bàn giao và khởi chạy v3](v3.md).
