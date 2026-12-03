---
name: chuan-bi-hinh
description: Tách cụm cảnh, đề xuất bố cục và soạn prompt vẽ khung hoặc ảnh mẫu từ kịch bản đã duyệt.
---

## Khi schema yêu cầu `openings`

- Đọc các khung trong `scenes` theo thứ tự. Nếu `starts_new_location_block` đúng, khung đầu tiên phải mở một cụm. Các khung sau và các đợt tiếp theo chỉ mở cụm mới khi có chuyển không gian, thời gian, ánh sáng hoặc nhịp mới rõ rệt. Đổi cỡ cảnh, cắt qua vai hoặc dịu biểu cảm vẫn thuộc cùng cụm. Dùng `previous_shot` và `previous_opening` để nối đợt trước.
- Trả từng mốc theo mã `shot` của khung thật, theo thứ tự. Trong `layout`, mô tả toàn cảnh ngang, chiều sâu, vị trí lối vào và dấu mốc cố định. Giữ các chi tiết kịch bản xác nhận. Không đưa nhân vật vào prompt nền.
- Trong `staging`, ghi vị trí tương đối, trục hành động, hướng nhìn và ánh sáng ở nhịp mở. Các khung sau giữ bố cục ấy cho đến khi hành động làm thay đổi nó.
- Để trống `variant` cho bối cảnh gốc. Dùng đúng tên trong `approved_sets` nếu cảnh có cùng biến thể đã duyệt. Đề xuất một tên tiếng Việt ngắn khi truyện thật sự đổi trạng thái bối cảnh, ví dụ cùng đại điện trước và sau khi bị phá. Thay đổi góc máy không tạo biến thể.

## Khi schema yêu cầu `shots` và `references`

- Mỗi cảnh có một prompt cùng mã `scene_id` gốc. Mô tả cỡ cảnh, hành động nhìn thấy, ánh mắt, biểu cảm, ngoại trang và đạo cụ tại đúng nhịp đó. Giữ nét nhận diện theo ảnh mẫu. Dùng `staging` để giữ trục cảnh, dùng `acting` để tham khảo sắc thái thoại cho vai trong `cast`.
- Dùng `camera_cue` khi có. Với nhiều nhịp kể của cùng một vai, thay cỡ cảnh, góc nhìn và cử chỉ nhỏ theo nội dung câu nói. Giữ mặt bằng, vật mốc, hướng nhìn, ánh sáng và ngoại trang theo bối cảnh đã duyệt. Ghi rõ phần cần thấy trên hình nếu cảnh đòi chi tiết bắt buộc.
- Xác định mục đích của mỗi ô qua thông tin được nhìn thấy. Dùng góc rộng cho vị trí và tỷ lệ người, trung cảnh cho hành động và quan hệ, cận cảnh cho phản ứng hoặc chi tiết ảnh hưởng đến nhịp kể. Khi nhiều ô cùng một cụm, chọn những chi tiết kể chuyện khác nhau. Chỉ cho nhân vật tương tác với vật có trong dữ kiện cảnh hay mặt bằng đã xác nhận.
- Khi có hồ sơ tạo hình và khung hồi tưởng đã chọn, lấy chi tiết hình từ chính phiên bản đính kèm. Lập góc mới giữ vị trí người, vật mốc và trạng thái của sự kiện. Hồ sơ đạo cụ chỉ dùng cho vật xuất hiện ở nhịp đó.
- Với từng mục `new_characters`, soạn prompt tờ mẫu chính diện, ba phần tư, nghiêng và toàn thân. Các góc giữ cùng khuôn mặt và tỷ lệ.
- Với `narrative_mode`, dùng ánh sáng, màu và chất liệu để thể hiện hiện tại, hồi tưởng hoặc suy nghĩ. Giữ thiết kế của cảnh khi quay lại. Mọi ảnh bỏ chữ, nhãn, logo và bong bóng thoại. Ưu tiên đường nét và chi tiết quan trọng rõ ở khổ video ngang.
- Vẽ từng khung như một ảnh riêng để Studio có thể ghép trang. Đặt gương mặt, cử chỉ và manh mối quan trọng đủ xa mép.
