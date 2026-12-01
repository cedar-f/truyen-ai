# Chạy thử Chương 1 — Chuyện xưa

Bản dựng kể Chương 1 *Hắc Ám Tây Du* từ điểm nhìn của Ngộ Không sau khi được phong Đấu Chiến Thắng Phật. Lời kịch bản diễn ý, thêm lời bình về những lựa chọn và điều Ngộ Không tự nhận đã trải qua. [Văn bản dùng trong app](../examples/hac-am-tay-du/chuong-01.txt) · [Chương 1 trên Việt Nam Thư Quán](https://vnthuquan.org/TacPham/hac-am-tay-du-23530/).

## Bản dựng 18 cảnh

| Hạng mục | Kết quả |
| --- | --- |
| Video | [MP4](../data/stories/hac-am-tay-du/chapters/001/renders/3da0cff317b14c50/chuong.mp4) · 2 phút 52 giây · 1280×720 ở 24 fps |
| Lời đọc | 27 lượt giọng Ngọc Huyền của VieNeu với 5 lượt lời bình. [Phụ đề SRT](../data/stories/hac-am-tay-du/chapters/001/renders/3da0cff317b14c50/chuong.srt) · [Kịch bản](../examples/hac-am-tay-du/kich-ban-co-loi-binh.json) |
| Hình ảnh | 18 cảnh từ 16 tranh dùng trong bản dựng. Một số cảnh quay về hiện tại lặp đúng khung mái hiên để người xem nhận ra thời điểm. [Ảnh mẫu và prompt ImageGen](../examples/hac-am-tay-du/art/prompts-lop-ke.md) |
| Kiểm định | 0 lỗi và 10 ghi chú biên tập từ Codex. [review.json](../data/stories/hac-am-tay-du/chapters/001/review.json) |
| Bàn giao | Các nhân vật cùng ảnh mẫu phiên bản 1, ngoại trang và đạo cụ theo mốc, diễn biến và câu hỏi còn mở. [published.json](../data/stories/hac-am-tay-du/chapters/001/published.json) |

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

## Mở lại bản dựng

```powershell
.\scripts\run.ps1 gui
.\scripts\run.ps1 status hac-am-tay-du 1
.\scripts\run.ps1 export-job hac-am-tay-du 1 s002
.\scripts\run.ps1 export-job hac-am-tay-du 1 s016
```

Mục **Hình ảnh · Gemini** có [bộ prompt và mẫu cho cảnh trong điện](../data/stories/hac-am-tay-du/chapters/001/gemini/s002/6920e410ae1e/job.json) và [cảnh niệm chú](../data/stories/hac-am-tay-du/chapters/001/gemini/s016/d2e899f56234/job.json). Ảnh dựng được tạo bằng ImageGen. Mục Vbee đã xuất [bộ 27 câu cho HN-Ngọc Huyền](../data/stories/hac-am-tay-du/chapters/001/vbee/aaca4a09b90e/job.json). Xem [hướng dẫn app](huong-dan.md) để đưa ảnh hoặc âm thanh trả về.

Đã giải mã cả video và tiếng, kiểm tra 27 lượt phụ đề, ảnh theo từng cảnh, phiên bản nhận diện và nhãn trên khung video. Bộ kiểm thử có một trường hợp kiểm tra nhãn hồi tưởng sau khi mã hóa H.264. Cách đặt vòng gần tay ở cảnh trong điện và khung Ngộ Không ngồi dưới hiên là lựa chọn dàn dựng.

## Các bản trước

- [Bản 12 cảnh có lời bình](../data/stories/hac-am-tay-du/chapters/001/renders/a446376d92d60b4c/chuong.mp4) · [SRT](../data/stories/hac-am-tay-du/chapters/001/renders/a446376d92d60b4c/chuong.srt) · [Hồ sơ lần xuất](../data/stories/hac-am-tay-du/chapters/001/versions/v2-co-loi-binh/published.json).
- [Bản thử đầu 6 cảnh](../data/stories/hac-am-tay-du/chapters/001/renders/49e00252f557c523/chuong.mp4) · [SRT](../data/stories/hac-am-tay-du/chapters/001/renders/49e00252f557c523/chuong.srt).
