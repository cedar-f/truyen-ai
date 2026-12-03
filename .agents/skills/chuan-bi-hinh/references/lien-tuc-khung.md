# Nối khung và dựng ảnh với ComfyUI

## Chọn ảnh tham chiếu theo vai trò

| Ảnh | Nội dung cần giữ |
| --- | --- |
| Bố cục hành động | Cỡ cảnh, vị trí trái–phải, tỷ lệ, hướng nhìn, tư thế và vị trí tay hay đạo cụ. Dùng khung đã duyệt hoặc bản phác phù hợp với đúng nhịp kịch bản. Khi cắt sang góc mới, chuẩn bị bố cục của góc đó. |
| Nền cụm cảnh | Mặt bằng, mốc nền, vật cố định, bảng màu và hướng sáng. Dùng chung phiên bản đã duyệt trong các khung cùng cụm, kể cả khi một mốc bị khuất vì góc máy. |
| Nhận diện | Một góc mặt và ngoại trang đúng thời điểm cho mỗi vai cần khóa thêm. Cắt tờ nhiều góc trước khi gửi, tránh đưa bệ, nền và đạo cụ trưng bày vào crop nếu chúng không thuộc khung. |

Ghi rõ vai trò và thứ tự ảnh trong prompt. Nếu graph chỉ còn một chỗ cho ảnh nhận diện, ưu tiên khuôn mặt có nguy cơ lệch cao nhất. Đặt nhận diện của các vai còn lại vào ảnh bố cục hoặc chọn một ảnh bố cục đã duyệt đủ vai. Với hồi tưởng, dùng lại đúng cảnh và phiên bản đã xác nhận ở lần xuất hiện gốc.

## Duyệt cặp khung

- Xem hai khung cạnh nhau. Đối chiếu nhận diện, số vai, ngoại trang và đạo cụ, mốc nền và hướng sáng, trục nhìn, hành động và nét ở khổ video.
- Đặt lỗi nhân bản, sai vai, nhảy trục vô cớ, sai cử chỉ hoặc sai điểm tiếp xúc vào danh sách cần sửa. Chuyển từ tư thế này sang tư thế khác cần đọc được bằng hình.
- Với lỗi bố cục, sửa ảnh hướng dẫn, crop hoặc vai trò ảnh trước khi thêm mô tả. Giữ phiên bản đang dùng cho các khung đã đạt và sửa ở khung có lỗi.

## Preset Qwen-Image-Edit-2511 BF16

Preset dùng diffusion model và text encoder BF16, 40 bước, CFG 4, Euler, 1792 × 1008, một bố cục và tối đa hai ảnh bổ sung. Với bố cục đã có chi tiết, denoise khoảng 0,64–0,74 là điểm xuất phát đã thử. Cần duyệt hình để chọn mức phù hợp với khung.

Ba tệp trọng số được nạp theo tên sau. Đặt chúng trong thư mục model tương ứng của ComfyUI. Lượt thử dùng `--highvram --bf16-unet --bf16-text-enc` trên RTX PRO 6000 96 GB, khoảng 56 GiB VRAM ở đỉnh và gần bốn phút mỗi khung. Chọn máy theo VRAM thực tế và dùng chung trọng số giữa các khung trong một lượt GPU. [Model Qwen](https://huggingface.co/Qwen/Qwen-Image-Edit-2511) · [Graph gốc ComfyUI](https://github.com/Comfy-Org/workflow_templates/blob/main/templates/image_qwen_image_edit_2511.json).

| Thư mục model | Tệp |
| --- | --- |
| `diffusion_models` | `qwen_image_edit_2511_bf16.safetensors` |
| `text_encoders` | `qwen_2.5_vl_7b.safetensors` |
| `vae` | `qwen_image_vae.safetensors` |

Từ thư mục dự án, dùng runtime Python của Studio hoặc một Python có sẵn. Sửa prompt theo [mẫu khung](mau-prompt-khung.md) rồi xuất đồ thị API bằng [script của skill](../scripts/xuat_qwen_workflow.py).

```powershell
python .\.agents\skills\chuan-bi-hinh\scripts\xuat_qwen_workflow.py `
  --layout .\bo-cuc.png --reference .\nen-cum.png --reference .\mat-nhan-vat.png `
  --prompt .\prompt-khung.md --out .\khung.workflow.json
```

Tệp workflow gọi tên ảnh trong thư mục input của ComfyUI. Đưa các ảnh vào thư mục đó với các basename khớp, rồi gửi workflow làm trường `prompt` của API `/prompt` trên ComfyUI đã chuẩn bị. Tùy chọn `--denoise` và `--seed` lưu lựa chọn cho lần sau. Lệnh xuất graph có thể chạy trên máy thường và chỉ ghi tệp JSON. [API ComfyUI](https://docs.comfy.org/development/comfyui-server/comms_routes).

Bộ preset này dùng được cho chương và truyện khác khi thay ảnh đầu vào và prompt. Trong Studio, chọn **Vast.ai · ComfyUI** rồi tải các cặp máy và model để dùng Qwen BF16 hoặc FLUX.2 Klein. Dùng lệnh xuất workflow khi muốn cung cấp bố cục và các ảnh đã cắt trực tiếp cho ComfyUI riêng.
