"""Antigravity CLI adapter for structured reading with a saved Google session."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from threading import Lock

from filelock import FileLock, Timeout

from ..agents import CodexTimeout
from ..store import StoryError
from ..work_control import check_cancelled

USAGE_KEYS = {
    "input_tokens": "inputTokens", "output_tokens": "outputTokens",
    "cache_read_tokens": "cachedInputTokens", "thinking_tokens": "reasoningOutputTokens",
    "total_tokens": "totalTokens",
}
PREFERRED = ("gemini-4-carbon-medium", "gemini-4-hydrogen-medium", "gemini-4-neon-medium")
POLICY = {
    "modelProvider": "", "agentMode": "", "toolPermission": "strict",
    "allowNonWorkspaceAccess": False, "useG1Credits": False,
    "permissions": {"deny": ["read_file(*)", "write_file(*)", "command(*)", "read_url(*)",
                             "execute_url(*)", "download_url(*)", "mcp(*)"]},
}


class Antigravity:
    name = "gemini"
    label = "Gemini · Antigravity"
    grouped_read = True
    supports_parallel_turns = False

    def __init__(self, scratch, executable=None):
        self.scratch = Path(scratch).resolve()
        self.executable = executable or os.environ.get("TRUYEN_AI_AGY") or "agy.exe"
        self.guard = Lock()
        self.models = []
        self.checked_at = 0
        self.login_process = None
        self.connection = {"state": "unavailable", "notice": "Chưa kiểm tra Antigravity CLI."}
        self.quota = []
        self.quota_at = 0
        self.quota_updated_at = None
        self.quota_status = "unavailable"

    def binary(self):
        path = shutil.which(self.executable)
        if not path or Path(path).suffix.lower() in {".cmd", ".bat"}:
            raise StoryError("Cần cài Antigravity CLI và tìm được agy.exe trên PATH.")
        return path

    @staticmethod
    def environment():
        env = os.environ.copy()
        for key in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "AGY_ADC_AUTH", "GOOGLE_APPLICATION_CREDENTIALS"):
            env.pop(key, None)
        return env

    def metadata(self, args, *, timeout=12):
        self.scratch.mkdir(parents=True, exist_ok=True)
        return subprocess.run([self.binary(), *args], cwd=self.scratch, env=self.environment(),
                              stdin=subprocess.DEVNULL, capture_output=True, timeout=timeout,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))

    def status(self, *, refresh=False):
        with self.guard:
            if refresh or time.monotonic() - self.checked_at > 30 or not self.checked_at:
                try:
                    result = self.metadata(["models"])
                    models = []
                    for line in result.stdout.decode("utf-8", errors="replace").splitlines():
                        slug, sep, label = line.strip().partition("\t")
                        if sep and slug.startswith("gemini-") and label.startswith("Gemini "):
                            models.append({"id": slug, "name": label, "efforts": [], "default": False})
                    self.models = models if result.returncode == 0 else []
                    choose = next((row for slug in PREFERRED for row in self.models if row["id"] == slug),
                                  self.models[0] if self.models else None)
                    if choose:
                        choose["default"] = True
                        self.connection = {"state": "connected", "notice": "Đã nối phiên Google của Antigravity CLI."}
                    else:
                        waiting = self.login_process is not None and self.login_process.poll() is None
                        self.connection = {"state": "waiting" if waiting else "signed-out",
                                           "notice": "Xác thực Google trong terminal Antigravity rồi kiểm tra lại."}
                except (OSError, subprocess.TimeoutExpired, StoryError):
                    self.models = []
                    self.connection = {"state": "unavailable", "notice": "Antigravity CLI chưa sẵn sàng."}
                self.checked_at = time.monotonic()
            return dict(self.connection)

    def account(self, *, refresh=False):
        state = self.status(refresh=refresh)
        if state["state"] != "connected":
            return {**state, "groups": []}
        with self.guard:
            if refresh or not self.quota_at or time.monotonic() - self.quota_at > 60:
                try:
                    reply = self.metadata(["usage", "--output-format", "json"])
                    if reply.returncode:
                        raise ValueError("Antigravity usage failed")
                    info = json.loads(reply.stdout)
                    groups = parse_quota(info)
                    if groups:
                        self.quota_updated_at = time.time()
                    self.quota = groups
                    self.quota_status = "current" if groups else "unavailable"
                except (OSError, subprocess.TimeoutExpired, ValueError, AttributeError, TypeError):
                    self.quota_status = "stale" if self.quota else "unavailable"
                self.quota_at = time.monotonic()
            return {**state, "groups": self.quota, "quotaStatus": self.quota_status,
                    "quotaUpdatedAt": self.quota_updated_at if self.quota else None}

    def login(self):
        with self.guard:
            if self.login_process is None or self.login_process.poll() is not None:
                self.scratch.mkdir(parents=True, exist_ok=True)
                if os.name != "nt":
                    raise StoryError("Mở agy trong terminal để xác thực Google.")
                self.login_process = subprocess.Popen([self.binary()], cwd=self.scratch, env=self.environment(),
                                                       creationflags=subprocess.CREATE_NEW_CONSOLE)
            self.checked_at = 0
            self.quota_at = 0
            self.quota = []
            self.quota_updated_at = None
            self.quota_status = "unavailable"
        return {"state": "waiting", "notice": "Hoàn tất Google OAuth trong cửa sổ Antigravity CLI vừa mở."}

    def model_list(self, *, refresh=False):
        self.status(refresh=refresh)
        return [dict(row) for row in self.models]

    def options(self, model, effort=""):
        models = self.model_list()
        if not models:
            raise StoryError("Kết nối Gemini bằng nút Gemini trước khi chạy Đọc hiểu.")
        selection = next((row for row in models if row["id"] == model or not model and row["default"]), None)
        if selection is None:
            raise StoryError("Model đã chọn không có trong danh sách Gemini của tài khoản.")
        return {"model": selection["id"], "provider": self.name}

    def usage_account(self):
        return {"id": "antigravity-local", "label": self.label, "plan": "Google"}

    def turn(self, text, options, *, schema=None, emit=lambda **kw: None, timeout=180, cancel=None, **params):
        check_cancelled(cancel)
        if schema is None or params.get("images") or params.get("thread_id"):
            raise StoryError("Bước Antigravity cần hợp đồng JSON cho lượt đọc độc lập.")
        self.scratch.mkdir(parents=True, exist_ok=True)
        lock_path = Path(tempfile.gettempdir()) / "truyen-ai-antigravity.lock"
        try:
            with FileLock(lock_path, timeout=0):
                return self._read(text, options, schema, emit, timeout, cancel)
        except Timeout as exc:
            raise StoryError("Antigravity đang đọc ở lượt khác. Tiếp tục sau khi lượt đó kết thúc.") from exc

    def _read(self, text, options, schema, emit, timeout, cancel):
        with tempfile.TemporaryDirectory(prefix="read-", dir=self.scratch) as directory:
            root = Path(directory)
            schema_file, settings_file = root / "schema.json", root / "settings.json"
            schema_file.write_text(json.dumps(schema), encoding="utf-8")
            settings_file.write_text(json.dumps(POLICY), encoding="utf-8")
            data = json.dumps({"event": "user", "message": {"content": text}}, ensure_ascii=False) + "\n"
            command = [
                self.binary(), "--input-format", "stream-json", "--output-format", "stream-json",
                "--json-schema", str(schema_file), "--settings", str(settings_file),
                "--model", options["model"], "--disable-slash-commands",
                "--print-timeout", f"{max(1, int(timeout))}s",
            ]
            deadline = time.monotonic() + timeout + 12
            with subprocess.Popen(command, cwd=root, env=self.environment(), stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as process:
                try:
                    pending = data.encode("utf-8")
                    while True:
                        try:
                            output, error = process.communicate(pending, timeout=0.3)
                            break
                        except subprocess.TimeoutExpired:
                            pending = None
                            check_cancelled(cancel)
                            if time.monotonic() > deadline:
                                raise CodexTimeout("Antigravity hết thời gian chờ.")
                finally:
                    if process.poll() is None:
                        process.kill()
                        process.communicate()
        result = {}
        for line in output.splitlines():
            try:
                item = json.loads(line)
            except (ValueError, UnicodeError):
                continue
            if isinstance(item, dict) and item.get("event") == "result":
                result = item.get("result", {})
        usage = result.get("usage", {})
        total = {key: usage.get(source, usage.get(key, 0)) for source, key in USAGE_KEYS.items()}
        emit(model=options["model"], usage={"total": total, "last": total})
        if process.returncode or result.get("status") != "SUCCESS" or result.get("structured_output") is None:
            reason = (str(result.get("error", "")) + error.decode("utf-8", errors="replace")).lower()
            if result.get("finished_reason") == "print_timeout" or "timed out" in reason or "timeout" in reason:
                raise CodexTimeout("Antigravity hết thời gian chờ.")
            if any(word in reason for word in ("quota", "rate limit", "resource_exhausted")):
                raise StoryError("Gemini đã chạm hạn mức của Antigravity. Xem hạn mức và tiếp tục sau.")
            if any(word in reason for word in ("authenticat", "sign in", "login")):
                self.checked_at = 0
                raise StoryError("Phiên Gemini cần đăng nhập lại.")
            raise StoryError("Antigravity chưa trả JSON hợp lệ. Kiểm tra kết nối và model rồi thử lại.")
        return {"text": json.dumps(result["structured_output"], ensure_ascii=False), "model": options["model"]}


def parse_quota(info):
    groups = info.get("command", {}).get("data", {}).get("groups", [])
    result = []
    for row in groups:
        if not isinstance(row, dict) or not row.get("name"):
            continue
        buckets = []
        for bucket in row.get("buckets") or []:
            if not isinstance(bucket, dict):
                continue
            remaining = bucket.get("remaining_fraction")
            if type(remaining) in (float, int) and 0 <= remaining <= 1 and bucket.get("window"):
                buckets.append({"window": bucket["window"], "remaining": remaining, "resetAt": bucket.get("reset_time")})
        if buckets:
            result.append({"name": row["name"], "buckets": buckets})
    return result
