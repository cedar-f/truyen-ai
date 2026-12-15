"""Version-controlled prompt templates and optional per-chapter text overrides."""
import re
from functools import lru_cache
from pathlib import Path
from string import Template

ROOT = Path(__file__).with_name("prompts") / "flow2"


@lru_cache(maxsize=100)
def _template(path, mtime_ns, size):
    return Template(path.read_text(encoding="utf-8"))


def prompt(template_name, /, **fields):
    path = ROOT / f"{template_name}.md"
    stat = path.stat()
    return _template(path, stat.st_mtime_ns, stat.st_size).substitute(**fields).rstrip()


def chapter_prompt(chapter_dir, role):
    path = Path(chapter_dir) / "prompts" / f"{role}.md"
    return path.read_text(encoding="utf-8-sig").strip() if path.is_file() else ""


def image_prompt_file(chapter_dir, script_hash, tag):
    if not re.fullmatch(r"[a-f0-9]{64}", script_hash) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,139}", tag):
        raise ValueError("Mã phiên bản hoặc mã công việc ảnh không hợp lệ.")
    return Path(chapter_dir) / "prompts" / "images" / script_hash[:16] / f"{tag}.md"
