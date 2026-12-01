"""Desktop review and file handoff for the two story flows."""
from __future__ import annotations

import os
import threading
import tkinter as tk
import webbrowser
from pathlib import Path
from queue import Empty, Queue
from tkinter import filedialog, messagebox, simpledialog, ttk

from PIL import Image, ImageOps, ImageTk

from .__main__ import make_run
from .contracts import EMOTIONS, LINE_KINDS, NARRATIVE_MODES
from .media import (
    audio_lines, export_vbee, import_audio, import_vbee, load_audio, match_audio, preview, render, synthesize,
)
from .store import StoryError, digest, read_json, slug
from .voices import (
    AUDITION_TEXT, LOCAL_ORIGINS, VBEE_ORIGIN, VBEE_VOICE, available_voices, chosen_voice, settings, set_voice, voice_label,
)

PAPER, INK, ACCENT, MUTED = "#F3F5F1", "#132B2C", "#246557", "#516364"


class Desktop:
    def __init__(self, root: tk.Tk, store, config):
        self.root, self.store, self.config = root, store, config
        self.events = Queue()
        self.busy = False
        self.story_var = tk.StringVar()
        self.status_var = tk.StringVar(value="Chọn bộ truyện để bắt đầu.")
        self.banner_var = tk.StringVar(value="Chưa chọn chương")
        self.ref_var = tk.StringVar()
        self.voice_info = tk.StringVar()
        self.local_prompts = tk.BooleanVar(value=False)
        self.voice_ids = list(available_voices(store.project))
        self.image_origins = {
            "Gemini Apps": "gemini-apps",
            "ImageGen": "imagegen-pilot",
            "Nguồn khác": "nhap-tep",
        }
        self.image_origin = tk.StringVar(value="Gemini Apps")
        self.preview_imgs = []
        self.clickable = []
        self.story_ids = []
        self.run = self.plan = None
        root.title("Truyện AI")
        root.configure(background=PAPER)
        root.geometry("1260x820")
        root.minsize(1020, 670)
        theme = ttk.Style(root)
        theme.theme_use("clam")
        theme.configure(".", font=("Segoe UI", 10), background=PAPER, foreground=INK)
        theme.configure("Treeview", rowheight=28, fieldbackground="#FFFFFF", background="#FFFFFF")
        theme.map("Treeview", background=[("selected", "#D0E9DE")], foreground=[("selected", INK)])
        theme.configure("Accent.TButton", background=ACCENT, foreground="#FFFFFF", padding=(10, 7))
        theme.map("Accent.TButton", background=[("active", "#357865"), ("disabled", "#809A92")])
        theme.configure("TButton", padding=(8, 5))
        theme.configure("TNotebook.Tab", padding=(12, 6))
        theme.configure("Heading.TLabel", font=("Segoe UI", 13, "bold"))

        top = tk.Frame(root, bg=INK, padx=20, pady=10)
        top.pack(fill="x")
        tk.Label(top, text="Truyện AI", font=("Segoe UI", 21, "bold"), bg=INK, fg="#F4FAF6").pack(side="left")
        self.button(top, "Hướng dẫn", lambda: self.open_path(self.store.project / "README.md"),
                    watcher=False).pack(side="right")
        footer = ttk.Label(root, textvariable=self.status_var, padding=(14, 7), foreground=MUTED)
        footer.pack(side="bottom", fill="x")
        base = ttk.Panedwindow(root, orient="horizontal")
        base.pack(fill="both", expand=True, padx=12, pady=10)
        rail, body = ttk.Frame(base, padding=8), ttk.Frame(base, padding=8)
        base.add(rail, weight=1)
        base.add(body, weight=4)

        ttk.Label(rail, text="Bộ truyện", style="Heading.TLabel").pack(anchor="w")
        self.stories = ttk.Combobox(rail, textvariable=self.story_var, state="readonly", width=29)
        self.stories.pack(fill="x", pady=(5, 8))
        self.stories.bind("<<ComboboxSelected>>", lambda _: self.load_chapters())
        story_bar = ttk.Frame(rail)
        story_bar.pack(fill="x")
        self.button(story_bar, "Thêm bộ", self.add_story).pack(side="left")
        self.button(story_bar, "Nhập chương", self.add_chapter).pack(side="left", padx=4)
        self.chapters = self.tree(rail, ("name", "state"), ("Chương", "Tiến độ"), (130, 175), 9)
        self.chapters.pack(fill="both", expand=True, pady=8)
        self.chapters.bind("<<TreeviewSelect>>", lambda _: self.select_chapter())
        self.button(rail, "Chương kế tiếp", self.select_next).pack(fill="x")
        ttk.Separator(rail).pack(fill="x", pady=10)
        self.button(rail, "Dựng và kiểm định kịch bản", self.draft, accent=True).pack(fill="x")
        self.button(rail, "Duyệt và chuẩn bị hình", self.prepare).pack(fill="x", pady=4)
        prompt_choice = ttk.Checkbutton(rail, text="Tạo prompt từ kịch bản", variable=self.local_prompts)
        prompt_choice.pack(anchor="w", pady=(0, 6))
        self.clickable.append(prompt_choice)
        self.button(rail, "Mở thư mục chương", self.open_chapter).pack(fill="x")

        ttk.Label(body, textvariable=self.banner_var, style="Heading.TLabel").pack(fill="x", pady=(0, 6))
        self.tabs = ttk.Notebook(body)
        self.tabs.pack(fill="both", expand=True)
        script_page = ttk.Frame(self.tabs, padding=10)
        image_page = ttk.Frame(self.tabs, padding=10)
        media_page = ttk.Frame(self.tabs, padding=10)
        self.tabs.add(script_page, text="Kịch bản")
        self.tabs.add(image_page, text="Hình ảnh · Gemini")
        self.tabs.add(media_page, text="Giọng và video")

        script_bar = ttk.Frame(script_page)
        script_bar.pack(fill="x", pady=(0, 6))
        self.button(script_bar, "Mở script.json để sửa", lambda: self.open_chapter("script.json")).pack(side="left")
        self.button(script_bar, "Kiểm định lại", self.review).pack(side="left", padx=5)
        self.button(script_bar, "Mở văn bản nguồn", lambda: self.open_chapter("source.txt")).pack(side="left")
        self.script_text = self.text_area(script_page, 20)
        self.script_text.pack(fill="both", expand=True)

        ttk.Label(image_page, text="1. Mở bộ tệp   2. Tạo ảnh trong Gemini   3. Nhập và duyệt",
                  foreground=MUTED).pack(anchor="w", pady=(0, 5))
        self.images = self.tree(image_page, ("name", "kind", "state", "origin"),
                                ("Công việc", "Loại", "Trạng thái", "Nguồn ảnh"),
                                (250, 70, 90, 110), 6)
        self.images.pack(fill="x")
        self.images.bind("<<TreeviewSelect>>", lambda _: self.select_image())
        image_bar = ttk.Frame(image_page)
        image_bar.pack(fill="x", pady=6)
        self.button(image_bar, "Sao chép prompt", self.copy_prompt).pack(side="left")
        self.button(image_bar, "Mở Gemini", lambda: webbrowser.open("https://gemini.google.com/app")).pack(side="left", padx=4)
        self.button(image_bar, "Nhập ảnh", self.import_picture).pack(side="left", padx=3)
        self.button(image_bar, "Duyệt ảnh", self.approve_picture, accent=True).pack(side="left")
        self.button(image_bar, "Mở bộ tệp", self.open_image_bundle).pack(side="left", padx=4)
        origin_selector = ttk.Combobox(image_bar, textvariable=self.image_origin,
                                       values=list(self.image_origins), width=12, state="readonly")
        origin_selector.pack(side="left", padx=(4, 0))
        self.clickable.append(origin_selector)
        self.prompt_text = self.text_area(image_page, 6)
        self.prompt_text.pack(fill="both", expand=True)
        ttk.Label(image_page, textvariable=self.ref_var, wraplength=680, foreground=MUTED).pack(fill="x", pady=3)
        previews = ttk.Frame(image_page)
        previews.pack(fill="x")
        self.preview_labels = [ttk.Label(previews, anchor="center"), ttk.Label(previews, anchor="center")]
        for i, label in enumerate(self.preview_labels):
            previews.columnconfigure(i, weight=1)
            label.grid(row=0, column=i, sticky="ew", padx=3)

        voice_bar = ttk.Frame(media_page)
        voice_bar.pack(fill="x", pady=(0, 4))
        ttk.Label(voice_bar, text="Giọng cục bộ").pack(side="left")
        self.voices = ttk.Combobox(voice_bar, values=[voice_label(key) for key in self.voice_ids],
                                   width=23, state="readonly")
        self.voices.pack(side="left", padx=6)
        self.clickable.append(self.voices)
        if self.voice_ids:
            self.voices.current(0)
        self.button(voice_bar, "Nghe thử", self.audition).pack(side="left")
        self.button(voice_bar, "Gán mặc định", self.assign_default_voice).pack(side="left", padx=4)
        self.button(voice_bar, "Gán cho vai", self.assign_role_voice).pack(side="left")
        ttk.Label(media_page, textvariable=self.voice_info, foreground=MUTED).pack(anchor="w", pady=(0, 5))
        vbee_bar = ttk.Frame(media_page)
        vbee_bar.pack(fill="x", pady=(0, 5))
        ttk.Label(vbee_bar, text=f"Vbee · {VBEE_VOICE}").pack(side="left")
        self.button(vbee_bar, "Xuất bộ tệp", self.open_vbee_bundle).pack(side="left", padx=6)
        self.button(vbee_bar, "Mở Vbee", lambda: webbrowser.open("https://vbee.vn/")).pack(side="left")
        self.button(vbee_bar, "Nhập bộ tệp", self.import_vbee_bundle).pack(side="left", padx=6)
        self.lines = self.tree(media_page, ("speaker", "line", "state"), ("Người nói", "Lời đọc", "Giọng đã tạo"),
                               (120, 395, 150), 12)
        self.lines.pack(fill="both", expand=True)
        self.lines.bind("<<TreeviewSelect>>", lambda _: self.select_line())
        bar = ttk.Frame(media_page)
        bar.pack(fill="x", pady=6)
        self.button(bar, "Tạo giọng trên máy", self.tts).pack(side="left")
        self.button(bar, "Nhập giọng", self.import_voice).pack(side="left", padx=4)
        self.button(bar, "Nghe lượt lời", self.preview_voice).pack(side="left", padx=2)
        self.button(bar, "Xuất MP4", self.render_video, accent=True).pack(side="left", padx=4)
        self.button(bar, "Xem video", self.open_video).pack(side="left")
        self.line_text = self.text_area(media_page, 4)
        self.line_text.pack(fill="x")
        self.load_stories()
        self.root.after(120, self.poll)

    def button(self, parent, text, action, accent=False, watcher=True):
        widget = ttk.Button(parent, text=text, command=lambda: self.execute(action),
                            style="Accent.TButton" if accent else "TButton")
        if watcher:
            self.clickable.append(widget)
        return widget

    @staticmethod
    def tree(parent, columns, headers, widths, height):
        result = ttk.Treeview(parent, columns=columns, show="headings", selectmode="browse", height=height)
        for key, name, width in zip(columns, headers, widths):
            result.heading(key, text=name)
            result.column(key, width=width, minwidth=48)
        return result

    @staticmethod
    def text_area(parent, height):
        return tk.Text(parent, height=height, wrap="word", font=("Segoe UI", 10), relief="flat",
                       padx=10, pady=8, background="#FFFFFF", foreground=INK, state="disabled")

    @staticmethod
    def set_text(widget, value):
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", value)
        widget.configure(state="disabled")

    def execute(self, action):
        try:
            action()
        except (StoryError, ValueError, OSError) as exc:
            messagebox.showerror("Truyện AI", str(exc), parent=self.root)

    def launch(self, label, action, play=False):
        if self.busy:
            raise StoryError("Một bước đang chạy.")
        self.busy = True
        self.stories.state(["disabled"])
        for widget in self.clickable:
            widget.state(["disabled"])
        self.status_var.set(label)

        def worker():
            try:
                result = action()
            except Exception as exc:
                self.events.put(("error", str(exc)))
            else:
                self.events.put(("play" if play else "done", result))

        threading.Thread(target=worker, name="truyen-ai-worker", daemon=True).start()

    def poll(self):
        try:
            while True:
                kind, content = self.events.get_nowait()
                if kind == "log":
                    self.status_var.set(content)
                    continue
                self.busy = False
                self.stories.state(["!disabled"])
                for widget in self.clickable:
                    widget.state(["!disabled"])
                if kind == "play":
                    self.execute(lambda: self.open_path(content))
                    self.status_var.set("Đã mở mẫu nghe thử.")
                    continue
                self.load_chapters(preserve=True)
                if kind == "error":
                    messagebox.showerror("Truyện AI", content, parent=self.root)
                else:
                    self.status_var.set("Đã hoàn tất bước đang chạy.")
        except Empty:
            pass
        self.root.after(120, self.poll)

    def load_stories(self, chosen=None):
        stories = self.store.stories()
        current = chosen or self.selected_story()
        self.voice_ids = list(available_voices(self.store.project))
        self.voices["values"] = [voice_label(key) for key in self.voice_ids]
        self.story_ids = [story["id"] for story in stories]
        self.stories["values"] = [story["title"] for story in stories]
        if stories:
            self.stories.current(self.story_ids.index(current) if current in self.story_ids else 0)
        else:
            self.story_var.set("")
        self.load_chapters()

    def selected_story(self):
        index = self.stories.current()
        return self.story_ids[index] if 0 <= index < len(self.story_ids) else None

    def load_chapters(self, preserve=False):
        selected = self.chapters.selection()
        self.chapters.delete(*self.chapters.get_children())
        story_id = self.selected_story()
        if story_id:
            for row in self.store.chapters(story_id):
                number = row["number"]
                entry = make_run(self.store, story_id, number, self.config)
                self.chapters.insert("", "end", iid=str(number), values=(f"{number} · {row['title']}", entry.status()))
        rows = self.chapters.get_children()
        if rows:
            target = selected[0] if preserve and selected and selected[0] in rows else rows[0]
            self.chapters.selection_set(target)
        self.select_chapter()

    def select_next(self):
        if not self.selected_story():
            raise StoryError("Chọn một bộ truyện.")
        for row in self.chapters.get_children():
            if self.chapters.item(row, "values")[1] != "Đã xuất video":
                self.chapters.selection_set(row)
                self.chapters.see(row)
                return
        self.status_var.set("Các chương đã nhập đã được xuất video.")

    def select_chapter(self):
        selected = self.chapters.selection()
        story = self.selected_story()
        self.images.delete(*self.images.get_children())
        self.lines.delete(*self.lines.get_children())
        self.plan = None
        self.run = None
        self.set_text(self.script_text, "")
        self.set_text(self.line_text, "")
        self.select_image()
        if not selected or not story:
            self.banner_var.set("Chưa chọn chương")
            return
        run = make_run(self.store, story, int(selected[0]), self.config, lambda text: self.events.put(("log", text)))
        self.run = run
        self.banner_var.set(f"Chương {run.number} · {run.chapter['title']}   |   {run.status()}")
        self.show_voice_info(run)
        script_path, report_path = run.path / "script.json", run.path / "review.json"
        if script_path.exists():
            panels = []
            if report_path.exists():
                for section in read_json(report_path)["sections"]:
                    panels.extend(f"[{issue['severity']}] {section['segment_id']} · {issue['message']}"
                                  for issue in section["issues"])
                if not panels:
                    panels.append("Kiểm định đã lưu · 0 ghi chú.")
            for section in read_json(script_path)["sections"]:
                for scene in section["scenes"]:
                    mode = NARRATIVE_MODES.get(scene.get("narrative_mode"), scene["timeline"])
                    panels.append(f"{section['segment_id']} · {mode} · {scene['title']}\n{scene['shot']}")
                    panels.extend(f"{LINE_KINDS.get(line.get('kind', 'ke'), 'Lời kể')} · {line['speaker']} → "
                                  f"{line['listener'] or 'lời kể'}   {line['text']}"
                                  for line in scene["lines"])
            self.set_text(self.script_text, "\n\n".join(panels))
        if (run.path / "approved.json").exists():
            audio = load_audio(run)
            for line in audio_lines(run):
                current = match_audio(run, audio, line)
                origin = audio.get(line["id"], {}).get("origin", "")
                name = "Tệp nhập"
                if origin.startswith(LOCAL_ORIGINS):
                    name = voice_label(origin.split(":", 1)[1])
                elif origin == VBEE_ORIGIN:
                    name = f"Vbee · {VBEE_VOICE}"
                self.lines.insert("", "end", iid=line["id"],
                                  values=(line["speaker"], line["text"], name if current else "Chờ"))
            try:
                self.plan = run.plan()
            except StoryError:
                return
            for item in run.image_jobs(self.plan):
                self.images.insert("", "end", iid=item["id"], values=(
                    item["title"], {"reference": "Mẫu", "background": "Bối cảnh"}.get(item["kind"], item["id"]),
                    run.job_status(self.plan, item), self.origin_label(item["origin"])))
            if self.images.get_children():
                self.images.selection_set(self.images.get_children()[0])

    def require_run(self):
        if not self.run:
            raise StoryError("Chọn một chương.")
        return self.run

    def current_image(self):
        run = self.require_run()
        selected = self.images.selection()
        if not selected or not self.plan:
            raise StoryError("Chọn một công việc ảnh.")
        return run, run.job(self.plan, selected[0])

    def add_story(self):
        title = simpledialog.askstring("Thêm bộ", "Tên bộ truyện", parent=self.root)
        if not title:
            return
        key = simpledialog.askstring("Thêm bộ", "Mã bộ", initialvalue=slug(title), parent=self.root)
        if not key:
            return
        style = simpledialog.askstring("Tạo hình", "Phong cách và chỉ dẫn hình ảnh của bộ", parent=self.root)
        self.store.add_story(key, title, style or "")
        self.load_stories(key)

    def add_chapter(self):
        story = self.selected_story()
        if not story:
            raise StoryError("Chọn hoặc thêm bộ truyện.")
        filename = filedialog.askopenfilename(parent=self.root, filetypes=[("Văn bản UTF-8", "*.txt *.md"), ("Tất cả", "*.*")])
        if not filename:
            return
        next_number = max((c["number"] for c in self.store.chapters(story)), default=0) + 1
        number = simpledialog.askinteger("Nhập chương", "Số chương", initialvalue=next_number, minvalue=1, parent=self.root)
        if number is None:
            return
        title = simpledialog.askstring("Nhập chương", "Tiêu đề", initialvalue=Path(filename).stem, parent=self.root)
        if not title:
            return
        self.store.add_chapter(story, number, title, Path(filename).read_text(encoding="utf-8-sig"))
        self.load_chapters()
        self.chapters.selection_set(str(number))

    def draft(self):
        run = self.require_run()
        self.tabs.select(0)
        self.launch("Đang dựng kịch bản", run.draft)

    def review(self):
        run = self.require_run()
        self.launch("Đang kiểm định", run.review)

    def prepare(self):
        run = self.require_run()
        path = run.path / "review.json"
        errors = path.exists() and any(issue["severity"] == "error"
                                      for part in read_json(path)["sections"] for issue in part["issues"])
        if errors and not messagebox.askyesno("Duyệt kịch bản", "Còn lỗi trong báo cáo. Bạn đã xem và chấp nhận bản này?",
                                              parent=self.root):
            return

        local_prompts = self.local_prompts.get()

        def action():
            run.approve(accept_errors=bool(errors))
            run.prepare(local_prompts=local_prompts)

        self.tabs.select(1)
        self.launch("Đang chuẩn bị công việc ảnh", action)

    def select_image(self):
        self.preview_imgs.clear()
        self.ref_var.set("")
        for label, text in zip(self.preview_labels, ("Ảnh nhập", "Ảnh mẫu")):
            label.configure(text=text, image="")
        self.set_text(self.prompt_text, "")
        if not self.images.selection() or not self.plan or not self.run:
            return
        run, job = self.current_image()
        self.set_text(self.prompt_text, run.image_request(self.plan, job)["prompt"])
        references = run.reference_paths(self.plan, job)
        self.ref_var.set("Ảnh tham chiếu · " + ", ".join(path.name for path in references) if references else "")
        paths = [run.store.asset(job["file"]) if job["file"] else None, references[0] if references else None]
        for label, path in zip(self.preview_labels, paths):
            if path and path.is_file():
                with Image.open(path) as original:
                    thumbnail = ImageOps.contain(original.convert("RGB"), (285, 150))
                    photo = ImageTk.PhotoImage(thumbnail)
                self.preview_imgs.append(photo)
                label.configure(image=photo)

    def copy_prompt(self):
        run, job = self.current_image()
        self.root.clipboard_clear()
        self.root.clipboard_append(run.image_request(self.plan, job)["prompt"])
        self.status_var.set("Đã sao chép prompt cho " + job["id"])

    def open_image_bundle(self):
        run, job = self.current_image()
        self.open_path(run.export_job(job["id"]))

    def import_picture(self):
        run, job = self.current_image()
        filename = filedialog.askopenfilename(parent=self.root, filetypes=[("Ảnh", "*.png *.jpg *.jpeg *.webp")])
        if filename:
            run.import_image(job["id"], Path(filename), self.image_origins[self.image_origin.get()])
            self.select_chapter()
            self.images.selection_set(job["id"])

    def approve_picture(self):
        run, job = self.current_image()
        run.approve_image(job["id"])
        self.select_chapter()
        self.images.selection_set(job["id"])

    def current_line(self):
        run = self.require_run()
        selected = self.lines.selection()
        if not selected:
            raise StoryError("Chọn một lượt lời.")
        return run, next(line for line in audio_lines(run) if line["id"] == selected[0])

    def select_line(self):
        if self.lines.selection():
            run, line = self.current_line()
            mood = EMOTIONS.get(line.get("emotion", "tu-nhien"), EMOTIONS["tu-nhien"])[0]
            self.set_text(self.line_text, f"{line['id']} · {line['speaker']} · {mood} · nghỉ {line.get('pause_ms', 200)} ms\n"
                          f"{line['text']}")
            self.show_voice_info(run, line["speaker"])

    @staticmethod
    def origin_label(origin):
        if origin == "gemini-apps":
            return "Gemini Apps"
        if origin.startswith("imagegen"):
            return "ImageGen"
        return "Tệp nhập" if origin else "—"

    def selected_voice(self):
        index = self.voices.current()
        if index < 0:
            raise StoryError("Chọn giọng cục bộ. Cài thêm giọng bằng scripts/setup.ps1 -VieNeu.")
        return self.voice_ids[index]

    def show_voice_info(self, run, speaker=""):
        choices = settings(run.store, run.story_id)
        text = "Mặc định của bộ · " + voice_label(choices["default"])
        if speaker:
            text += f"   |   {speaker} · {voice_label(chosen_voice(choices, speaker))}"
        self.voice_info.set(text)
        if (not speaker or self.voices.current() < 0) and choices["default"] in self.voice_ids:
            self.voices.current(self.voice_ids.index(choices["default"]))

    def assign_default_voice(self):
        run = self.require_run()
        set_voice(run.store, run.story_id, self.selected_voice())
        self.show_voice_info(run)
        self.status_var.set("Đã gán giọng mặc định. Bấm Tạo giọng trên máy để cập nhật.")

    def assign_role_voice(self):
        run, line = self.current_line()
        set_voice(run.store, run.story_id, self.selected_voice(), line["speaker"])
        self.show_voice_info(run, line["speaker"])
        self.status_var.set("Đã gán giọng cho " + line["speaker"] + ". Bấm Tạo giọng trên máy để cập nhật.")

    def audition(self):
        voice_id = self.selected_voice()
        if self.run and self.lines.selection():
            _, line = self.current_line()
            text, emotion = line["text"], line.get("emotion", "tu-nhien")
        else:
            text, emotion = AUDITION_TEXT, "tu-nhien"
        path = self.store.project / ".runtime" / "voice-previews" / f"{voice_id}-{digest(text + emotion)[:12]}.wav"
        self.launch("Đang tạo mẫu nghe thử",
                    lambda: preview(self.store.project, voice_id, text, emotion, path), play=True)

    def tts(self):
        run = self.require_run()
        self.launch("Đang tạo giọng tiếng Việt",
                    lambda: synthesize(run, log=lambda text: self.events.put(("log", text))))

    def open_vbee_bundle(self):
        self.open_path(export_vbee(self.require_run()))

    def import_vbee_bundle(self):
        run = self.require_run()
        default = run.path / "vbee"
        folder = filedialog.askdirectory(parent=self.root, initialdir=default if default.is_dir() else run.path)
        if folder:
            self.launch("Đang nhập bộ giọng Vbee", lambda: import_vbee(run, Path(folder)))

    def import_voice(self):
        run, line = self.current_line()
        file = filedialog.askopenfilename(parent=self.root, filetypes=[("Âm thanh", "*.wav *.mp3 *.m4a *.flac *.ogg")])
        if file:
            self.launch("Đang nhập giọng", lambda: import_audio(run, line["id"], Path(file)))

    def preview_voice(self):
        run, line = self.current_line()
        path = match_audio(run, load_audio(run), line)
        if not path:
            raise StoryError("Lượt lời này đang chờ giọng.")
        self.open_path(path)

    def render_video(self):
        run = self.require_run()
        self.launch("Đang xuất video", lambda: render(run, log=lambda text: self.events.put(("log", text))))

    def open_video(self):
        run = self.require_run()
        path = run.path / "published.json"
        if not path.exists():
            raise StoryError("Chương chưa có video xuất.")
        self.open_path(run.store.asset(read_json(path)["video"]))

    def open_chapter(self, name=""):
        self.open_path(self.require_run().path / name)

    @staticmethod
    def open_path(path: Path):
        if not path.exists():
            raise StoryError(f"Chưa có {path.name}.")
        if os.name == "nt":
            os.startfile(path)
        else:
            webbrowser.open(path.resolve().as_uri())
