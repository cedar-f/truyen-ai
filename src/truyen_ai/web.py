"""Loopback HTTP interface for Truyện AI Studio."""
from __future__ import annotations

import json
import logging
import math
import mimetypes
import re
import secrets
import tempfile
import webbrowser
from email.parser import BytesParser
from email.policy import default as email_policy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

from .store import StoryError
from .design_library import save_profile, upload_board
from .lora_library import CHUNK_BYTES, MAX_BYTES, LoraLibrary
from . import style_trials
from .lora_training import MAX_IMAGE_BYTES, MAX_IMAGES, MAX_UPLOAD_BYTES
from .providers.vast import quote_vast
from .visual_prompts import language_profile, save_language_profile
from .studio import Studio
from .studio_flow import FLOW_ACTIONS, text

STATIC_ROOT = Path(__file__).with_name("web_ui")
MEDIA_TYPES = {
    ".mp4": "video/mp4", ".srt": "application/x-subrip", ".png": "image/png",
    ".webp": "image/webp", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
    ".wav": "audio/wav", ".mp3": "audio/mpeg", ".m4a": "audio/mp4",
    ".ogg": "audio/ogg", ".zip": "application/zip",
}
STATIC = {
    "/": "index.html", "/app.css": "app.css", "/app.js": "app.js",
    "/panels.js": "panels.js", "/editors.js": "editors.js", "/usage.js": "usage.js", "/visual_design.js": "visual_design.js",
}
IMAGE_TYPES = {".png", ".webp", ".jpg", ".jpeg"}
UPLOAD_TYPES = {"image": IMAGE_TYPES, "design-board": IMAGE_TYPES, "shot-layout": IMAGE_TYPES,
                "audio": {".wav", ".mp3", ".m4a", ".ogg"}}
CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; media-src 'self' blob:; object-src 'none'; "
    "base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
)


class StudioHTTP(ThreadingHTTPServer):
    def __init__(self, studio: Studio, port: int, open_browser=False):
        super().__init__(("127.0.0.1", port), StudioHandler)
        self.studio = studio
        self.token = secrets.token_urlsafe(32)
        self.hosts = {f"{host}:{self.server_port}" for host in ("127.0.0.1", "localhost")}
        self.url = f"http://127.0.0.1:{self.server_port}/"
        self.open_browser = open_browser


class StudioHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, format, *args) -> None:
        if len(args) >= 2 and str(args[1]).startswith("5"):
            super().log_message(format, *args)

    def _auth(self, mutation=False) -> bool:
        host = self.headers.get("Host")
        origin = self.headers.get("Origin")
        token = self.headers.get("X-Studio-Token", "")
        valid = host in self.server.hosts and (not origin or origin == f"http://{host}")
        if mutation:
            valid = valid and secrets.compare_digest(token, self.server.token)
        return valid

    def _headers(self, status, mime, length, extra=None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(length))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", CSP)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        for key, value in (extra or {}).items():
            self.send_header(key, value)
        self.end_headers()

    def _bytes(self, data: bytes, mime: str, status=200) -> None:
        self._headers(status, mime, len(data))
        if self.command != "HEAD":
            self.wfile.write(data)

    def _json(self, data, status=200) -> None:
        self._bytes(json.dumps(data, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8", status)

    def _file(self, path: Path, mime: str) -> None:
        if not path.is_file():
            self._json({"error": "Không tìm thấy tệp."}, 404)
            return
        size = path.stat().st_size
        span = self.headers.get("Range")
        first, last = 0, max(0, size - 1)
        status, extra = 200, {"Accept-Ranges": "bytes"}
        if span:
            match = re.fullmatch(r"bytes=(\d{0,16})-(\d{0,16})", span.strip())
            if not match or not any(match.groups()) or not size:
                self._headers(416, mime, 0, {"Content-Range": f"bytes */{size}"})
                return
            start, end = match.groups()
            if start:
                first = int(start)
                last = min(last, int(end)) if end else last
            else:
                first = max(0, size - int(end))
            if not 0 <= first <= last < size:
                self._headers(416, mime, 0, {"Content-Range": f"bytes */{size}"})
                return
            status = 206
            extra["Content-Range"] = f"bytes {first}-{last}/{size}"
        length = last - first + 1 if size else 0
        self._headers(status, mime, length, extra)
        if self.command == "HEAD":
            return
        with path.open("rb") as source:
            source.seek(first)
            while length:
                chunk = source.read(min(256 * 1024, length))
                if not chunk:
                    break
                self.wfile.write(chunk)
                length -= len(chunk)

    def _body(self, limit: int) -> bytes:
        size = int(self.headers.get("Content-Length", "-1"))
        if not 0 <= size <= limit:
            self.close_connection = True
            raise StoryError("Tệp hoặc yêu cầu vượt quá dung lượng cho phép.")
        return self.rfile.read(size)

    def do_HEAD(self) -> None:
        self.do_GET()

    def do_GET(self) -> None:
        self._safe(self._get)

    def do_POST(self) -> None:
        self._safe(self._post, mutation=True)

    def _safe(self, handler, mutation=False) -> None:
        try:
            if not self._auth(mutation):
                self.close_connection = True
                self._json({"error": "Mở Studio qua địa chỉ nội bộ được in khi khởi động."}, 403)
                return
            url = urlsplit(self.path)
            query = {key: values[0] for key, values in parse_qs(url.query).items()}
            handler(unquote(url.path), query)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass
        except (StoryError, ValueError, TypeError, UnicodeError) as exc:
            self._json({"error": str(exc)}, 400)
        except OSError:
            self._json({"error": "Không đọc hoặc ghi được tệp. Thử lại sau khi đóng tệp đang dùng."}, 409)
        except Exception:
            logging.exception("Unhandled Studio request")
            self._json({"error": "Studio gặp lỗi. Xem cửa sổ chạy Studio để biết chi tiết."}, 500)

    def _run(self, parameters):
        return self.server.studio.chapter(parameters.get("story", ""), int(parameters.get("chapter", 0)))

    def _get(self, route: str, query: dict) -> None:
        studio = self.server.studio
        if route in STATIC:
            source = STATIC_ROOT / STATIC[route]
            mime = mimetypes.guess_type(source.name)[0] or "text/plain"
            self._bytes(source.read_bytes(), mime + "; charset=utf-8")
        elif route.startswith("/media/"):
            source = studio.store.asset(route.removeprefix("/media/"))
            parts = source.relative_to(studio.store.data).parts
            if len(parts) >= 3 and parts[0] == "stories":
                try:
                    studio.store.story(parts[1])
                except StoryError:
                    self._json({"error": "Không tìm thấy tệp."}, 404)
                    return
            elif parts[:2] != ("_studio", "previews"):
                self._json({"error": "Không tìm thấy tệp."}, 404)
                return
            suffix = source.suffix.lower()
            if suffix not in MEDIA_TYPES:
                self._json({"error": "Loại tệp này chưa hỗ trợ xem trực tiếp."}, 404)
            elif suffix == ".srt" and query.get("vtt") and source.is_file():
                srt = source.read_text(encoding="utf-8-sig")
                value = re.sub(r"(\d\d:\d\d:\d\d),(\d{3})", r"\1.\2", srt)
                self._bytes(("WEBVTT\n\n" + value).encode("utf-8"), "text/vtt; charset=utf-8")
            else:
                self._file(source, MEDIA_TYPES[suffix])
        elif route == "/api/bootstrap":
            self._json({**studio.catalogue(), "token": self.server.token})
        elif route == "/api/trash":
            self._json(studio.store.trashed_stories())
        elif route == "/api/video-trash":
            self._json(studio.trashed_videos())
        elif route == "/api/active-jobs":
            self._json(studio.jobs.running())
        elif route == "/api/usage":
            self._json(studio.usage.list(query))
        elif route == "/api/usage-calls":
            self._json(studio.usage.calls(query.get("id", "")))
        elif route == "/api/shot-brief":
            self._json(self._run(query).shot_brief(query.get("id", "")))
        elif route == "/api/view":
            self._json(studio.view(query.get("story", ""), int(query.get("chapter", 0)), query.get("chatId", "")))
        elif route == "/api/library":
            self._json(studio.videos(query.get("story", "")))
        elif route == "/api/job":
            self._json(studio.jobs.get(query.get("id", "")))
        elif route == "/api/events":
            self._events(self._run(query))
        elif route == "/api/vast/runs":
            story = query.get("story", "")
            rows = studio.gpu_journal.history()
            self._json([row for row in rows if not story or row["story"] == story][:30])
        elif route == "/api/vast/settings":
            self._json(studio.get_image_settings(query.get("story", "")))
        elif route == "/api/vast/control":
            self._json(studio.gpu_worker.control.view())
        elif route == "/api/series-language":
            self._json(language_profile(studio._story(query.get("story", ""))))
        elif route == "/api/lora":
            self._json(studio.lora_view(query.get("story", ""), int(query.get("chapter", 0))))
        elif route == "/api/gemini/account":
            self._json(studio.gemini.account(refresh=bool(query.get("refresh"))))
        elif route == "/api/gemini/models":
            self._json(studio.gemini.model_list(refresh=bool(query.get("refresh"))))
        elif route == "/api/account":
            self._json(studio.provider.account(refresh=bool(query.get("refresh"))))
        elif route == "/api/models":
            account = studio.provider.status()
            self._json(studio.provider.model_list() if account["state"] == "connected" else [])
        else:
            self._json({"error": "Không tìm thấy trang."}, 404)

    def _events(self, run) -> None:
        if self.command == "HEAD":
            self._bytes(b"", "text/event-stream; charset=utf-8")
            return
        self.close_connection = True
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "close")
        self.end_headers()
        for updates in self.server.studio.jobs.events(run.story_id, run.number):
            event = "data: " + json.dumps(updates, ensure_ascii=False) if updates else ": keepalive"
            self.wfile.write((event + "\n\n").encode("utf-8"))
            self.wfile.flush()

    def _post(self, route, query) -> None:
        studio = self.server.studio
        if route == "/api/lora/train":
            self.close_connection = True
            body, images = self._lora_training_form()
            self._json(studio.start_lora_training(query.get("story", ""), body, images))
            return
        if route == "/api/lora/upload":
            self.close_connection = True
            size = int(self.headers.get("Content-Length", "-1"))
            filename = Path(query.get("filename", ""))
            if not 0 < size <= MAX_BYTES or filename.suffix.lower() != ".safetensors":
                raise StoryError("Chọn file LoRA .safetensors, tối đa 2 GiB.")
            library = LoraLibrary(studio.store, query.get("story", ""))
            binding = library.binding(query, filename.stem)

            def chunks():
                remaining = size
                while remaining:
                    block = self.rfile.read(min(remaining, CHUNK_BYTES))
                    if not block:
                        raise StoryError("File LoRA tải lên chưa đầy đủ.")
                    remaining -= len(block)
                    yield block

            row = library.import_file(chunks(), binding)
            if query.get("enable") == "1":
                try:
                    with studio.jobs.while_idle(library.story, include_images=True):
                        library.approve(row["id"], True)
                except StoryError as exc:
                    row = {**row, "activationError": str(exc)}
                else:
                    row = {**row, "approved": True}
            self._json(row)
            return
        if route == "/api/upload":
            kind = query.get("kind")
            suffix = Path(query.get("name", "")).suffix.lower()
            if suffix not in UPLOAD_TYPES.get(kind, set()):
                self.close_connection = True
                raise StoryError("Chọn đúng định dạng ảnh hoặc âm thanh.")
            content = self._body(48 * 1024 * 1024)
            with tempfile.TemporaryDirectory(prefix="truyen-ai-upload-") as folder:
                path = Path(folder) / ("input" + suffix)
                path.write_bytes(content)
                run = self._run(query)
                if kind == "design-board":
                    with studio.jobs.while_idle(run.story_id, all_jobs=True):
                        upload_board(run, text(query.get("id", ""), 140, "Mã nhân vật"),
                                     query.get("board", ""), path, int(query.get("revision", 0)))
                elif kind == "shot-layout":
                    with studio.jobs.while_idle(run.story_id, include_images=True):
                        run.save_shot_layout(text(query.get("id", ""), 100, "Mã khung"),
                                             text(query.get("revision", ""), 64, "Phiên bản"), path)
                else:
                    studio.upload(run, kind, query.get("id", ""), path, query.get("origin", ""),
                                  revision=query.get("revision", ""))
            self._json({"ok": True})
            return
        body = json.loads(self._body(6 * 1024 * 1024).decode("utf-8"))
        if not isinstance(body, dict):
            raise StoryError("Yêu cầu cần là một đối tượng JSON.")
        value = self._apply(route, body)
        if value is None:
            value = {"ok": True}
        self._json(value)

    def _lora_training_form(self):
        if self.headers.get_content_type() != "multipart/form-data":
            raise StoryError("Mở Thư viện LoRA để gửi bộ ảnh train.")
        header = ("Content-Type: " + self.headers["Content-Type"] + "\r\n\r\n").encode("ascii")
        form = BytesParser(policy=email_policy).parsebytes(header + self._body(MAX_UPLOAD_BYTES))
        if form.defects or not form.is_multipart():
            raise StoryError("Chưa đọc được bộ ảnh train gửi từ Studio.")
        values, images = {}, []
        for part in form.iter_parts():
            field = part.get_param("name", header="content-disposition")
            content = part.get_payload(decode=True)
            if not isinstance(content, bytes):
                raise StoryError("Dữ liệu train phải gồm ảnh và các trường trong Studio.")
            if field == "photos":
                if not content and not part.get_filename():
                    continue
                if not 0 < len(content) <= MAX_IMAGE_BYTES or len(images) == MAX_IMAGES:
                    raise StoryError(f"Chọn tối đa {MAX_IMAGES} ảnh train, mỗi ảnh tối đa 12 MiB.")
                images.append(content)
            elif field in {"character", "steps", "minutes", "autoEnable"} and field not in values and len(content) <= 512:
                values[field] = content.decode("utf-8")
            else:
                raise StoryError("Có trường chưa hợp lệ trong biểu mẫu train LoRA.")
        values["steps"] = int(values.get("steps", 0))
        values["minutes"] = int(values.get("minutes", 0))
        values["autoEnable"] = values.get("autoEnable") == "1"
        return values, images

    def _apply(self, route, body):
        studio = self.server.studio
        story = text(body.get("story", ""), 60, "Mã bộ")
        if route == "/api/vast/offers":
            return quote_vast(body)
        if route == "/api/vast/settings":
            return studio.set_image_settings(story, body.get("settings", {}))
        if route == "/api/vast/idle":
            return studio.gpu_worker.control.configure(body.get("enabled"), body.get("minutes"))
        if route == "/api/vast/force-destroy":
            studio.gpu_worker.control.force()
            return {"ok": True}
        if route == "/api/series-language":
            with studio.jobs.while_idle(story, include_images=True):
                return save_language_profile(studio._story(story), body.get("language", {}))
        if route == "/api/lora/collect":
            return studio.start_lora_collection(story, int(body.get("chapter", 0)), body)
        if route == "/api/lora/style-trial":
            return style_trials.start(studio, story, int(body.get("chapter", 0)), body)
        if route == "/api/lora/style-approve":
            with studio.jobs.while_idle(story, all_jobs=True):
                LoraLibrary(studio.store, story).approve_style(
                    text(body.get("id", ""), 24, "Style LoRA"), body.get("mode"), body.get("trial"), body.get("strength"))
            return {"ok": True}
        if route == "/api/lora/style-attach":
            with studio.jobs.while_idle(story, all_jobs=True):
                return LoraLibrary(studio.store, story).attach_style(
                    text(body.get("source", ""), 60, "Bộ truyện nguồn"), text(body.get("id", ""), 24, "Style LoRA"))
        if route == "/api/lora/approve":
            if type(body.get("enabled")) is not bool:
                raise StoryError("Chọn bật hoặc tắt bản LoRA.")
            with studio.jobs.while_idle(story, include_images=True):
                LoraLibrary(studio.store, story).approve(text(body.get("id", ""), 40, "Mã LoRA"), body["enabled"])
            return
        if route == "/api/vast/recover":
            studio.gpu_journal.recover()
            return {"ok": True}
        if route == "/api/gemini/login":
            return studio.gemini.login()
        if route == "/api/login":
            return {"url": studio.provider.login()}
        if route == "/api/project":
            story_id = studio.store.add_story(story, text(body.get("title", ""), 180, "Tên bộ"),
                                              text(body.get("style", ""), 5000, "Phong cách"))
            return {"id": story_id}
        if route == "/api/project-style":
            studio.set_style(story, text(body.get("style", ""), 5000, "Phong cách hình ảnh"))
            return
        if route == "/api/project-trash":
            studio.trash_project(story)
            return
        if route in {"/api/project-restore", "/api/project-purge"}:
            deleted_at = body.get("deletedAt")
            if type(deleted_at) not in (int, float) or not 0 < deleted_at < math.inf:
                raise StoryError("Chọn mục cần xử lý trong Thùng rác.")
            if route == "/api/project-restore":
                return studio.restore_project(story, deleted_at)
            studio.purge_project(story, deleted_at)
            return
        if route == "/api/chapter":
            studio.store.add_chapter(story, int(body.get("chapter", 0)), text(body.get("title", ""), 180, "Tên chương"),
                                     text(body.get("source", ""), 2000000, "Văn bản"),
                                     text(body.get("sourceUrl", ""), 1200, "Nguồn"))
            return
        if route == "/api/flow":
            return studio.set_flow(story, body.get("scope", ""), body.get("flow", {}))
        if route == "/api/settings":
            return studio.set_defaults(story, body.get("settings", {}))
        if route == "/api/run":
            return studio.start_flow(story, body.get("chapter", 0), body)
        if route in {"/api/video-trash", "/api/video-restore"}:
            return {"count": studio.update_video_trash(story, body.get("videos"), restore=route == "/api/video-restore")}
        if route == "/api/job-control":
            return studio.jobs.control(story, int(body.get("chapter", 0)),
                                       text(body.get("id", ""), 40, "Lượt chạy"), body.get("mode", ""))
        run = self._run(body)
        if route == "/api/chat":
            return studio.start_chat(run, body)
        if route == "/api/design-research":
            return studio.start_research(run, text(body.get("character", ""), 140, "Mã nhân vật"),
                                         refresh=body.get("refresh") is True)
        if route == "/api/design-profile":
            with studio.jobs.while_idle(story, all_jobs=True):
                return save_profile(run, text(body.get("character", ""), 140, "Mã nhân vật"),
                                    body.get("profile", {}), int(body.get("version", 0)))
        if route == "/api/shot-brief":
            with studio.jobs.while_idle(story, all_jobs=True):
                run.save_shot_brief(
                    text(body.get("id", ""), 100, "Mã khung"), text(body.get("revision", ""), 64, "Phiên bản"),
                    shot=text(body.get("shot", ""), 6000, "Chỉ dẫn khung"),
                    panel=body.get("panel", "regular"), landmarks=body.get("landmarks", []),
                    recall_id=body.get("recallId", ""), recall_mode=body.get("recallMode", ""),
                    use_design=body.get("useDesign") is True, equipment=body.get("equipment"),
                    routing=body.get("routing"),
                )
                return
        if route == "/api/background-landmarks":
            with studio.jobs.while_idle(story, all_jobs=True):
                run.save_landmarks(text(body.get("id", ""), 100, "Mã cảnh"),
                                   text(body.get("revision", ""), 64, "Phiên bản"),
                                   text(body.get("landmarks", ""), 18000, "Mặt bằng"))
                return
        if route == "/api/chat-create":
            return studio.create_chat(run)
        if route == "/api/chat-delete":
            studio.delete_chat(run, text(body.get("chatId", ""), 32, "Cuộc chat"))
            return
        if route == "/api/audition":
            return studio.audition(run, body)
        if route == "/api/voice":
            studio.assign_voice(run, body.get("voice", ""), body.get("speaker", ""))
            return
        if route == "/api/bundle":
            return studio.export_bundle(run, text(body.get("id", ""), 100, "Mã công việc"))
        if route == "/api/image-reference":
            name = text(body.get("name", ""), 120, "Tên nhân vật")
            prompt = text(body.get("prompt", ""), 24000, "Prompt ảnh")
            with studio.jobs.while_idle(story):
                return {"id": run.add_reference_job(name, prompt)}
        if route == "/api/image-generate":
            return studio.start_image(run, text(body.get("id", ""), 100, "Mã công việc"),
                                      text(body.get("revision", ""), 64, "Phiên bản công việc ảnh"),
                                      repair=text(body.get("repair", ""), 24000, "Prompt sửa"), region=body.get("region"))
        if route == "/api/shot-layout-remove":
            with studio.jobs.while_idle(run.story_id, include_images=True):
                run.save_shot_layout(text(body.get("id", ""), 100, "Mã khung"),
                                     text(body.get("revision", ""), 64, "Phiên bản"), None)
            return
        if route == "/api/image-exec":
            studio.set_image_execution(run, text(body.get("id", ""), 100, "Mã ảnh"),
                                       text(body.get("revision", ""), 64, "Phiên bản"), body.get("execution"))
            return
        if route in {"/api/image-audit", "/api/image-upscale"}:
            return studio.start_image_audit(run, text(body.get("id", ""), 100, "Mã công việc"),
                                            text(body.get("revision", ""), 64, "Phiên bản công việc ảnh"),
                                            upscale=route == "/api/image-upscale")
        if route == "/api/scene-group":
            return {"id": studio.edit_scene_group(
                run, text(body.get("id", ""), 60, "Mã cảnh"), text(body.get("revision", ""), 64, "Phiên bản cảnh"),
                text(body.get("variant", ""), 100, "Tên biến thể"), text(body.get("staging", ""), 4500, "Bố trí cảnh"),
                text(body.get("splitAt", ""), 60, "Khung mở cảnh mới"),
            )}
        if route in {"/api/image-run-all", "/api/image-approve-all"}:
            kind = text(body.get("kind", ""), 12, "Loại ảnh")
            revisions = body.get("revisions")
            if route == "/api/image-run-all":
                return studio.start_image_batch(run, kind, revisions)
            return {"approved": studio.approve_image_batch(run, kind, revisions)}
        if route == "/api/source":
            changed = studio.update_source(run, text(body.get("source", ""), 2000000, "Văn bản"),
                                           text(body.get("revision", ""), 64, "Phiên bản"))
            return {"changed": changed}
        if route == "/api/script-approve-manual":
            studio.approve_script_manually(run, text(body.get("scriptRevision", ""), 64, "Phiên bản kịch bản"))
            return
        if route in {"/api/script-repairs", "/api/script-repairs-apply"}:
            revision = text(body.get("reviewRevision", ""), 64, "Báo cáo kiểm định")
            if route == "/api/script-repairs":
                return {"job": studio.start_script_repairs(
                    run, revision, text(body.get("sceneId", ""), 40, "Cảnh"), issue_number=body.get("issueNumber"),
                    guidance=text(body.get("guidance", ""), 4000, "Hướng dẫn sửa"), scene_draft=body.get("sceneDraft"),
                )}
            return {"changed": studio.apply_script_repairs(run, revision, body.get("fixes"))}
        if route == "/api/script":
            revision = text(body["revision"], 64, "Phiên bản") if "revision" in body else None
            return {"changed": studio.update_script(run, body.get("script"), revision)}
        if route == "/api/script-preview":
            revision = text(body.get("revision", ""), 64, "Phiên bản")
            return {"changed": studio.update_script_preview(run, body.get("script"), revision)}

        studio.jobs.ensure_idle(story)
        if route == "/api/confirm":
            scope = body.get("scope", "")
            if scope not in FLOW_ACTIONS:
                raise StoryError("Chọn Flow 1 hoặc Flow 2.")
            accept_errors = body.get("acceptErrors", False)
            if not isinstance(accept_errors, bool):
                raise StoryError("Giá trị xác nhận lỗi cần là đúng hoặc sai.")
            studio.confirm(
                run, scope, body.get("id", ""), revision=text(body.get("revision", ""), 64, "Phiên bản"),
                review_revision=text(body.get("reviewRevision", ""), 64, "Báo cáo kiểm định"),
                accept_errors=accept_errors,
            )
        elif route == "/api/image-prompt":
            with studio.jobs.while_idle(story, include_images=True):
                run.edit_image_prompt(text(body.get("id", ""), 100, "Mã công việc"),
                                      text(body.get("prompt", ""), 24000, "Prompt"),
                                      expected_revision=text(body.get("revision", ""), 64, "Phiên bản công việc ảnh"))
        elif route == "/api/image-approve":
            with studio.jobs.while_idle(story, include_images=True):
                run.approve_image(text(body.get("id", ""), 100, "Mã công việc"),
                                  expected_revision=text(body.get("revision", ""), 64, "Phiên bản công việc ảnh"))
            studio.release_completed_images(run)
        else:
            raise StoryError("Không tìm thấy thao tác.")


def serve(store, config) -> None:
    if not 0 <= config.port <= 65535:
        raise StoryError("Chọn cổng từ 0 đến 65535.")
    studio = Studio(store, config)
    with StudioHTTP(studio, config.port, config.open) as server:
        print(f"Truyện AI Studio · {server.url}", flush=True)
        if server.open_browser:
            webbrowser.open(server.url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            if not studio.jobs.shutdown():
                print("Một số job đang dừng. Kiểm tra Nhật ký GPU khi mở lại Studio.", flush=True)
            try:
                studio.gpu_worker.control.close_parked()
            finally:
                studio.provider.close()
