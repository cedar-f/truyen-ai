# 14 · Lệnh CLI theo mã phát hành

Sinh từ `truyen_ai.__main__.parser()`. Trong PowerShell thay `truyen-ai` ở dòng usage bằng `.\scripts\run.ps1`. Đặt `--data`, `--codex` và tham số toàn cục trước lệnh con. Ký hiệu ngoặc vuông biểu thị phần có thể bỏ. Chạy `--help` để xem cú pháp tại đúng phiên bản. CLI draft, review, prepare, render có thể ghi dữ liệu hoặc dùng dịch vụ và không bảo đảm cùng đường kiểm định, điểm dừng, quy trình duyệt như Web. Dùng Web cho Flow 2/3 tự động v8.

## Tùy chọn chung và danh sách lệnh

```text
usage: truyen-ai [-h] [--project PROJECT] [--data DATA] [--codex CODEX]
                 [--effort {low,medium,high}] [--timeout TIMEOUT]
                 {gui,web,doctor,list,voices,preview-voice,assign-voice,add-story,next,add-chapter,draft,review,approve,prepare,jobs,export-job,export-prompts,import-image,approve-image,lines,import-audio,export-vbee,import-vbee,tts,render,status}
                 ...

Dựng video truyện tranh theo chương.

positional arguments:
  {gui,web,doctor,list,voices,preview-voice,assign-voice,add-story,next,add-chapter,draft,review,approve,prepare,jobs,export-job,export-prompts,import-image,approve-image,lines,import-audio,export-vbee,import-vbee,tts,render,status}
    gui                 Mở ứng dụng
    web                 Mở Truyện AI Studio trên trình duyệt
    doctor              Kiểm tra runtime và đường dẫn công cụ
    list                Liệt kê bộ và chương
    voices              Liệt kê giọng cục bộ đã cài
    preview-voice       Tạo một câu nghe thử
    assign-voice        Gán giọng cho cả bộ hoặc một vai
    add-story           Tạo hồ sơ bộ truyện
    next                Tìm chương kế tiếp chưa xuất
    add-chapter         Nhập chương từ tệp UTF-8
    draft               Chạy đọc hiểu, biên kịch và kiểm định
    review              Kiểm định kịch bản đã chỉnh
    approve             Duyệt kịch bản
    prepare             Chạy agent tạo công việc hình ảnh
    jobs                Xem công việc, prompt và ảnh tham chiếu
    export-job          Xuất bộ prompt và ảnh mẫu cho một ảnh
    export-prompts      Xuất prompt ảnh của chương thành Markdown chỉnh sửa
                        được
    import-image        Nhập PNG, JPEG hoặc WebP
    approve-image       Duyệt ảnh của một công việc
    lines               Liệt kê lượt lời
    import-audio        Nhập âm thanh cho một lượt lời
    export-vbee         Xuất từng lượt lời để tạo giọng HN-Ngọc Huyền trong
                        Vbee
    import-vbee         Nhập MP3 hoặc WAV hoàn thành từ bộ tệp Vbee
    tts                 Tạo lượt lời trên máy theo giọng đã gán
    render              Xuất MP4, SRT và bản bàn giao
    status              Xem tiến độ của chương

options:
  -h, --help            show this help message and exit
  --project PROJECT
  --data DATA
  --codex CODEX         Đường dẫn Codex CLI
  --effort {low,medium,high}
  --timeout TIMEOUT     Đặt giới hạn chung tính bằng giây cho mỗi lượt Codex
```

## gui

```text
usage: truyen-ai gui [-h]

options:
  -h, --help  show this help message and exit
```

## web

```text
usage: truyen-ai web [-h] [--port PORT] [--open]

options:
  -h, --help   show this help message and exit
  --port PORT  Cổng Studio cục bộ, mặc định 8776
  --open       Mở trình duyệt mặc định
```

## doctor

```text
usage: truyen-ai doctor [-h]

options:
  -h, --help  show this help message and exit
```

## list

```text
usage: truyen-ai list [-h]

options:
  -h, --help  show this help message and exit
```

## voices

```text
usage: truyen-ai voices [-h]

options:
  -h, --help  show this help message and exit
```

## preview-voice

```text
usage: truyen-ai preview-voice [-h] [--text TEXT]
                               [--emotion {tu-nhien,tram-lang,cang-thang,kien-dinh}]
                               --out OUT
                               voice

positional arguments:
  voice

options:
  -h, --help            show this help message and exit
  --text TEXT
  --emotion {tu-nhien,tram-lang,cang-thang,kien-dinh}
  --out OUT
```

## assign-voice

```text
usage: truyen-ai assign-voice [-h] [--speaker SPEAKER] story voice

positional arguments:
  story
  voice

options:
  -h, --help         show this help message and exit
  --speaker SPEAKER
```

## add-story

```text
usage: truyen-ai add-story [-h] [--style STYLE] story title

positional arguments:
  story
  title

options:
  -h, --help     show this help message and exit
  --style STYLE
```

## next

```text
usage: truyen-ai next [-h] story

positional arguments:
  story

options:
  -h, --help  show this help message and exit
```

## add-chapter

```text
usage: truyen-ai add-chapter [-h] [--source-url SOURCE_URL]
                             story number title file

positional arguments:
  story
  number
  title
  file

options:
  -h, --help            show this help message and exit
  --source-url SOURCE_URL
```

## draft

```text
usage: truyen-ai draft [-h] [--chunk-chars CHUNK_CHARS]
                       [--scenes-per-segment SCENES_PER_SEGMENT]
                       story number

positional arguments:
  story
  number

options:
  -h, --help            show this help message and exit
  --chunk-chars CHUNK_CHARS
  --scenes-per-segment SCENES_PER_SEGMENT
```

## review

```text
usage: truyen-ai review [-h] story number

positional arguments:
  story
  number

options:
  -h, --help  show this help message and exit
```

## approve

```text
usage: truyen-ai approve [-h] [--accept-errors] story number

positional arguments:
  story
  number

options:
  -h, --help       show this help message and exit
  --accept-errors  Xác nhận đã đọc các lỗi còn lại
```

## prepare

```text
usage: truyen-ai prepare [-h] [--local-prompts] [--rebuild] story number

positional arguments:
  story
  number

options:
  -h, --help       show this help message and exit
  --local-prompts  Lấy prompt từ kịch bản đã duyệt ngay trên máy
  --rebuild        Cập nhật chương sang quy trình dựng bối cảnh
```

## jobs

```text
usage: truyen-ai jobs [-h] [--job JOB] story number

positional arguments:
  story
  number

options:
  -h, --help  show this help message and exit
  --job JOB
```

## export-job

```text
usage: truyen-ai export-job [-h] story number job

positional arguments:
  story
  number
  job

options:
  -h, --help  show this help message and exit
```

## export-prompts

```text
usage: truyen-ai export-prompts [-h] story number

positional arguments:
  story
  number

options:
  -h, --help  show this help message and exit
```

## import-image

```text
usage: truyen-ai import-image [-h] [--origin ORIGIN] story number job file

positional arguments:
  story
  number
  job
  file

options:
  -h, --help       show this help message and exit
  --origin ORIGIN
```

## approve-image

```text
usage: truyen-ai approve-image [-h] story number job

positional arguments:
  story
  number
  job

options:
  -h, --help  show this help message and exit
```

## lines

```text
usage: truyen-ai lines [-h] story number

positional arguments:
  story
  number

options:
  -h, --help  show this help message and exit
```

## import-audio

```text
usage: truyen-ai import-audio [-h] story number line file

positional arguments:
  story
  number
  line
  file

options:
  -h, --help  show this help message and exit
```

## export-vbee

```text
usage: truyen-ai export-vbee [-h] story number

positional arguments:
  story
  number

options:
  -h, --help  show this help message and exit
```

## import-vbee

```text
usage: truyen-ai import-vbee [-h] story number folder

positional arguments:
  story
  number
  folder

options:
  -h, --help  show this help message and exit
```

## tts

```text
usage: truyen-ai tts [-h] [--voice VOICE] story number

positional arguments:
  story
  number

options:
  -h, --help     show this help message and exit
  --voice VOICE  Dùng một tệp model Piper cụ thể
```

## render

```text
usage: truyen-ai render [-h] [--hide-thought-labels] [--hide-scene-labels]
                        [--resolution {720p,1080p}] [--layout {comic,plain}]
                        story number

positional arguments:
  story
  number

options:
  -h, --help            show this help message and exit
  --hide-thought-labels
                        Ẩn nhãn Suy nghĩ trên hình
  --hide-scene-labels   Ẩn cả ba nhãn Hiện tại, Hồi tưởng và Suy nghĩ trên
                        hình
  --resolution {720p,1080p}
                        Khổ video
  --layout {comic,plain}
                        Bố cục video
```

## status

```text
usage: truyen-ai status [-h] story number

positional arguments:
  story
  number

options:
  -h, --help  show this help message and exit
```
