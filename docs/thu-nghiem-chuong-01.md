# Chạy thử Chương 1 — Chuyện xưa

Bản dựng kể Chương 1 *Hắc Ám Tây Du* từ điểm nhìn của Ngộ Không sau khi được phong Đấu Chiến Thắng Phật. Lời kịch bản diễn ý, thêm lời bình về những lựa chọn và điều Ngộ Không tự nhận đã trải qua. [Văn bản dùng trong app](../examples/hac-am-tay-du/chuong-01.txt) · [Chương 1 trên Việt Nam Thư Quán](https://vnthuquan.org/TacPham/hac-am-tay-du-23530/).

Tài liệu này ghi lại lần chạy thử 18 cảnh với nhãn lớp kể. Git có văn bản, kịch bản mẫu, một số ảnh, giọng nghe thử và prompt. Video, bản kiểm định và bộ tệp đã xuất nằm trong thư mục dữ liệu của lần chạy. Có thể dùng đầu vào trong `examples/` để tạo một chương thử mới theo quy trình hiện hành. Hai bản xuất Chương 1 và Chương 2 sau này tắt bong bóng và có mốc nghiệm thu riêng. [Flow 2](../flow-02-tung-chuong.md) · [Hai bản xuất đối chiếu](nghiem-thu.md#hai-bản-xuất-đối-chiếu).

## Bản dựng 18 cảnh

| Hạng mục | Kết quả |
| --- | --- |
| Video | 2 phút 52 giây, 1280 × 720 ở 24 fps. Các tệp `chuong.mp4` và `chuong.srt` nằm dưới `renders/3da0cff317b14c50/` trong dữ liệu lần thử. |
| Lời đọc | 27 lượt giọng Ngọc Huyền của VieNeu với 5 lượt lời bình. [Kịch bản](../examples/hac-am-tay-du/kich-ban-co-loi-binh.json) |
| Hình ảnh | 18 cảnh từ 16 tranh dùng trong bản dựng. Một số cảnh quay về hiện tại lặp đúng khung mái hiên để người xem nhận ra thời điểm. [Ảnh mẫu và prompt ImageGen](../examples/hac-am-tay-du/art/prompts-lop-ke.md) |
| Kiểm định | 0 lỗi và 10 ghi chú biên tập từ Codex trong `review.json`. |
| Bàn giao | `published.json` ghi các nhân vật cùng ảnh mẫu phiên bản 1, ngoại trang và đạo cụ theo mốc, diễn biến và câu hỏi còn mở. |

## Cách nhận ra mạch kể

- **Hiện tại** có năm cảnh dưới mái hiên Linh Sơn. Trời lam xám, mưa và cột gỗ xuất hiện khi trở lại cùng một thời điểm sau lần phong hiệu.
- **Hồi tưởng** có tám cảnh với ánh vàng đất. Ngộ Không nhớ buổi chầu, cảnh dưới núi, đường lấy kinh và cuộc cược. Lời dẫn đặt cuộc cược trước chuyến đi lấy kinh. Cặp tranh cột đá và bàn tay cho thấy điều ông tưởng đã thấy và điều ông kể mình phát hiện.
- **Suy nghĩ** có năm cảnh mực loang. Bầy khỉ ở Hoa Quả Sơn, quan điểm của Ngộ Không, hình dung về đồng đội, Quan Âm và linh hải hiện qua lời ông. Cảnh Đường Tăng niệm chú có hình riêng trước khi chuyển sang hình dung về linh hải.

Mốc xem nhanh gồm **00:07.7** vào điện gặp Như Lai và Kim Thiền Tử, **00:58.5** trở về mái hiên, **01:28.6** đi lấy kinh cùng Đường Tăng, **02:33** vào cảnh niệm chú và **02:37.2** chuyển sang hình dung về linh hải.

## Tạo hình nhân vật

| Hồ sơ | Cách dùng |
| --- | --- |
| [Tôn Ngộ Không](../examples/hac-am-tay-du/art/ngo-khong-model-sheet.png) | Áo quấn than xanh, đai đỏ son. Trán trần ở hiện tại, có vòng khi đi lấy kinh. |
| [Như Lai](../examples/hac-am-tay-du/art/nhu-lai-model-sheet.png) | Mặt và áo vàng hiện rõ trong điện và khi bàn tay lộ ra giữa mây. Bóng trong linh hải minh họa điều Ngộ Không kể. |
| [Đường Tăng](../examples/hac-am-tay-du/art/duong-tang-model-sheet.png) | Một hồ sơ gương mặt. Khi được gọi là Kim Thiền Tử trong điện, ông đầu trần và mặc áo ngà choàng nâu. Khi đi lấy kinh và niệm chú, ông mặc cà sa đỏ vàng và đội mũ hành hương. |
| [Quan Âm, Bát Giới và Sa Tăng](../examples/hac-am-tay-du/art/vai-phu-model-sheet.png) | Ba mẫu được đăng ký riêng để dùng lại theo từng vai. Quan Âm xuất hiện trong suy nghĩ về vòng kim cô. Bát Giới và Sa Tăng có hai chân dung trong đoạn Ngộ Không nhớ đồng đội. |

## Mở bản dựng khi đã có dữ liệu lần thử

Mở **Thư viện** nếu đã khôi phục đúng bản sao. Các lệnh sau dùng dữ liệu mặc định `data/`. Nếu lưu bản sao ở nơi khác, thêm `--data <đường-dẫn>` trước tên lệnh. [Khôi phục dữ liệu](van-hanh.md#sao-lưu-và-khôi-phục-dữ-liệu).

```powershell
.\scripts\run.ps1 web --open
.\scripts\run.ps1 status hac-am-tay-du 1
.\scripts\run.ps1 export-job hac-am-tay-du 1 s002
.\scripts\run.ps1 export-job hac-am-tay-du 1 s016
```

Lần thử dùng ImageGen cho ảnh cảnh trong điện và cảnh niệm chú. Bộ 27 câu xuất cho HN-Ngọc Huyền nằm trong `vbee/` của dữ liệu lần thử. [Hướng dẫn xuất và nhập tệp](huong-dan.md).

Đã giải mã cả video và tiếng, kiểm tra 27 lượt phụ đề, ảnh theo từng cảnh, phiên bản nhận diện và nhãn trên khung video. Bộ kiểm thử có một trường hợp kiểm tra nhãn hồi tưởng sau khi mã hóa H.264. Cách đặt vòng gần tay ở cảnh trong điện và khung Ngộ Không ngồi dưới hiên là lựa chọn dàn dựng.

## Các bản trước

- Bản 12 cảnh có lời bình lưu MP4/SRT tại `renders/a446376d92d60b4c/` và hồ sơ lần xuất tại `versions/v2-co-loi-binh/published.json`.
- Bản thử 6 cảnh đầu lưu MP4/SRT tại `renders/49e00252f557c523/`.
