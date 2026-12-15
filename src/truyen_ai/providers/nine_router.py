"""ChatGPT text, visual review and image generation through Studio's saved 9Router connection."""
from __future__ import annotations

import json
import os
import time
from dataclasses import asdict, dataclass, field
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from ..store import StoryError, digest
from ..web_auth import ChatGPTLogin, MAX_GENERATED_IMAGE
from ..work_control import check_cancelled
from .credentials import read_windows_credential, write_windows_credential
from .nine_router_image import IMAGE_MODEL, image_bytes, image_payload

KEY_ENV = "TRUYEN_AI_9ROUTER_KEY"
MODEL_RESPONSE_LIMIT = 2 * 1024 * 1024
REASONING_EFFORTS = ("low", "medium", "high", "xhigh")


def base_url(value: str) -> str:
    if not isinstance(value, str) or len(value) > 1000:
        raise StoryError("Nhập API URL của 9Router.")
    value = value.strip()
    try:
        url = urlsplit(value)
        valid = (url.scheme in {"http", "https"} and url.hostname and not url.username and
                 url.password is None and not url.query and not url.fragment and url.port != 0 and
                 all(32 < ord(char) < 127 and char != "\\" for char in value))
    except ValueError:
        valid = False
    if not valid:
        raise StoryError("Nhập API URL dạng http://127.0.0.1:20128/v1 hoặc URL HTTPS của 9Router.")
    path = url.path.rstrip("/")
    for suffix in ("/chat/completions", "/responses", "/models", "/images/generations"):
        if path.endswith(suffix):
            path = path.removesuffix(suffix)
            break
    return url._replace(path=path or "/v1").geturl()


@dataclass(frozen=True)
class RouterConfig:
    url: str = ""
    key: str = field(default="", repr=False)
    enabled: bool = False

    @classmethod
    def load(cls, target: str) -> RouterConfig:
        raw = read_windows_credential(target)
        return cls(**json.loads(raw)) if raw else cls()

    def update(self, body: dict) -> RouterConfig:
        url = base_url(body.get("url"))
        key = body.get("key", "")
        enabled = body.get("enabled")
        if type(enabled) is not bool:
            raise StoryError("Chọn có dùng 9Router cho Codex hay không.")
        if not isinstance(key, str) or len(key) > 1024:
            raise StoryError("API key của 9Router không hợp lệ.")
        key = key.strip()
        if not key and url == self.url:
            key = self.key
        if not key or not all(32 < ord(char) < 127 for char in key):
            raise StoryError("Nhập API key của 9Router cho URL này.")
        return RouterConfig(url, key, enabled)

    def save(self, target: str) -> None:
        write_windows_credential(target, json.dumps(asdict(self), separators=(",", ":")).encode("utf-8"))

    def public(self) -> dict:
        return {"url": self.url, "hasKey": bool(self.key), "enabled": self.enabled}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class NineRouterLogin(ChatGPTLogin):
    name = "9router"
    label = "9Router"
    image_model = IMAGE_MODEL
    supports_web_research = False

    def __init__(self, executable, scratch, config: RouterConfig):
        self.config = config
        self.connection_id = "9router-" + digest(config.url)[:16]
        super().__init__(executable, scratch / self.connection_id)
        self.codex_home = self.scratch / "codex"
        self.model_error = ""
        self.no_vision = set()

    def _launch_config(self):
        self.codex_home.mkdir(parents=True, exist_ok=True)
        settings = {
            "model_provider": "studio_9router",
            "model_providers.studio_9router.name": "9Router",
            "model_providers.studio_9router.base_url": self.config.url,
            "model_providers.studio_9router.env_key": KEY_ENV,
            "model_providers.studio_9router.wire_api": "responses",
            "model_providers.studio_9router.requires_openai_auth": False,
            "model_providers.studio_9router.supports_websockets": False,
            "features.plugins": False,
            "shell_environment_policy.exclude": [KEY_ENV],
        }
        args = []
        for key, value in settings.items():
            args.extend(("-c", f"{key}={json.dumps(value)}"))
        return args, {**os.environ, "CODEX_HOME": str(self.codex_home), KEY_ENV: self.config.key}

    def _error_text(self, message) -> str:
        return super()._error_text(message).replace(self.config.key, "[API key]")

    def _fetch_models(self) -> list[dict]:
        request = Request(self.config.url + "/models", headers={
            "Authorization": f"Bearer {self.config.key}", "Accept": "application/json",
        })
        try:
            with build_opener(NoRedirect).open(request, timeout=8) as response:
                body = response.read(MODEL_RESPONSE_LIMIT + 1)
        except HTTPError as exc:
            if exc.code in {401, 403}:
                raise StoryError("9Router từ chối API key. Kiểm tra lại khóa.") from exc
            raise StoryError(f"9Router trả HTTP {exc.code} cho /models. Kiểm tra API URL.") from exc
        except OSError as exc:
            raise StoryError("Không kết nối được 9Router. Kiểm tra API URL và máy chạy 9Router.") from exc
        try:
            payload = json.loads(body) if len(body) <= MODEL_RESPONSE_LIMIT else None
            if not isinstance(payload, dict) or not isinstance(payload.get("data"), list):
                raise ValueError
        except ValueError as exc:
            raise StoryError("9Router trả danh sách model không hợp lệ. Kiểm tra API URL.") from exc
        models, no_vision = {}, set()
        for row in payload["data"]:
            model = row.get("id") if isinstance(row, dict) else None
            if not isinstance(model, str) or not 0 < len(model) <= 100:
                continue
            caps = row.get("capabilities") if isinstance(row.get("capabilities"), dict) else {}
            if model.rsplit("/", 1)[-1].startswith("gpt-image") or caps.get("imageOutput") is True:
                continue
            if caps.get("vision") is False:
                no_vision.add(model)
            # 9Router advertises Responses reasoning separately from its generic thinkingEffortSupported flag.
            short = model.rsplit("/", 1)[-1]
            reasoning = caps.get("reasoning", short.startswith(("gpt-6", "gpt-5", "codex-")))
            models.setdefault(model, {"id": model, "name": model, "default": not models, "effort": None,
                                      "efforts": list(REASONING_EFFORTS) if reasoning else []})
        self.no_vision = no_vision
        if not models:
            raise StoryError("9Router chưa có model. Kiểm tra cấu hình provider của 9Router.")
        return list(models.values())

    def model_list(self, *, refresh: bool = False) -> list[dict]:
        with self.lifecycle:
            age = time.monotonic() - self.models_at
            if refresh or not self.models_at or age > (10 if self.model_error else 120):
                try:
                    self.models = self._fetch_models()
                    self.model_error = ""
                except StoryError as exc:
                    self.models = []
                    self.model_error = str(exc)
                self.models_at = time.monotonic()
            if self.model_error:
                raise StoryError(self.model_error)
            return self.models

    def status(self, *, refresh: bool = False) -> dict:
        try:
            self.model_list(refresh=refresh)
            return {"state": "connected", "method": self.name}
        except StoryError as exc:
            return {"state": "unavailable", "method": self.name, "notice": str(exc)}

    def account(self, *, refresh: bool = False) -> dict:
        return {**self.status(refresh=refresh), "limits": []}

    def usage_account(self) -> dict:
        return {"id": self.connection_id, "label": self.label}

    def options(self, model: str, effort: str) -> dict:
        models = self.model_list()
        selected = next((row for row in models if not model or row["id"] == model), None)
        if not selected:
            matching = [row for row in models if row["id"].rsplit("/", 1)[-1] == model]
            if len(matching) != 1:
                raise StoryError("Model đang chọn không có trên 9Router. Chọn lại model cho dự án hoặc bước này.")
            selected = matching[0]
        if effort and effort not in selected["efforts"]:
            raise StoryError("Model đang chọn trên 9Router không hỗ trợ mức suy luận này.")
        return {"model": selected["id"], **({"effort": effort} if effort else {})}

    def turn(self, text, options, *, images=(), **kwargs):
        if images and options.get("model") in self.no_vision:
            raise StoryError("Model đã chọn không nhận ảnh. Chọn model ChatGPT hỗ trợ thị giác trên 9Router.")
        return super().turn(text, options, images=images, **kwargs)

    def generate_image(self, prompt: str, options: dict, references: list[Path], *,
                       size: tuple[int, int] | None = None,
                       emit=lambda **kw: None, timeout: int = 180, cancel=None) -> dict:
        """The text model is for review only. Image requests bypass Codex's native image tool."""
        check_cancelled(cancel)
        if not self.config.enabled or not self.config.key or not self.config.url:
            raise StoryError("Cần bật và lưu kết nối 9Router để tạo ảnh bằng ChatGPT.")
        request = Request(
            self.config.url + "/images/generations?response_format=binary",
            data=image_payload(prompt, references, cancel, size=size),
            headers={"Authorization": f"Bearer {self.config.key}", "Content-Type": "application/json"},
            method="POST",
        )
        emit(model=self.image_model)
        check_cancelled(cancel)
        try:
            with build_opener(NoRedirect).open(request, timeout=timeout) as response:
                data = response.read(MAX_GENERATED_IMAGE + 1)
        except HTTPError as exc:
            wait = (exc.headers or {}).get("Retry-After", "")
            advice = f" Chờ {wait} giây." if wait.isdigit() else ""
            if exc.code in {401, 403}:
                advice = " Kiểm tra API key và quyền tạo ảnh."
            elif exc.code == 404:
                advice = f" Kiểm tra API URL và model {self.image_model}."
            raise StoryError(f"9Router trả HTTP {exc.code} khi tạo ảnh.{advice} Studio không tự gửi lại.") from exc
        except (OSError, HTTPException) as exc:
            # A disconnected or timed-out POST may already be billed. Never trigger retry_timeout here.
            detail = (f"Hết {timeout} giây chờ" if isinstance(getattr(exc, "reason", exc), TimeoutError)
                      else "Mất kết nối khi chờ")
            raise StoryError(f"{detail} ảnh từ 9Router. Kiểm tra lịch sử tạo ảnh trước khi thử lại.") from exc
        finally:
            check_cancelled(cancel)
        return {"model": self.image_model, "usage": {}, "thread": "", "image": image_bytes(data)}
