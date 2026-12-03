---
name: chuan-bi-hinh
description: Tách cụm cảnh, dựng bố cục, soạn prompt ảnh và giữ liên tục bối cảnh, nhận diện, động tác từ kịch bản đã duyệt.
---

## Khi schema yêu cầu `openings`

- Đọc các khung trong `scenes` theo thứ tự. Nếu `starts_new_location_block` đúng, khung đầu tiên phải mở một cụm. Các khung sau và các đợt tiếp theo chỉ mở cụm mới khi có chuyển không gian, thời gian, ánh sáng hoặc nhịp mới rõ rệt. Đổi cỡ cảnh, cắt qua vai hoặc dịu biểu cảm vẫn thuộc cùng cụm. Dùng `previous_shot` và `previous_opening` để nối đợt trước.
- Trả từng mốc theo mã `shot` của khung thật, theo thứ tự. Trong `layout`, mô tả toàn cảnh ngang, chiều sâu, vị trí lối vào và dấu mốc cố định. Giữ các chi tiết kịch bản xác nhận. Không đưa nhân vật vào prompt nền.
- Trong `staging`, ghi vị trí trái–phải, tỷ lệ giữa các vai, trục hành động, hướng nhìn, mốc nền và hướng sáng ở nhịp mở. Các khung sau kế thừa dữ kiện đó. Khi đổi góc máy, chỉ ra mốc còn thấy hoặc bị khuất và chuyển động nào làm bố trí thay đổi.
- Để trống `variant` cho bối cảnh gốc. Dùng đúng tên trong `approved_sets` nếu cảnh có cùng biến thể đã duyệt. Đề xuất một tên tiếng Việt ngắn khi truyện thật sự đổi trạng thái bối cảnh, ví dụ cùng đại điện trước và sau khi bị phá. Thay đổi góc máy không tạo biến thể.

## Khi schema yêu cầu `shots` và `references`

- Mỗi cảnh có một prompt cùng mã `scene_id` gốc. Mô tả cỡ cảnh, hành động nhìn thấy, ánh mắt, biểu cảm, ngoại trang và đạo cụ tại đúng nhịp đó. Giữ nét nhận diện theo ảnh mẫu. Dùng `staging` để giữ trục cảnh, dùng `acting` để tham khảo sắc thái thoại cho vai trong `cast`.
- Với khung phụ thuộc vào một cử chỉ, ghi tay của ai, hướng lòng bàn tay, điểm tiếp xúc và phản ứng của vai còn lại. Mô tả cạnh màn hình và vị trí tương đối của hai vai ngay gần câu hành động.
- Dùng `camera_cue` khi có. Với nhiều nhịp kể của cùng một vai, thay cỡ cảnh, góc nhìn và cử chỉ nhỏ theo nội dung câu nói. Giữ mặt bằng, vật mốc, hướng nhìn, ánh sáng và ngoại trang theo bối cảnh đã duyệt. Ghi rõ phần cần thấy trên hình nếu cảnh đòi chi tiết bắt buộc.
- Xác định mục đích của mỗi ô qua thông tin được nhìn thấy. Dùng góc rộng cho vị trí và tỷ lệ người, trung cảnh cho hành động và quan hệ, cận cảnh cho phản ứng hoặc chi tiết ảnh hưởng đến nhịp kể. Khi nhiều ô cùng một cụm, chọn những chi tiết kể chuyện khác nhau. Chỉ cho nhân vật tương tác với vật có trong dữ kiện cảnh hay mặt bằng đã xác nhận.
- Khi có hồ sơ tạo hình và khung hồi tưởng đã chọn, lấy chi tiết hình từ chính phiên bản đính kèm. Lập góc mới giữ vị trí người, vật mốc và trạng thái của sự kiện. Hồ sơ đạo cụ chỉ dùng cho vật xuất hiện ở nhịp đó.
- Với từng mục `new_characters`, soạn prompt tờ mẫu chính diện, ba phần tư, nghiêng và toàn thân. Các góc giữ cùng khuôn mặt và tỷ lệ. Khi chuẩn bị ảnh đưa vào một khung, lấy một góc mẫu đúng vai và đúng ngoại trang. Cắt phần đạo cụ riêng, bệ hoặc mảng nền khỏi ảnh nhận diện nếu chúng thuộc cảnh khác.
- Với `narrative_mode`, dùng ánh sáng, màu và chất liệu để thể hiện hiện tại, hồi tưởng hoặc suy nghĩ. Giữ thiết kế của cảnh khi quay lại. Mọi ảnh bỏ chữ, nhãn, logo và bong bóng thoại. Ưu tiên đường nét và chi tiết quan trọng rõ ở khổ video ngang.
- Vẽ từng khung như một ảnh riêng để Studio có thể ghép trang. Đặt gương mặt, cử chỉ và manh mối quan trọng đủ xa mép.

## Khi dựng hoặc sửa ảnh bằng ComfyUI

- Với profile Edit-2511 FP8 trong Studio v3, giữ mô tả tiếng Việt để duyệt và trả chỉ dẫn thực thi tiếng Anh cùng lượt làm storyboard. Chỉ dẫn EN tập trung vào bố cục, cử chỉ, góc máy, ánh sáng và vật mốc. Studio gắn vai trò Picture theo thứ tự ảnh thực tế và bổ sung phong cách từ hồ sơ bộ.
- Khi nhận xét thuộc một vùng nhỏ, chỉ rõ ô tọa độ trên ảnh cần sửa và nội dung phải giữ. Kiểm lại đường biên sau khi ghép và đối chiếu ảnh trước–sau. Lỗi xuất phát từ mẫu đã duyệt cần kiểm lại tài sản ở đúng bước.

- Ảnh bố cục ghi tư thế, vị trí, tỷ lệ và tương tác. Ảnh nền và ảnh nhận diện có vai trò riêng. Với khung có hành động giữa hai vai, ưu tiên ảnh bố cục đã duyệt hoặc bản phác đã đối chiếu với kịch bản khi có thể chuẩn bị.
- Khi khung lệch trục, sai điểm tiếp xúc hoặc chép dáng từ mẫu nhân vật, sửa tham chiếu chi phối lỗi trước khi chạy lại đúng khung. Đọc [hướng dẫn nối khung và preset Qwen BF16](references/lien-tuc-khung.md) khi cần chuẩn bị đầu vào, xuất graph hoặc duyệt một cặp khung.
