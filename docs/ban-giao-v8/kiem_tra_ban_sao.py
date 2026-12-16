"""Read-only structural checks for an offline Studio data directory (Python 3.12+)."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys


def tree(root):
    def fail(exc):
        raise exc

    entries = {}
    for path, dirs, files in os.walk(root, onerror=fail):
        for name in dirs + files:
            node = Path(path) / name
            if node.is_symlink() or node.is_junction():
                raise ValueError(f"Không đi qua liên kết: {node.relative_to(root)}")
        for name in files:
            node = Path(path) / name
            if name.endswith((".sqlite3-wal", ".sqlite3-shm", ".sqlite3-journal")):
                raise ValueError(f"Còn tệp phiên SQLite. Xác minh bản sao nhất quán trước: {name}")
            stat = node.stat()
            entries[node.relative_to(root)] = (stat.st_size, stat.st_mtime_ns)
    return entries


def sql(root, rel, tables):
    path = root / rel
    with sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True) as db:
        if list(db.execute("PRAGMA quick_check")) != [("ok",)]:
            raise ValueError(f"quick_check lỗi: {rel}")
        for name in tables:
            # Table names here are fixed by this program.
            db.execute(f'SELECT count(*) FROM "{name}"').fetchone()
        if rel.name == "project.sqlite3":
            return list(db.execute("SELECT story_id, number FROM chapters ORDER BY story_id,number"))
    return []


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify(root, source=None):
    if not root.is_dir():
        raise ValueError("Không tìm thấy thư mục data đích.")
    files = tree(root)
    if Path("project.sqlite3") not in files:
        raise ValueError("Thiếu project.sqlite3. Kiểm tra lại thư mục data.")
    if source is not None:
        if not source.is_dir() or root.is_relative_to(source) or source.is_relative_to(root):
            raise ValueError("Chọn hai cây data riêng, không trùng hay lồng nhau.")
        original = tree(source)
        missing, extra = original.keys() - files.keys(), files.keys() - original.keys()
        if missing or extra:
            raise ValueError(f"Thiếu {len(missing)}, thừa {len(extra)}. Ví dụ: {sorted(missing | extra)[:3]}")
        for rel in sorted(files):
            if files[rel][0] != original[rel][0] or sha(root / rel) != sha(source / rel):
                raise ValueError(f"Khác nội dung: {rel}")
        if tree(source) != original:
            raise ValueError("Nguồn thay đổi trong lúc đối chiếu.")
        print("SHA-256 trùng cho toàn bộ tệp ở hai cây.")
    chapters = sql(root, Path("project.sqlite3"), ("stories", "chapters"))
    for rel in sorted(files):
        if rel.parent.name == "world-bible" and rel.name in {"memory.sqlite3", "source.sqlite3"}:
            tables = ("documents", "facts", "search") if rel.name == "memory.sqlite3" else ("books", "chapters", "passages")
            sql(root, rel, tables)
    warnings = 0

    def read(path):
        return json.loads(path.read_text(encoding="utf-8-sig")) if path.is_file() else {}

    def asset(name):
        if not isinstance(name, str) or not name.strip() or Path(name).is_absolute():
            raise ValueError("Đường dẫn tài sản không hợp lệ.")
        path = (root / name).resolve()
        if not path.is_relative_to(root) or not path.is_file() or not path.stat().st_size:
            raise ValueError(f"Tài sản thiếu, trống hoặc ngoài data: {name}")

    for story, number in chapters:
        folder = (root / "stories" / story / "chapters" / f"{number:03d}").resolve()
        if not folder.is_relative_to(root) or not (folder / "source.txt").is_file():
            raise ValueError(f"Thiếu nguồn hoặc sai đường dẫn: {story} / {number}")
        script = read(folder / "script.json")
        approval = read(folder / "approved.json")
        plan = read(folder / "image-jobs.json")
        revision = hashlib.sha256(json.dumps(script, ensure_ascii=False, indent=2, sort_keys=True).encode()).hexdigest()
        for name, record in (("approved", approval), ("plan", plan), ("review", read(folder / "review.json")),
                             ("handoff", read(folder / "narrative-handoff.json"))):
            if record and (not script or record.get("script_hash") != revision):
                print(f"CẦN XEM {story} / {number} · {name} thuộc phiên bản khác.")
                warnings += 1
        for row in [*plan.get("jobs", []), *plan.get("background_jobs", {}).values(),
                    *plan.get("references", {}).values(), *plan.get("reader_edits", []),
                    *read(folder / "audio.json").values()]:
            if row.get("file"):
                asset(row["file"])
            elif row.get("approved"):
                raise ValueError(f"Thiếu tệp mục đã duyệt: {story} / {number}")
        for name in ("published.json", "studio/candidate.json"):
            video = read(folder / name)
            if video:
                asset(video.get("video"))
                asset(video.get("subtitles"))
        print(f"{story} / {number} · {len(script.get('sections', []))} đoạn · {len(plan.get('jobs', []))} mục trong jobs")
    if tree(root) != files:
        raise ValueError("Đích thay đổi trong lúc kiểm tra.")
    print(f"Đã kiểm tra {len(files)} tệp, {len(chapters)} chương, {warnings} mục cần xem.")
    return 2 if warnings else 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Chỉ dùng trên bản sao đã dừng ghi. Không mở Studio trong lúc kiểm tra.")
    parser.add_argument("data", type=Path)
    parser.add_argument("--source", type=Path, help="Đối chiếu với toàn bộ cây data nguồn đã dừng.")
    args = parser.parse_args()
    try:
        sys.exit(verify(args.data.resolve(), args.source.resolve() if args.source else None))
    except (OSError, ValueError, sqlite3.Error, TypeError, AttributeError, KeyError) as exc:
        print(f"DỪNG · {exc}", file=sys.stderr)
        sys.exit(1)
