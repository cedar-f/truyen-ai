"""Project paths, SQLite catalogue and durable file updates."""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import sqlite3
import stat
import sys
import tempfile
import time
import unicodedata
from contextlib import contextmanager
from pathlib import Path
from threading import Lock

from filelock import FileLock, Timeout


class StoryError(RuntimeError):
    """An actionable workflow error."""


def digest(value: str | bytes) -> str:
    if isinstance(value, str):
        value = value.encode("utf-8")
    return hashlib.sha256(value).hexdigest()


def json_text(value) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True)


def read_json(path: Path):
    # Open can also fail transiently while a concurrent process replaces the plan.
    return json.loads(retry_sharing_violation(lambda: path.read_text(encoding="utf-8-sig")))


def retry_sharing_violation(operation):
    for attempt in range(8):
        try:
            return operation()
        except PermissionError as exc:
            # On Windows a concurrent reader can briefly block replacement or deletion.
            code = getattr(exc, "winerror", None)
            transient = code in {5, 32, 33} or (sys.platform == "win32" and code is None and exc.errno == 13)
            if not transient or attempt == 7:
                raise
            time.sleep(min(.4, .02 * 2**attempt))


def write_bytes(path: Path, contents: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, suffix=".tmp", delete=False) as stream:
        temp = Path(stream.name)
        stream.write(contents)
    try:
        retry_sharing_violation(lambda: temp.replace(path))
    finally:
        temp.unlink(missing_ok=True)


def write_json(path: Path, value) -> None:
    write_bytes(path, (json_text(value) + "\n").encode("utf-8"))


def slug(text: str) -> str:
    plain = unicodedata.normalize("NFKD", text.lower().replace("đ", "d"))
    plain = plain.encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "-", plain).strip("-")[:60].rstrip("-")


def character_key(name: str) -> str:
    normalized = " ".join(unicodedata.normalize("NFC", name).casefold().split())
    return f"{slug(name) or 'nhan-vat'}-{digest(normalized)[:8]}"


class Store:
    def __init__(self, project: Path, data: Path | None = None):
        self._image_writers = {}
        self.project = project.resolve()
        self.data = (data or self.project / "data").resolve()
        self.data.mkdir(parents=True, exist_ok=True)
        self.database = self.data / "project.sqlite3"
        with self.db() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS stories (
                    id TEXT PRIMARY KEY, title TEXT NOT NULL, style TEXT NOT NULL,
                    deleted_at REAL, style_baseline TEXT
                );
                CREATE TABLE IF NOT EXISTS chapters (
                    story_id TEXT NOT NULL REFERENCES stories(id),
                    number INTEGER NOT NULL CHECK (number > 0),
                    title TEXT NOT NULL, source_url TEXT NOT NULL,
                    PRIMARY KEY (story_id, number)
                );
                CREATE TABLE IF NOT EXISTS reference_images (
                    story_id TEXT NOT NULL REFERENCES stories(id),
                    character_id TEXT NOT NULL, version INTEGER NOT NULL,
                    name TEXT NOT NULL, file TEXT NOT NULL, origin TEXT NOT NULL,
                    PRIMARY KEY (story_id, character_id, version)
                );
            """)
            db.execute("BEGIN IMMEDIATE")
            columns = {row["name"] for row in db.execute("PRAGMA table_info(stories)")}
            if "deleted_at" not in columns:
                db.execute("ALTER TABLE stories ADD COLUMN deleted_at REAL")
            if "style_baseline" not in columns:
                db.execute("ALTER TABLE stories ADD COLUMN style_baseline TEXT")

    @contextmanager
    def db(self):
        db = sqlite3.connect(self.database, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    @contextmanager
    def lock(self, story_id: str, *, timeout=0):
        self.story(story_id)
        folder = self.story_dir(story_id)
        folder.mkdir(parents=True, exist_ok=True)
        try:
            with FileLock(folder / ".workflow.lock", timeout=timeout):
                self.story(story_id)
                yield
        except Timeout as exc:
            raise StoryError("Bộ truyện đang được xử lý ở một cửa sổ hoặc lệnh khác.") from exc

    @contextmanager
    def image_lock(self, story_id: str):
        # Queue local image writers before starting the cross-process timeout.
        # No network requests or model calls occur inside this critical section.
        with self._image_writers.setdefault(story_id, Lock()), self.lock(story_id, timeout=3):
            yield

    def story_dir(self, story_id: str) -> Path:
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", story_id) or len(story_id) > 60:
            raise StoryError("Mã bộ chỉ gồm chữ thường ASCII, số và dấu gạch nối.")
        return self.data / "stories" / story_id

    def chapter_dir(self, story_id: str, number: int) -> Path:
        if number < 1:
            raise StoryError("Số chương phải lớn hơn 0.")
        return self.story_dir(story_id) / "chapters" / f"{number:03d}"

    def relative(self, path: Path) -> str:
        return path.resolve().relative_to(self.data).as_posix()

    def asset(self, relative: str) -> Path:
        path = (self.data / relative).resolve()
        if not path.is_relative_to(self.data):
            raise StoryError("Đường dẫn tài nguyên phải nằm trong thư mục dữ liệu.")
        return path

    def stories(self) -> list[dict]:
        with self.db() as db:
            return [dict(row) for row in db.execute(
                "SELECT id, title, style, style_baseline FROM stories WHERE deleted_at IS NULL ORDER BY title, id"
            )]

    def story(self, story_id: str) -> dict:
        self.story_dir(story_id)
        with self.db() as db:
            row = db.execute(
                "SELECT id, title, style, style_baseline FROM stories WHERE id = ? AND deleted_at IS NULL", (story_id,),
            ).fetchone()
        if row is None:
            raise StoryError(f"Chưa có bộ truyện {story_id}.")
        return dict(row)

    def chapters(self, story_id: str) -> list[dict]:
        with self.db() as db:
            rows = db.execute("SELECT * FROM chapters WHERE story_id = ? ORDER BY number", (story_id,))
            return [dict(row) for row in rows]

    def chapter(self, story_id: str, number: int) -> dict:
        self.chapter_dir(story_id, number)
        with self.db() as db:
            row = db.execute(
                "SELECT * FROM chapters WHERE story_id = ? AND number = ?", (story_id, number)
            ).fetchone()
        if row is None:
            raise StoryError(f"Bộ {story_id} chưa có chương {number}.")
        return dict(row)

    def add_story(self, story_id: str, title: str, style: str = "") -> str:
        self.story_dir(story_id)
        if not title.strip():
            raise StoryError("Nhập tên bộ truyện.")
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            existing = db.execute("SELECT deleted_at FROM stories WHERE id = ?", (story_id,)).fetchone()
            if existing and existing["deleted_at"] is None:
                raise StoryError(f"Mã bộ {story_id} đã tồn tại.")
            if existing:
                used = {row["id"] for row in db.execute("SELECT id FROM stories")}
                original = story_id
                number = 2
                while story_id in used:
                    suffix = f"-{number}"
                    story_id = original[:60 - len(suffix)].rstrip("-") + suffix
                    number += 1
            db.execute("INSERT INTO stories (id, title, style) VALUES (?, ?, ?)", (story_id, title.strip(), style.strip()))
        return story_id

    def set_style(self, story_id: str, style: str) -> None:
        self.story(story_id)
        with self.lock(story_id), self.db() as db:
            changed = db.execute(
                "UPDATE stories SET style_baseline = COALESCE(style_baseline, style), style = ? "
                "WHERE id = ? AND deleted_at IS NULL",
                (style, story_id),
            )
            if not changed.rowcount:
                raise StoryError("Dự án không còn trong mục lục.")

    def trashed_stories(self) -> list[dict]:
        with self.db() as db:
            rows = db.execute(
                "SELECT id, title, deleted_at, (SELECT COUNT(*) FROM chapters WHERE story_id = stories.id) AS chapters "
                "FROM stories WHERE deleted_at IS NOT NULL ORDER BY deleted_at DESC",
            )
            return [dict(row) for row in rows]

    def trash_story(self, story_id: str) -> None:
        self.story(story_id)
        with self.lock(story_id), self.db() as db:
            changed = db.execute(
                "UPDATE stories SET deleted_at = ? WHERE id = ? AND deleted_at IS NULL", (time.time(), story_id),
            )
            if not changed.rowcount:
                raise StoryError("Dự án không còn trong mục lục.")

    def _trash_row(self, db, story_id, deleted_at):
        row = db.execute("SELECT title, deleted_at FROM stories WHERE id = ?", (story_id,)).fetchone()
        if not row or row["deleted_at"] is None or row["deleted_at"] != deleted_at:
            raise StoryError("Mục này trong Thùng rác đã thay đổi. Nạp lại danh sách.")
        return row

    def _purge_folder(self, story_id: str, deleted_at: float) -> Path:
        return self.data / "_purging" / f"{story_id}-{deleted_at:.6f}"

    def restore_story(self, story_id: str, deleted_at: float) -> dict:
        self.story_dir(story_id)
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            row = self._trash_row(db, story_id, deleted_at)
            if self._purge_folder(story_id, deleted_at).exists():
                raise StoryError("Dự án đang được xóa vĩnh viễn. Hãy tiếp tục xóa trong Thùng rác.")
            normalized = lambda value: unicodedata.normalize("NFKC", value).casefold()
            used = {normalized(item["title"]) for item in db.execute("SELECT title FROM stories WHERE deleted_at IS NULL")}
            original = title = row["title"]
            number = 2
            while normalized(title) in used:
                suffix = f" ({number})"
                title = original[:180 - len(suffix)].rstrip() + suffix
                number += 1
            db.execute("UPDATE stories SET title = ?, deleted_at = NULL WHERE id = ?", (title, story_id))
        return {"id": story_id, "title": title}

    def _check_directory(self, path: Path) -> None:
        if not path.is_relative_to(self.data) or path == self.data or path.resolve() != path:
            raise StoryError("Đường dẫn thư mục dự án không hợp lệ.")
        try:
            info = path.lstat()
        except FileNotFoundError:
            return
        if not stat.S_ISDIR(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise StoryError("Thư mục dự án cần là thư mục cục bộ.")

    def purge_story(self, story_id: str, deleted_at: float) -> None:
        folder = self.story_dir(story_id)
        staging = self._purge_folder(story_id, deleted_at)
        payload = staging / "story"
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            self._trash_row(db, story_id, deleted_at)
            for path in (folder.parent, folder, staging.parent, staging, payload):
                self._check_directory(path)
            if folder.exists():
                try:
                    with FileLock(folder / ".workflow.lock", timeout=0):
                        staging.mkdir(parents=True, exist_ok=True)
                except Timeout as exc:
                    raise StoryError("Dự án đang được dùng trong một lệnh khác.") from exc
                folder.rename(payload)
            if payload.exists():
                shutil.rmtree(payload)
            db.execute("DELETE FROM reference_images WHERE story_id = ?", (story_id,))
            db.execute("DELETE FROM chapters WHERE story_id = ?", (story_id,))
            db.execute("DELETE FROM stories WHERE id = ?", (story_id,))
        if staging.is_dir():
            staging.rmdir()

    def add_chapter(self, story_id: str, number: int, title: str, contents: str, source_url: str = "") -> None:
        directory = self.chapter_dir(story_id, number)
        if not contents.strip() or not title.strip():
            raise StoryError("Chương cần có tiêu đề và văn bản.")
        # Adding a chapter writes its own source. Serialize with catalogue changes in SQLite.
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                active = db.execute("SELECT 1 FROM stories WHERE id = ? AND deleted_at IS NULL", (story_id,)).fetchone()
                if not active:
                    raise StoryError("Dự án không còn trong mục lục.")
                db.execute("INSERT INTO chapters VALUES (?, ?, ?, ?)", (story_id, number, title.strip(), source_url))
            except sqlite3.IntegrityError as exc:
                raise StoryError(f"Chương {number} đã được nhập.") from exc
            write_bytes(directory / "source.txt", (contents.strip() + "\n").encode("utf-8"))

    def references(self, story_id: str) -> dict[str, dict]:
        with self.db() as db:
            rows = db.execute(
                "SELECT * FROM reference_images WHERE story_id = ? ORDER BY version", (story_id,)
            )
            return {row["character_id"]: dict(row) for row in rows}

    def add_reference(self, story_id: str, name: str, file: str, origin: str) -> dict:
        key = character_key(name)
        with self.db() as db:
            latest = db.execute(
                """SELECT version, file FROM reference_images
                   WHERE story_id = ? AND character_id = ? ORDER BY version DESC LIMIT 1""", (story_id, key)
            ).fetchone()
            if latest and latest["file"] == file:
                version = latest["version"]
            else:
                version = latest["version"] + 1 if latest else 1
                db.execute(
                    "INSERT INTO reference_images VALUES (?, ?, ?, ?, ?, ?)",
                    (story_id, key, version, name, file, origin),
                )
        return {"character_id": key, "name": name, "version": version, "file": file, "origin": origin}

    def handoff_record(self, story_id: str, number: int, approval: dict, handoff: dict) -> dict:
        script_hash = approval.get("script_hash", "")
        revision = digest(json_text({
            "story": story_id, "chapter": number, "script_hash": script_hash, "handoff": handoff,
        }))
        return {
            "story": story_id, "chapter": number, "script_hash": script_hash, "revision": revision,
            "approved_at": approval.get("approved_at"),
            "approval_method": approval.get("approval_method", "reviewed"), "handoff": handoff,
        }

    def archive_handoff(self, record: dict) -> None:
        folder = self.chapter_dir(record["story"], record["chapter"])
        path = folder / "versions" / "handoffs" / (record["revision"] + ".json")
        if not path.is_file():
            write_json(path, record)

    def narrative_handoff(self, story_id: str, number: int, *, current=True) -> dict | None:
        folder = self.chapter_dir(story_id, number)
        approved_path = folder / "approved.json"
        try:
            approval = read_json(approved_path)
            script_hash = approval["script_hash"]
            if current and script_hash != digest(json_text(read_json(folder / "script.json"))):
                return None
            handoff = approval.get("narrative_handoff")
            if handoff is None:
                saved = read_json(folder / "narrative-handoff.json")
                if saved["script_hash"] != script_hash:
                    return None
                handoff = saved["handoff"]
            if "approved_at" not in approval:
                approval["approved_at"] = approved_path.stat().st_mtime
        except FileNotFoundError:
            return None
        return self.handoff_record(story_id, number, approval, handoff)

    def handoff_version(self, story_id: str, number: int, revision: str) -> dict:
        if len(revision) != 64 or any(char not in "0123456789abcdef" for char in revision):
            raise StoryError("Chọn phiên bản bàn giao hợp lệ.")
        folder = self.chapter_dir(story_id, number)
        path = folder / "versions" / "handoffs" / (revision + ".json")
        if path.is_file():
            return read_json(path)
        current = self._content_record(story_id, number)
        if current and current["revision"] == revision:
            return current
        raise StoryError("Chưa tìm thấy bản bàn giao này.")

    def awaiting_handoff(self, story_id: str, number: int) -> int | None:
        previous = number - 1
        if previous > 0 and any(chapter["number"] == previous for chapter in self.chapters(story_id)):
            if self._content_record(story_id, previous) is None:
                return previous
        return None

    def _content_record(self, story_id: str, number: int) -> dict | None:
        record = self.narrative_handoff(story_id, number)
        if record:
            return record
        published_path = self.chapter_dir(story_id, number) / "published.json"
        try:
            published = read_json(published_path)
            if published.get("handoff"):
                return self.handoff_record(story_id, number, {
                    "script_hash": published.get("script_hash", ""),
                    "approved_at": published_path.stat().st_mtime,
                    "approval_method": "published",
                }, published["handoff"])
        except FileNotFoundError:
            pass
        return None

    def continuity(self, story_id: str, number: int, excerpt: str = "", *, content_only=False) -> dict:
        reports = []
        for chapter in reversed(self.chapters(story_id)):
            previous = chapter["number"]
            if previous >= number:
                continue
            if content_only:
                record = self._content_record(story_id, previous)
                if record:
                    reports.append((previous, record["handoff"], record))
                continue
            folder = self.chapter_dir(story_id, previous)
            path = folder / "published.json"
            approved_path = folder / "approved.json"
            published = read_json(path) if path.is_file() else {}
            handoff = published.get("handoff")
            narrative = self.narrative_handoff(story_id, previous)
            if narrative:
                published_script = published.get("script_hash")
                if handoff and not published_script and path.stat().st_mtime >= approved_path.stat().st_mtime:
                    published_script = narrative["script_hash"]
                if narrative["script_hash"] != published_script:
                    handoff = narrative["handoff"]
            if handoff:
                reports.append((previous, handoff, None))

        snapshots = reports[0][1]["states"] if reports else []
        keywords = excerpt.casefold()
        matching = [state for state in snapshots if state["name"].casefold() in keywords]
        # Start with the previous chapter, then include relevant older handoffs.
        context_reports, sources = [], []
        for chapter, handoff, record in reports:
            if context_reports and not any(name.casefold() in keywords for name in handoff["characters"]):
                continue
            context_reports.append({
                "chapter": chapter,
                "events": handoff["events"][-5:],
                "open_threads": handoff["open_threads"][-5:],
                "revealed": handoff["revealed"][-5:],
            })
            if record:
                sources.append(record)
            if len(context_reports) == 3:
                break
        result = {"reports": context_reports, "relevant_states": matching, "all_states": snapshots}
        if content_only:
            result["sources"] = sources
        return result

    def handoff_sources(self, story_id: str, sources: list[dict]) -> list[dict]:
        current = {number: self._content_record(story_id, number)
                   for number in {item["chapter"] for item in sources}}
        return [
            {**item, "current_revision": (current[item["chapter"]] or {}).get("revision", ""),
             "stale": item["revision"] != (current[item["chapter"]] or {}).get("revision")}
            for item in sources
        ]
