"""CLI entry point used by scripts/run.ps1 and the desktop app."""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

from .agents import DEFAULT_TIMEOUT, Codex
from .contracts import EMOTIONS
from .media import (
    VIDEO_SIZES, audio_lines, export_vbee, ffmpeg_executable, import_audio, import_vbee, load_audio, match_audio, preview,
    render, synthesize, voice_path,
)
from .store import Store, StoryError, json_text, read_json
from .workflow import ChapterRun
from .voices import AUDITION_TEXT, available_voices, set_voice, voice_label


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(prog="truyen-ai", description="Dựng video truyện tranh theo chương.")
    root.add_argument("--project", type=Path, default=Path.cwd())
    root.add_argument("--data", type=Path)
    root.add_argument("--codex", default="codex", help="Đường dẫn Codex CLI")
    root.add_argument("--effort", choices=("low", "medium", "high"), default="medium")
    root.add_argument("--timeout", type=int, help="Đặt giới hạn chung tính bằng giây cho mỗi lượt Codex")
    commands = root.add_subparsers(dest="command")
    commands.add_parser("gui", help="Mở ứng dụng")
    web = commands.add_parser("web", help="Mở Truyện AI Studio trên trình duyệt")
    web.add_argument("--port", type=int, default=8776, help="Cổng Studio cục bộ, mặc định 8776")
    web.add_argument("--open", action="store_true", help="Mở trình duyệt mặc định")
    commands.add_parser("doctor", help="Kiểm tra runtime và đường dẫn công cụ")
    commands.add_parser("list", help="Liệt kê bộ và chương")
    commands.add_parser("voices", help="Liệt kê giọng cục bộ đã cài")
    audition = commands.add_parser("preview-voice", help="Tạo một câu nghe thử")
    audition.add_argument("voice")
    audition.add_argument("--text", default=AUDITION_TEXT)
    audition.add_argument("--emotion", choices=tuple(EMOTIONS), default="tu-nhien")
    audition.add_argument("--out", type=Path, required=True)
    assignment = commands.add_parser("assign-voice", help="Gán giọng cho cả bộ hoặc một vai")
    assignment.add_argument("story")
    assignment.add_argument("voice")
    assignment.add_argument("--speaker", default="")
    story = commands.add_parser("add-story", help="Tạo hồ sơ bộ truyện")
    story.add_argument("story")
    story.add_argument("title")
    story.add_argument("--style", default="")
    upcoming = commands.add_parser("next", help="Tìm chương kế tiếp chưa xuất")
    upcoming.add_argument("story")

    chapter_commands = {
        "add-chapter": "Nhập chương từ tệp UTF-8",
        "draft": "Chạy đọc hiểu, biên kịch và kiểm định",
        "review": "Kiểm định kịch bản đã chỉnh",
        "approve": "Duyệt kịch bản",
        "prepare": "Chạy agent tạo công việc hình ảnh",
        "jobs": "Xem công việc, prompt và ảnh tham chiếu",
        "export-job": "Xuất bộ prompt và ảnh mẫu cho một ảnh",
        "export-prompts": "Xuất prompt ảnh của chương thành Markdown chỉnh sửa được",
        "import-image": "Nhập PNG, JPEG hoặc WebP",
        "approve-image": "Duyệt ảnh của một công việc",
        "lines": "Liệt kê lượt lời",
        "import-audio": "Nhập âm thanh cho một lượt lời",
        "export-vbee": "Xuất từng lượt lời để tạo giọng HN-Ngọc Huyền trong Vbee",
        "import-vbee": "Nhập MP3 hoặc WAV hoàn thành từ bộ tệp Vbee",
        "tts": "Tạo lượt lời trên máy theo giọng đã gán",
        "render": "Xuất MP4, SRT và bản bàn giao",
        "status": "Xem tiến độ của chương",
    }
    sub = {}
    for name, description in chapter_commands.items():
        command = commands.add_parser(name, help=description)
        command.add_argument("story")
        command.add_argument("number", type=int)
        sub[name] = command
    sub["add-chapter"].add_argument("title")
    sub["add-chapter"].add_argument("file", type=Path)
    sub["add-chapter"].add_argument("--source-url", default="")
    sub["draft"].add_argument("--chunk-chars", type=int, default=1600)
    sub["draft"].add_argument("--scenes-per-segment", type=int, default=4)
    sub["approve"].add_argument("--accept-errors", action="store_true", help="Xác nhận đã đọc các lỗi còn lại")
    sub["prepare"].add_argument("--local-prompts", action="store_true",
                                help="Lấy prompt từ kịch bản đã duyệt ngay trên máy")
    sub["prepare"].add_argument("--rebuild", action="store_true", help="Cập nhật chương sang quy trình dựng bối cảnh")
    sub["jobs"].add_argument("--job")
    sub["export-job"].add_argument("job")
    sub["import-image"].add_argument("job")
    sub["import-image"].add_argument("file", type=Path)
    sub["import-image"].add_argument("--origin", default="nhap-tep")
    sub["approve-image"].add_argument("job")
    sub["import-audio"].add_argument("line")
    sub["import-audio"].add_argument("file", type=Path)
    sub["import-vbee"].add_argument("folder", type=Path)
    sub["tts"].add_argument("--voice", type=Path, help="Dùng một tệp model Piper cụ thể")
    sub["render"].add_argument("--hide-thought-labels", action="store_true",
                               help="Ẩn nhãn Suy nghĩ trên hình")
    sub["render"].add_argument("--hide-scene-labels", action="store_true",
                               help="Ẩn cả ba nhãn Hiện tại, Hồi tưởng và Suy nghĩ trên hình")
    sub["render"].add_argument("--resolution", choices=tuple(VIDEO_SIZES), default="720p", help="Khổ video")
    sub["render"].add_argument("--layout", choices=("comic", "plain"), default="comic", help="Bố cục video")
    return root


def make_run(store, story, number, config, log=print) -> ChapterRun:
    folder = store.chapter_dir(story, number)
    timeout = DEFAULT_TIMEOUT if config.timeout is None else config.timeout
    backend = Codex(store.project, folder / "jobs", config.codex, config.effort, timeout, log)
    return ChapterRun(store, story, number, runner=backend)


def print_review(report: dict) -> None:
    for section in report["sections"]:
        print(f"{section['segment_id']} · {len(section['issues'])} ghi chú kiểm định")
        for issue in section["issues"]:
            print(f"  [{issue['severity']}] cảnh {issue['scene']} · {issue['message']}")


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    args = parser().parse_args(argv)
    try:
        store = Store(args.project, args.data)
        name = args.command or "gui"
        if name == "gui":
            import tkinter as tk
            from .gui import Desktop
            window = tk.Tk()
            Desktop(window, store, args)
            window.mainloop()
            return 0
        if name == "web":
            from .web import serve
            serve(store, args)
            return 0
        if name == "doctor":
            print(json_text({
                "python": sys.version.split()[0], "project": str(store.project), "data": str(store.data),
                "codex": shutil.which(args.codex), "ffmpeg": ffmpeg_executable(),
                "piper_model": str(voice_path(store.project)) if voice_path(store.project).is_file() else None,
            }))
            return 0
        if name == "voices":
            models = available_voices(store.project)
            print(json_text([{"id": key, "name": voice_label(key), "model": str(path) if path else None}
                             for key, path in models.items()]))
            return 0
        if name == "preview-voice":
            print(preview(store.project, args.voice, args.text, args.emotion, args.out))
            return 0
        if name == "assign-voice":
            set_voice(store, args.story, args.voice, args.speaker)
            return 0
        if name == "list":
            print(json_text([{**story, "chapters": store.chapters(story["id"])} for story in store.stories()]))
            return 0
        if name == "add-story":
            store.add_story(args.story, args.title, args.style)
            return 0
        if name == "next":
            store.story(args.story)
            pending = [c["number"] for c in store.chapters(args.story)
                       if ChapterRun(store, args.story, c["number"]).status() != "Đã xuất video"]
            print(json_text({"story": args.story, "next": pending[0] if pending else None}))
            return 0
        if name == "add-chapter":
            store.add_chapter(args.story, args.number, args.title, args.file.read_text(encoding="utf-8-sig"), args.source_url)
            return 0

        run = make_run(store, args.story, args.number, args)
        if name == "draft":
            print_review(run.draft(args.chunk_chars, args.scenes_per_segment))
        elif name == "review":
            print_review(run.review())
        elif name == "approve":
            run.approve(args.accept_errors)
            print("Đã duyệt kịch bản.")
        elif name == "prepare":
            plan = run.prepare(local_prompts=args.local_prompts, regenerate=args.rebuild)
            print(f"Đã chuẩn bị {len(run.image_jobs(plan))} công việc.")
        elif name == "jobs":
            plan = run.plan()
            jobs = [run.job(plan, args.job)] if args.job else run.image_jobs(plan)
            print(json_text([{**job, "status": run.job_status(plan, job),
                              "reference_files": [str(path) for path in run.reference_paths(plan, job)]}
                             for job in jobs]))
        elif name == "export-job":
            print(run.export_job(args.job))
        elif name == "export-prompts":
            files = run.export_prompt_files()
            print(json_text({"count": len(files), "folder": str(files[0].parent) if files else None}))
        elif name == "import-image":
            print(run.import_image(args.job, args.file, args.origin))
        elif name == "approve-image":
            run.approve_image(args.job)
            print("Đã duyệt ảnh.")
        elif name == "lines":
            audio = load_audio(run)
            print(json_text([{**line, "has_audio": match_audio(run, audio, line) is not None}
                             for line in audio_lines(run)]))
        elif name == "import-audio":
            print(import_audio(run, args.line, args.file))
        elif name == "export-vbee":
            print(export_vbee(run))
        elif name == "import-vbee":
            print(f"Đã nhập {import_vbee(run, args.folder)} lượt lời từ Vbee.")
        elif name == "tts":
            print(f"Đã tạo {synthesize(run, args.voice)} lượt lời.")
        elif name == "render":
            result = render(run, hide_thought_labels=args.hide_thought_labels, hide_scene_labels=args.hide_scene_labels,
                            resolution=args.resolution, layout=args.layout)
            print(json_text({**result, "video": str(store.asset(result["video"])),
                             "subtitles": str(store.asset(result["subtitles"]))}))
        elif name == "status":
            print(run.status())
        return 0
    except (StoryError, OSError, ValueError) as exc:
        print(f"Lỗi · {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
