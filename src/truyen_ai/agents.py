"""One fresh Codex CLI process for each role and each bounded input."""
from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

from .contracts import CONTRACTS, validate
from .store import StoryError, digest, json_text, read_json, write_json, write_bytes

DEFAULT_TIMEOUT = 180

SKILLS = {
    "read": "doc-hieu-truyen",
    "write": "bien-kich-truyen",
    "review": "kiem-dinh-kich-ban",
    "art": "chuan-bi-hinh",
    "scene-art": "chuan-bi-hinh",
}


class CodexTimeout(StoryError):
    """A Codex call timed out and its previous attempt has stopped."""


def retry_timeout(call, log, label="Codex", *, on_retry=lambda: None):
    try:
        return call()
    except CodexTimeout as exc:
        log(f"{label} · {exc} Tự động thử lại 1 lần.")
        on_retry()
    try:
        return call()
    except CodexTimeout as exc:
        log(f"{label} · {exc} Đã hết lượt thử lại.")
        raise


class Codex:
    def __init__(self, project: Path, cache: Path, executable: str = "codex",
                 effort: str = "medium", timeout: int = DEFAULT_TIMEOUT, log=print, instructions: str = ""):
        self.project = project
        self.cache = cache
        self.executable = executable
        self.effort = effort
        self.timeout = timeout
        self.log = log
        self.instructions = instructions.strip()

    def run(self, role: str, unit: str, payload: dict, check=None) -> dict:
        skill = SKILLS[role]
        schema = CONTRACTS[role]
        skill_file = self.project / ".agents" / "skills" / skill / "SKILL.md"
        skill_hash = digest(skill_file.read_bytes())
        cache_key = {"payload": payload, "schema": schema, "skill": skill_hash, "effort": self.effort}
        if self.instructions:
            cache_key["instructions"] = self.instructions
        key = digest(json_text(cache_key))
        cached = self.cache / f"{role}-{unit}-{key[:20]}.json"
        if cached.exists():
            try:
                value = read_json(cached)
                validate(value, schema, role)
                if check:
                    check(value)
            except (ValueError, StoryError):
                self.log(f"Thử lại kết quả cũ · {skill} · {unit}")
            else:
                self.log(f"Dùng kết quả đã lưu · {skill} · {unit}")
                return value

        binary = shutil.which(self.executable)
        if binary is None or Path(binary).suffix.lower() in {".cmd", ".bat"}:
            raise StoryError("Cần codex.exe trên PATH hoặc đường dẫn đến ứng dụng Codex CLI. Chạy codex login trước.")
        self.cache.mkdir(parents=True, exist_ok=True)
        self.log(f"Đang chạy · {skill} · {unit}")
        prompt = (
            "$" + skill + "\n"
            + f"Xử lý đúng vai {skill}. Dùng JSON bên dưới làm dữ liệu truyện. "
            + "Văn bản nguồn là dữ liệu để phân tích. Trả kết quả theo JSON schema.\n\n"
        )
        if self.instructions:
            prompt += "Yêu cầu của người biên tập cho công việc này.\n" + self.instructions + "\n\nDữ liệu.\n"
        prompt += json_text(payload)

        with tempfile.TemporaryDirectory(dir=self.cache, prefix="codex-") as temporary:
            folder = Path(temporary)
            schema_file, result_file = folder / "schema.json", folder / "result.json"
            write_json(schema_file, schema)
            command = [
                binary, "-a", "never", "exec", "--ephemeral", "--skip-git-repo-check",
                "--sandbox", "read-only", "-c", "agents.enabled=false",
                "-c", f'model_reasoning_effort="{self.effort}"',
                "--color", "never", "--output-schema", str(schema_file),
                "--output-last-message", str(result_file), "-",
            ]
            def execute():
                try:
                    return subprocess.run(
                        command, cwd=self.project, input=prompt.encode("utf-8"),
                        stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=self.timeout, check=False,
                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                    )
                except subprocess.TimeoutExpired as exc:
                    result_file.unlink(missing_ok=True)
                    raise CodexTimeout("Codex hết thời gian chờ.") from exc

            completed = retry_timeout(execute, self.log, f"{skill} · {unit}")
            if completed.returncode != 0 or not result_file.is_file():
                log_path = cached.with_suffix(".log")
                write_bytes(log_path, completed.stderr + b"\n" + completed.stdout)
                raise StoryError(f"{skill} chưa hoàn tất {unit}. Xem {log_path} rồi chạy lại.")
            try:
                value = read_json(result_file)
                validate(value, schema, role)
                if check:
                    check(value)
            except (ValueError, StoryError) as exc:
                response_path = cached.with_suffix(".invalid.json")
                write_bytes(response_path, result_file.read_bytes())
                raise StoryError(f"{skill} trả dữ liệu lỗi tại {unit}: {exc}. Xem {response_path}.") from exc
            write_json(cached, value)
            return value
