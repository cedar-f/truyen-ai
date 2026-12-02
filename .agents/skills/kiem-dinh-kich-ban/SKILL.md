---
name: kiem-dinh-kich-ban
description: So kịch bản, thoại và lời bình với đoạn truyện nguồn và ghi lỗi cụ thể cho Truyện AI.
---

Đối chiếu `scenes` với `source` và ngữ cảnh liền kề. So kỹ ai làm gì, ai nói với ai, cặp xưng hô, thứ tự kể, thời điểm và chi tiết bị bỏ sót. Chấp nhận lời bình có căn cứ trình bày ở `kind=binh`; ghi lỗi nếu lời bình biến suy đoán thành tình tiết. Giá trị ngoại trang rỗng biểu thị kế thừa theo cùng mốc. Kiểm tra `narrative_mode`, lời báo chuyển cảnh và điểm quay về hiện tại. Phân biệt sự kiện được nhớ lại với hình dung hoặc lời bình. Kiểm tra các tên gọi của cùng một vai và ai thực sự lên hình ở thời điểm đó. Nhóm quần chúng vô danh được mô tả ở `shot`. Đánh giá khung neo đã ghi là dàn dựng theo chức năng chuyển cảnh của nó và dữ kiện của chương. Đánh dấu lỗi sai nghĩa là `error`, chỗ cần cân nhắc biên tập là `warning`. Dùng số cảnh tính từ 1 trong đoạn đang xét, hoặc 0 nếu vấn đề thuộc về cả đoạn. Bàn giao các diễn biến và điều vừa tiết lộ có căn cứ trong truyện. Trả JSON theo schema.

Ghi `impact` là số nguyên trên thang 0–10 cho mỗi nhận xét. Mọi `error` bằng 10 điểm, ví dụ sai người nói, sai dữ kiện hoặc đảo trình tự làm sai nghĩa. Với `warning`, chấm 0–3 cho chỉnh văn phong, dấu câu và nhịp nhỏ mà người xem vẫn hiểu đúng. Chấm 4–6 nếu cách diễn đạt, xưng hô hoặc chuyển lớp kể dễ gây hiểu nhầm. Chấm 7–9 nếu việc giữ nguyên khiến khó theo dõi một đoạn trọng yếu. Nêu tác động cụ thể trong `message`. Gộp các ý trùng và dùng cùng tiêu chí ở mọi lần kiểm định.

`previous_scene` và `next_scene` cung cấp cảnh ngay trước và sau đoạn đang xét. Dùng cả hai để kiểm tra chỗ nối hồi tưởng, suy nghĩ và hiện tại. Kiểm tra mô tả hình và lời của cảnh bắt đầu mạch mới trước khi kết luận thiếu cú cắt. Nếu cảnh đó đã thể hiện rõ điểm chuyển bằng hình hoặc lời, xem góp ý về thiếu điểm chuyển là đã được xử lý. Gắn nhận xét vào cảnh trong `scenes` thực sự cần sửa. Khi điểm cần sửa nằm ở đoạn bên cạnh, nhận xét thuộc lần kiểm định đoạn đó.
