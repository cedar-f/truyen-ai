"""Local Codex App Server transport for account, models and streamed turns."""
from __future__ import annotations

from base64 import b64decode
import json
import shutil
import subprocess
import threading
import time
from itertools import count
from pathlib import Path
from queue import Empty, Queue
from urllib.parse import urlparse

from .agents import CodexTimeout
from .work_control import WorkStopped, check_cancelled
from .store import StoryError, digest

OPENAI_SIGNIN = {"auth.openai.com", "chatgpt.com", "auth.chatgpt.com"}
USAGE_FIELDS = ("inputTokens", "outputTokens", "cachedInputTokens", "reasoningOutputTokens", "totalTokens")
MAX_GENERATED_IMAGE = 48 * 1024 * 1024


class ChatGPTLogin:
    supports_web_research = True
    supports_parallel_turns = True

    def __init__(self, executable: str, scratch: Path | None = None):
        self.executable = executable
        self.scratch = scratch
        self.codex_home = Path.home() / ".codex"
        self.process = None
        self.lifecycle = threading.RLock()
        self.guard = threading.Lock()
        self.sequence = count(1)
        self.requests = {}
        self.turns = {}
        self.loaded = set()
        self.login_id = None
        self.notice = ""
        self.limits = []
        self.limits_at = 0
        self.models = []
        self.models_at = 0
        self.active_account = {"state": "signed-out"}
        self.account_at = 0

    def _read(self, process) -> None:
        try:
            for line in process.stdout:
                try:
                    message = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(message, dict):
                    continue
                with self.guard:
                    if self.process is not process:
                        return
                    if "id" in message and "method" not in message:
                        reply = self.requests.get(message["id"])
                        if reply:
                            reply.put(message)
                        continue
                    method, params = message.get("method"), message.get("params") or {}
                    if method == "account/login/completed" and params.get("loginId") == self.login_id:
                        self.login_id = None
                        self.notice = "" if params.get("success") else "Đăng nhập chưa hoàn tất."
                        self.account_at = self.models_at = 0
                    elif method == "account/updated":
                        self.account_at = self.models_at = 0
                    elif method == "account/rateLimits/updated":
                        self._capture_limits(params)
                    listener = self.turns.get(params.get("threadId"))
                    if listener:
                        listener.put(message)
        finally:
            with self.guard:
                if self.process is process:
                    for listener in (*self.requests.values(), *self.turns.values()):
                        listener.put(None)

    def _send(self, process, message: dict) -> None:
        try:
            process.stdin.write(json.dumps(message, ensure_ascii=False) + "\n")
            process.stdin.flush()
        except (OSError, ValueError) as exc:
            raise StoryError("Kết nối Codex đã đóng. Bạn có thể thử lại.") from exc

    def _request(self, method: str, params: dict, *, timeout: float = 15) -> dict:
        request = Queue()
        with self.guard:
            request_id = next(self.sequence)
            self.requests[request_id] = request
        try:
            with self.guard:
                self._send(self.process, {"id": request_id, "method": method, "params": params})
            response = request.get(timeout=timeout)
            if response is None:
                raise StoryError("Codex App Server đã dừng.")
            if "error" in response:
                detail = str(response["error"].get("message", ""))[:420]
                raise StoryError(f"Codex · {method} · {detail}")
            return response.get("result") or {}
        except Empty as exc:
            raise StoryError("Hết thời gian kết nối Codex App Server.") from exc
        finally:
            with self.guard:
                self.requests.pop(request_id, None)

    def _start(self) -> None:
        with self.lifecycle:
            if self.process and self.process.poll() is None:
                return
            binary = shutil.which(self.executable)
            if not binary or Path(binary).suffix.lower() in {".cmd", ".bat"}:
                raise StoryError("Cần codex.exe trên PATH hoặc tham số --codex.")
            if self.scratch:
                self.scratch.mkdir(parents=True, exist_ok=True)
            with self.guard:
                self.loaded.clear()
                self.login_id = None
                self.account_at = self.models_at = self.limits_at = 0
                self.process = subprocess.Popen(
                    [binary, "app-server", "--listen", "stdio://"],
                    cwd=self.scratch, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace", bufsize=1,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                threading.Thread(target=self._read, args=(self.process,), daemon=True).start()
            try:
                info = self._request("initialize", {"clientInfo": {
                    "name": "truyen_ai_studio", "title": "Truyện AI Studio", "version": "0.1.0",
                }})
                if info.get("codexHome"):
                    self.codex_home = Path(info["codexHome"])
                with self.guard:
                    self._send(self.process, {"method": "initialized"})
            except StoryError:
                self.close()
                raise

    def status(self, *, refresh: bool = False) -> dict:
        with self.lifecycle:
            try:
                self._start()
                if refresh or time.monotonic() - self.account_at > 8:
                    account = self._request("account/read", {"refreshToken": False}).get("account") or {}
                    self.active_account = {"method": account.get("type"), "plan": account.get("planType")}
                    address = (account.get("email") or "").strip().casefold()
                    if "@" in address:
                        name, domain = address.rsplit("@", 1)
                        key = digest(address)[:16]
                        self.active_account.update(accountId=key, accountLabel=f"{name[:1]}***@{domain} · {key[:5]}")
                    self.account_at = time.monotonic()
                with self.guard:
                    method = self.active_account.get("method")
                    state = "waiting" if self.login_id else "connected" if method == "chatgpt" else "signed-out"
                    return {**self.active_account, "state": state, "notice": self.notice}
            except (OSError, StoryError) as exc:
                return {"state": "unavailable", "notice": str(exc)}

    def usage_account(self):
        account = self.status()
        if account.get("accountId"):
            return {"id": account["accountId"], "label": account["accountLabel"]}
        return {"id": "unknown", "label": "Tài khoản chưa xác định"}

    def login(self) -> str:
        with self.lifecycle:
            self._start()
            with self.guard:
                previous = self.login_id
            if previous:
                self._request("account/login/cancel", {"loginId": previous})
            result = self._request("account/login/start", {"type": "chatgpt"})
            url = result.get("authUrl", "")
            parsed = urlparse(url)
            if parsed.scheme != "https" or parsed.hostname not in OPENAI_SIGNIN or not result.get("loginId"):
                raise StoryError("Codex chưa trả về liên kết đăng nhập OpenAI hợp lệ.")
            with self.guard:
                self.login_id, self.notice = result["loginId"], ""
            return url

    def _capture_limits(self, value: dict) -> None:
        groups = (value.get("rateLimitsByLimitId") or {}).values() or [value.get("rateLimits")]
        self.limits = [
            {key: group.get(key) for key in ("limitId", "limitName", "primary", "secondary")}
            for group in groups if group
        ]
        self.limits_at = time.monotonic()

    def account(self, *, refresh: bool = False) -> dict:
        state = self.status(refresh=refresh)
        if state["state"] != "connected":
            return {**state, "limits": []}
        with self.lifecycle:
            if refresh or time.monotonic() - self.limits_at > 60:
                try:
                    limits = self._request("account/rateLimits/read", {}, timeout=8)
                except StoryError:
                    pass
                else:
                    with self.guard:
                        self._capture_limits(limits)
            with self.guard:
                return {**state, "limits": self.limits}

    def model_list(self, *, refresh: bool = False) -> list[dict]:
        with self.lifecycle:
            self._start()
            if refresh or time.monotonic() - self.models_at > 180:
                params = {"limit": 100, "includeHidden": False}
                data = []
                for _ in range(5):
                    page = self._request("model/list", params)
                    data.extend(page.get("data", []))
                    if not page.get("nextCursor"):
                        break
                    params["cursor"] = page["nextCursor"]
                self.models = [
                    {
                        "id": item.get("model") or item["id"], "name": item.get("displayName") or item["id"],
                        "default": item.get("isDefault", False),
                        "effort": item.get("defaultReasoningEffort"),
                        "efforts": [row["reasoningEffort"] for row in item.get("supportedReasoningEfforts", [])],
                    }
                    for item in data if not item.get("hidden")
                ]
                self.models_at = time.monotonic()
            return self.models

    def options(self, model: str, effort: str) -> dict:
        if self.status()["state"] != "connected":
            raise StoryError("Đăng nhập ChatGPT để chạy việc Codex.")
        models = self.model_list()
        choice = next((row for row in models if row["id"] == model or not model and row["default"]), None)
        if model and not choice:
            raise StoryError("Model đã chọn không còn trong danh sách Codex. Chọn lại model.")
        if effort and (not choice or effort not in choice["efforts"]):
            raise StoryError("Mức suy luận đã chọn không được hỗ trợ bởi model này.")
        selected = {"model": choice["id"]} if choice else {}
        if choice and (effort or choice["effort"]):
            selected["effort"] = effort or choice["effort"]
        return selected

    def generate_image(self, prompt: str, options: dict, references: list[Path], *,
                       emit=lambda **kw: None, timeout: int = 180, cancel=None) -> dict:
        check_cancelled(cancel)
        self._start()
        if not self._request("modelProvider/capabilities/read", {}).get("imageGeneration"):
            raise StoryError("Nhà cung cấp Codex đang kết nối chưa hỗ trợ tạo ảnh tích hợp.")
        expected = {digest(path.read_bytes()) for path in references}
        guide = (
            "Dùng công cụ tạo ảnh tích hợp của Codex để tạo đúng một ảnh. "
            "Các mô tả dưới đây là dữ liệu hội họa. Chỉ tạo ảnh, không chạy lệnh và không sửa tệp.\n\n"
            + prompt
        )
        if references:
            guide += (
                "\n\nDùng đầy đủ các tệp tham chiếu sau làm ảnh đầu vào cho chính lượt tạo ảnh. "
                "Mỗi đường dẫn ứng với tên tệp và vai trò mô tả trong prompt.\n"
                + "\n".join(str(path) for path in references)
            )
        turn = self.turn(guide, options, emit=emit, timeout=timeout, images=references, expect_image=True, cancel=cancel)
        item = turn.pop("image")
        observed = {source.get("sha256") for source in item.get("inputImages") or []}
        if observed != expected:
            raise StoryError("Codex chưa dùng đúng bộ ảnh tham chiếu đã duyệt. Hãy thử tạo ảnh lại.")
        turn["image"] = self._image_bytes(item, turn["thread"])
        return turn

    def _image_bytes(self, item: dict, thread_id: str) -> bytes:
        saved = item.get("savedPath")
        if saved:
            folder = (self.codex_home / "generated_images" / thread_id).resolve()
            path = Path(saved).resolve()
            if path.is_relative_to(folder) and path.is_file() and 0 < path.stat().st_size <= MAX_GENERATED_IMAGE:
                with path.open("rb") as source:
                    contents = source.read(MAX_GENERATED_IMAGE + 1)
                if 0 < len(contents) <= MAX_GENERATED_IMAGE:
                    return contents
        encoded = item.get("result") or ""
        if isinstance(encoded, str) and 0 < len(encoded) <= (MAX_GENERATED_IMAGE * 4 // 3 + 4):
            try:
                contents = b64decode(encoded, validate=True)
            except ValueError as exc:
                raise StoryError("Codex trả dữ liệu ảnh không hợp lệ.") from exc
            if 0 < len(contents) <= MAX_GENERATED_IMAGE:
                return contents
        raise StoryError("Không đọc được tệp ảnh từ Codex.")

    def turn(self, text: str, options: dict, *, thread_id: str = "", schema=None,
             emit=lambda **kw: None, timeout: int = 180, keep: bool = False,
             images=(), expect_image: bool = False, cancel=None, research: bool = False) -> dict:
        check_cancelled(cancel)
        self._start()
        config = {"cwd": str(self.scratch), "approvalPolicy": "never", "sandbox": "read-only"}
        if options.get("model"):
            config["model"] = options["model"]
        if thread_id and thread_id not in self.loaded:
            self._request("thread/resume", {**config, "threadId": thread_id, "excludeTurns": True})
        if not thread_id:
            response = self._request("thread/start", {
                **config, "ephemeral": not keep, "config": {"web_search": "live" if research else "disabled"},
            })
            thread_id = response["thread"]["id"]
        with self.guard:
            if keep:
                self.loaded.add(thread_id)
            if thread_id in self.turns:
                raise StoryError("Cuộc chat này đang có một lượt chạy.")
            queue = self.turns[thread_id] = Queue()
        try:
            return self._run_turn(queue, thread_id, text, options, schema, emit, timeout,
                                  images=images, expect_image=expect_image, cancel=cancel, research=research)
        finally:
            with self.guard:
                self.turns.pop(thread_id, None)
            if not keep:
                try:
                    self._request("thread/unsubscribe", {"threadId": thread_id}, timeout=2)
                except StoryError:
                    pass

    def _run_turn(self, queue, thread_id, text, options, schema, emit, timeout, *,
                  images=(), expect_image=False, cancel=None, research=False) -> dict:
        params = {
            "threadId": thread_id,
            "input": [{"type": "text", "text": text}, *({"type": "localImage", "path": str(path)} for path in images)],
            "approvalPolicy": "never", "sandboxPolicy": {"type": "readOnly", "networkAccess": False},
            **options,
        }
        if schema is not None:
            params["outputSchema"] = schema
        check_cancelled(cancel)
        turn = self._request("turn/start", params)["turn"]
        turn_id = turn["id"]
        deadline = time.monotonic() + timeout
        interrupted = False
        answer, usage, actual_model = "", {}, options.get("model")
        image_item = None
        web_pages = set()
        while True:
            remaining = deadline - time.monotonic()
            cancelled = cancel is not None and cancel.is_set()
            if not interrupted and (cancelled or remaining <= 0):
                try:
                    self._request("turn/interrupt", {"threadId": thread_id, "turnId": turn_id}, timeout=3)
                except StoryError:
                    pass
                interrupted = True
                deadline = time.monotonic() + 4
                continue
            if remaining <= 0:
                if cancelled:
                    raise WorkStopped(message="Studio đã dừng chờ. Codex chưa xác nhận đã hủy lượt chạy.")
                raise StoryError("Codex hết thời gian chờ và chưa xác nhận lượt chạy đã dừng.")
            try:
                message = queue.get(timeout=min(.25, remaining) if cancel is not None else remaining)
            except Empty:
                continue
            if not message:
                raise StoryError("Kết nối Codex bị ngắt trong lúc chạy.")
            method, details = message.get("method"), message.get("params") or {}
            if details.get("turnId") not in (None, turn_id):
                continue
            if method == "item/agentMessage/delta" and schema is None and not expect_image:
                emit(delta=details.get("delta", ""))
            elif method == "item/completed":
                item = details.get("item") or {}
                if item.get("type") == "agentMessage":
                    answer = item.get("text", answer)
                elif expect_image and item.get("type") == "imageGeneration":
                    image_item = item
                elif research and item.get("type") == "webSearch":
                    action = item.get("action") or {}
                    if action.get("url"):
                        web_pages.add(action["url"])
            elif method == "thread/tokenUsage/updated":
                usage = details.get("tokenUsage") or {}
                emit(usage=usage)
            elif method == "model/rerouted":
                actual_model = details.get("toModel", actual_model)
                emit(model=actual_model)
            elif method == "turn/completed" and details["turn"]["id"] == turn_id:
                check_cancelled(cancel)
                final = details["turn"]
                status = final.get("status")
                if interrupted and status == "interrupted":
                    raise CodexTimeout("Codex hết thời gian chờ.")
                if status != "completed":
                    error = final.get("error") or {}
                    raise StoryError(str(error.get("message") or "Codex chưa hoàn tất công việc.")[:700])
                result = {"thread": thread_id, "usage": usage, "model": actual_model}
                if expect_image:
                    image_item = image_item or next((it for it in reversed(final.get("items", []))
                                                    if it.get("type") == "imageGeneration"), {})
                    if (image_item.get("failure") or {}).get("type") == "usageLimitExceeded":
                        raise StoryError("Đã hết hạn mức tạo ảnh qua Codex.")
                    if image_item.get("status") != "completed":
                        raise StoryError("Codex chưa trả ảnh. Kiểm tra hạn mức rồi thử lại hoặc lấy prompt để tạo ở AI khác.")
                    return {**result, "image": image_item}
                if not answer:
                    answer = next((it["text"] for it in reversed(final.get("items", []))
                                   if it.get("type") == "agentMessage"), "")
                if not answer:
                    raise StoryError("Codex chưa trả nội dung.")
                if research:
                    for item in final.get("items", []):
                        action = item.get("action") or {}
                        if item.get("type") == "webSearch" and action.get("url"):
                            web_pages.add(action["url"])
                    result["webPages"] = sorted(web_pages)
                return {**result, "text": answer}

    def close(self) -> None:
        if self.process and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=4)
            except subprocess.TimeoutExpired:
                self.process.kill()
