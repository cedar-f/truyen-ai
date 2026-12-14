"""A versioned, story-local reference for drawing style, separate from the cast."""
from hashlib import sha256

from PIL import Image, UnidentifiedImageError

from .store import StoryError, read_json, write_bytes, write_json


def _record(run):
    return run.store.story_dir(run.story_id) / "studio" / "style-reference.json"


def load_style(run):
    record = _record(run)
    return read_json(record) if record.is_file() else None


def style_hash(run):
    return (load_style(run) or {}).get("version", "")


def set_style_reference(run, source, *, character=""):
    if character:
        from .design_library import chapter_cast
        if character not in chapter_cast(run):
            raise StoryError("Chọn nhân vật có trong chương để gắn ảnh gốc.")
    with run.store.lock(run.story_id, timeout=3):
        path = _record(run)
        if source is None:
            path.unlink(missing_ok=True)
            return
        try:
            with Image.open(source) as image:
                suffix = {"PNG": ".png", "JPEG": ".jpg", "WEBP": ".webp"}.get(image.format)
                if not suffix or image.width * image.height > 40000000 or image.is_animated:
                    raise StoryError("Chọn ảnh tĩnh PNG, JPEG hoặc WebP tối đa 40 triệu điểm ảnh.")
                image.load()
        except (OSError, UnidentifiedImageError, Image.DecompressionBombError) as exc:
            raise StoryError("Không đọc được ảnh mẫu nét vẽ.") from exc
        data = source.read_bytes()
        version = sha256(data).hexdigest()
        destination = path.parent.parent / "design-assets" / ("style-" + version[:20] + suffix)
        write_bytes(destination, data)
        write_json(path, {**({"identity": character} if character else {}), "role": "style", "name": "Phong cách nét vẽ",
                          "file": run.store.relative(destination), "version": version})
