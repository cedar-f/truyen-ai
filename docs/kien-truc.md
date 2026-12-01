# Kiến trúc và dữ liệu

## Hai flow trong mã

- **Flow 1** dùng `Store` và SQLite để chọn bộ, tìm chương còn chờ, nạp ảnh mẫu, thư viện bối cảnh và bản bàn giao. Một số bản bàn giao cũ được lấy thêm khi tên nhân vật xuất hiện trong đoạn hiện tại.
- **Flow 2** dùng `ChapterRun` và các mô-đun media. CLI chạy `codex exec`, Web Studio dùng Codex App Server. Các bước tạo ảnh dùng chung kế hoạch, ảnh tham chiếu và phiên bản trước khi duyệt.

| Vai | Đầu vào | Đầu ra |
| --- | --- | --- |
| `doc-hieu-truyen` | Đoạn chính, phần liền kề và dữ kiện nối mạch | Sự kiện có tác nhân và đối tượng, người nói và người nghe, điểm mơ hồ |
| `bien-kich-truyen` | Đoạn chính, dữ kiện, cảnh cuối của đoạn trước và phong cách | Các cảnh, mốc, địa điểm, người lên hình, ngoại trang, đạo cụ và lượt lời theo loại kể, thoại, bình |
| `kiem-dinh-kich-ban` | Nguyên văn, ngữ cảnh và cảnh của đoạn | Lỗi hoặc ghi chú theo số cảnh, sự kiện và chi tiết bàn giao |
| `chuan-bi-hinh` | Tối đa sáu khung khi tách cụm, tối đa hai khung khi soạn prompt | Mốc mở cụm, biến thể, bố trí, prompt ảnh nền, khung và mẫu nhân vật |

Skill nằm ở `.agents/skills/<tên>/SKILL.md`. Schema nằm trong [contracts.py](../src/truyen_ai/contracts.py), được dùng cả cho Codex CLI và kiểm tra cục bộ. Các phiên chạy riêng không lưu lịch sử CLI nhờ `--ephemeral`. App lưu dữ liệu làm việc và kết quả tại chương đang xử lý. Phiên chạy dùng sandbox đọc và lệnh có timeout. Hai vai chữ đầu chạy theo trình tự đoạn để nối được cảnh trước.

## Tổ chức dữ liệu

```text
data/
  project.sqlite3
  stories/<ma-bo>/
    voices.json            Giọng mặc định và giọng theo vai
    backgrounds.json       Ảnh bối cảnh đã duyệt theo địa điểm, biến thể và phong cách
    chapters/<so-chuong>/
      source.txt
      segments.json
      jobs/                 Kết quả agent và nhật ký lỗi
      script.json
      review.json
      approved.json
      image-jobs.json       Cụm cảnh, phiên bản ảnh chuẩn và công việc hình
      studio/image-reviews/ Đề xuất sửa theo khung và phiên bản ảnh tham chiếu
      assets/               Tệp đã nhập theo mã và hash
      gemini/               Bộ tệp được xuất theo yêu cầu
      vbee/                 Văn bản theo mã lượt lời và bộ tệp nhập Vbee
      audio.json            Nguồn âm thanh và hash lời đọc
      audio/
      renders/<ma-ban-xuat>/chuong.mp4
      renders/<ma-ban-xuat>/chuong.srt
      published.json
```

SQLite lưu mã bộ, số chương và phiên bản mẫu ảnh theo nhân vật. Các bảng tham chiếu đều có mã bộ. Kịch bản gắn mỗi cảnh với mã đoạn. App cấp mã khung `s001` và mã lời `s001-l01`. Đồng bộ media dùng các mã này.

## Kế thừa và sửa từng phần

- Chương sau tải trạng thái kết thúc từ bản đã xuất gần nhất trước nó. Hồ sơ mặt được tra theo mã bộ và tên nhân vật trong kịch bản. Dùng một tên chuẩn cho các biệt danh chỉ cùng một nhân vật.
- Khoá `timeline` biểu thị mạch thời gian. Một giá trị trang phục, đạo cụ hoặc địa điểm rỗng sẽ lấy trạng thái gần nhất trong mạch tương ứng. Đặt khóa khác cho một hồi tưởng độc lập. Ghi một giá trị cụ thể khi ngoại trang hoặc vị trí đạo cụ đổi.
- Mỗi kế hoạch ảnh ghi rõ phiên bản mẫu dùng cho cảnh. Một lần nhập ảnh giao đúng job, duyệt lại sau khi ảnh đổi. Các ảnh phiên bản cũ vẫn còn trên đĩa để kiểm tra.
- Mỗi cụm liên kết ảnh chuẩn đã duyệt. Dấu vết của khung ghi bố trí đầu cảnh, phiên bản mẫu, ảnh chuẩn và prompt. Khi thay đổi một trong các đầu vào đó, khung tương ứng cần tạo lại. Kế hoạch cũ được giữ ở quy trình trước đến khi chạy lại **Chuẩn bị tạo hình**.
- Kiểm tra ảnh gửi khung hiện tại cùng ảnh chuẩn, mẫu nhân vật và khung trước dùng được cho Codex. Cảnh báo và prompt sửa lưu theo phiên bản đầu vào. Bộ kiểm tra kích thước áp dụng khổ dựng thực tế. Ảnh tăng kích thước bằng Lanczos đi qua bước duyệt như một ảnh mới.
- Một kết quả Codex được tra theo vai, mã đoạn/cảnh, đầu vào, schema và nội dung skill. File JSON được thay thế nguyên tử. Khóa ghi theo mã bộ giữ trạng thái ổn định khi mở nhiều cửa sổ.
- Sau khi đổi kịch bản, kiểm định và duyệt lại để sinh kế hoạch ảnh tương ứng. Bộ tệp Vbee có mã chương và hash cho từng câu, đối chiếu với kịch bản đã duyệt khi nhập. Giọng cục bộ được tạo lại khi câu, cảm xúc hoặc giọng đã gán thay đổi. Ráp video tạo bản xuất riêng theo tập ảnh và tiếng hiện dùng.

## Trình bày thời điểm và suy nghĩ

`timeline` lưu mạch dùng để kế thừa trạng thái nhân vật. `narrative_mode` lưu lớp kể để tách cụm và hướng dẫn cách thể hiện bằng ảnh. Studio mặc định ẩn các nhãn **Hiện tại**, **Hồi tưởng** và **Suy nghĩ**. Ngoại trang dùng khóa tên chuẩn của vai, ví dụ Đường Tăng vẫn là cùng một hồ sơ khi kịch bản gọi ông là Kim Thiền Tử trong lời kể.

## Sản xuất hình và giọng

Mỗi cảnh kịch bản có một khung tĩnh. Các khung cùng cụm chia sẻ bối cảnh, còn mỗi khung quy định góc máy và diễn xuất riêng. Studio có thể tạo ảnh qua Codex hoặc xuất ZIP để dùng công cụ khác. Giọng cục bộ dùng Piper hoặc VieNeu. Có thể gán giọng cho cả bộ và ghi đè theo vai. Với Vbee, app xuất lời theo mã rồi ánh xạ các tệp âm thanh vào đúng lượt.

## Tham chiếu kỹ thuật

- [Codex CLI chạy từ script](https://learn.chatgpt.com/docs/non-interactive-mode) và [skill của Codex](https://learn.chatgpt.com/docs/build-skills).
- [VieNeu v3 Turbo](https://huggingface.co/pnnbao-ump/VieNeu-TTS-v3-Turbo) và [Vbee AIVoice](https://help.vbee.vn/huong-dan-su-dung/chuyen-van-ban/giao-dien-may-tinh/chuyen-van-ban).
- [Piper](https://github.com/OHF-Voice/piper1-gpl), [model tiếng Việt](https://huggingface.co/rhasspy/piper-voices/tree/main/vi/vi_VN/vais1000/medium) và [FFmpeg](https://ffmpeg.org/ffmpeg.html).
