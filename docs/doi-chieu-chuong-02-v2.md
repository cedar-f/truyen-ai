# Đối chiếu Chương 2 · Hắc Ám Tây Du

Đối chiếu ngày 03/12/2026 trên Studio v2. Bản gốc đã duyệt có mã `85984e5a9d0e52fb`. Bản xem v2 có mã `09ba93a694b52865`. Cả hai nằm trong **Thư viện video** của Chương 2. Mở tệp `chuong.mp4` và `chuong.srt` ở thư mục bản tương ứng trong `data/stories/hac-am-tay-du/chapters/002/renders/`.

## Phạm vi chạy lại

Studio dựng lại video hoàn chỉnh từ kịch bản và ảnh đã kiểm tra. Giữ 25/28 tệp ảnh khung, tạo mới ảnh cho hai khung và lấy một khung hồi tưởng từ Chương 1. Hai ảnh tạo mới được chọn sau khi xem cùng bản cũ. Lượt tinh chỉnh Hỏa Diễm Sơn chạm hạn mức nên dùng ảnh đã lưu từ lượt trước. Giọng, kịch bản và lời thoại được giữ để đối chiếu phần hình.

Hai MP4 giải mã được các track hình, tiếng và phụ đề bằng FFmpeg. Mỗi bản có 28 cảnh và 108 lượt lời. SRT trùng từng byte. SHA-256 của audio sau khi giải mã cũng trùng. Lượt thoại cuối kết thúc ở 10:42,546. Bản v2 để ở trạng thái **Bản xem**.

## So hình theo mốc

| Mốc | Bản cũ | Bản v2 | Đánh giá |
| --- | --- | --- | --- |
| **01:18 · s004** · Sân đá | Ngộ Không tựa vào một tảng đá nứt lớn nhô ra giữa sân. | Ngộ Không đứng cạnh phần sân trống. Cổng, bậc, lan can và tùng giữ quan hệ như ảnh nền. | Lỗi xuất hiện tảng đá giữa lối đi đã hết. Mép cụm đá sát tùng còn lệch nhẹ so với ảnh nền. |
| **04:07 · s011** · Ngũ Hành Sơn | Góc rộng mới khiến khe đá và vị trí vai Ngộ Không khác khung đã xuất Chương 1. | Dùng đúng ảnh gốc **Chương 1 · s014**, lưu liên kết trong storyboard. | Vị trí dưới khe đá nhất quán với lần xuất hiện trước. Lượt này dùng lại ảnh đã duyệt trực tiếp. |
| **04:59 · s014** · Hỏa Diễm Sơn | Hai vũ khí cầm tay có hình khối và màu tương tự. | Ngộ Không cầm bổng thon có khoen vàng. Ngưu Ma Vương cầm côn dày đầu bẹt và cho thấy vóc dáng lớn hơn trên cùng mặt đất. | Hai nhân vật và đạo cụ dễ đọc hơn. Một đầu côn vẫn khuất một phần sau tay. |

Bố cục v2 nới ô toàn thân ở phần mở đầu. Những cảnh kể liên tiếp vốn đều là cận mặt vẫn cần storyboard mới nếu muốn đổi nhịp và kiểu hành động. Lần đối chiếu này sử dụng mẫu nhân vật đã duyệt và hồ sơ tạo hình có nguồn, chưa thay toàn bộ mẫu của chương.

## Dữ kiện dùng trong hồ sơ tạo hình

- Giữ nhận diện Ngộ Không theo mẫu của bộ. Mô tả bộ phận của Kim Cô Bổng dựa trên nguyên tác. [Tây du ký · hồi 3](https://zh.wikisource.org/wiki/西遊記/第003回).
- Hồ sơ sư phụ và trạng thái dưới núi dùng chi tiết quan hệ thầy trò trong câu chuyện đối chiếu. Tên vai vẫn theo kịch bản của chương. [Tây du ký · hồi 14](https://zh.wikisource.org/wiki/西遊記/第014回).
- Vai mang hình Ngộ Không dựa trên sự giống nhau của hai hình dáng trong hồi thật giả. Danh tính theo mốc tiết lộ của Hắc Ám Tây Du. [Tây du ký · hồi 58](https://zh.wikisource.org/wiki/西遊記/第058回).
- Côn sắt của Ngưu Ma Vương và bổng của Ngộ Không cùng xuất hiện trong hồi giao chiến. Dáng và tỷ lệ giữa hai người là lựa chọn mỹ thuật cho khung. [Tây du ký · hồi 60](https://zh.wikisource.org/wiki/西遊記/第060回).

## Thời gian và token

Hai lượt xử lý ảnh thử nghiệm mất tổng cộng khoảng 9 phút 27 giây, gồm tạo, kiểm tra và một lần báo hạn mức. Studio ghi **470.830 token**, trong đó **271.488 token đầu vào đã cache**. Báo cáo này tính cả ảnh thử đã lưu. Hai khung được tạo mới cho bản xem, một khung dùng lại ảnh nguồn và 25 khung còn lại giữ tệp cũ. Lượt ghép video mất khoảng 1 phút 37 giây và chạy trên máy.

### Đọc hiểu cùng một đoạn ở hai mức

Thử riêng đoạn `d001` bằng GPT-6.2 Sol, dùng cùng văn bản, ngữ cảnh, hướng dẫn và schema. Tính từ lúc gửi lượt đến lúc kết thúc. Đầu ra thử được lưu riêng với kịch bản đang dựng.

| Mức | Thời gian | Token đầu vào | Token đầu ra | Tổng |
| --- | ---: | ---: | ---: | ---: |
| Vừa | 48,7 giây | 19.127 | 2.239 | 21.366 |
| Rất cao | 123,4 giây | 19.127 | 5.989 | 25.116 |

Trong mẫu này, Vừa giảm khoảng **61% thời gian** và **15% tổng token**. Cả hai tách được lời Ngộ Không khỏi lời đáp của sư phụ, giữ danh tính chưa xác định và phân biệt việc đã xảy ra với hiện tại. Rất cao ghi riêng đoạn chuyển sang Như Lai và xác định rõ hơn lúc Ngộ Không tự hỏi mình. Vừa gom các ý vào cùng dòng phân tích người nghe. Nên giữ cấu hình mạnh cho đoạn mở đầu kiểu này và thử thêm các đoạn kể thẳng trước khi đổi cấu hình theo chương.

Phép đo trên dùng một đoạn. Nhật ký cũ có cách cộng token khác ở lượt duyệt ảnh và lưu theo phạm vi công việc khác. Số liệu trên dùng để so lượt thử một đoạn và để xác định công việc nào đã dùng lại trong lần dựng v2. [Cách đọc nhật ký v2](v2.md#nhật-ký-token).
