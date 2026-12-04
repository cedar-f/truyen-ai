"""Vast API, bounded on-demand rentals, and the durable rental journal."""
from __future__ import annotations

import json
import math
import os
import time
from threading import RLock
import uuid
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

from filelock import FileLock, Timeout

from ..store import StoryError, write_json
from .credentials import vast_key
from .gpu_profiles import KLEIN, PROFILES, QWEN, QWEN_EN_PROFILES, QWEN_FP8

BASE_URL = "https://console.vast.ai/api"
PREFIX = "truyen-ai-v3-"
TRAFFIC_LIMIT = 0.04


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class VastError(StoryError):
    def __init__(self, message, *, status=None, retry_after=None):
        super().__init__(message)
        self.status = status
        self.retry_after = retry_after


def retry_after_seconds(value):
    if not value:
        return None
    value = value.strip()
    if value.isascii() and value.isdecimal() and len(value) <= 12:
        return int(value)
    try:
        when = parsedate_to_datetime(value)
        if when.tzinfo is None:
            when = when.replace(tzinfo=timezone.utc)
        return max(0, math.ceil((when - datetime.now(timezone.utc)).total_seconds()))
    except (ValueError, OverflowError, TypeError):
        return None


def rate_limit_delay(error, attempt):
    return max(error.retry_after or 0, 5 * 2 ** min(attempt, 3))


class VastDeadline(VastError):
    """The cap was reached. Already downloaded images can still be reviewed or resumed."""


class VastUnavailable(VastError):
    """The market has no eligible offer for the selected machine and limits."""


@dataclass(frozen=True)
class VastLimits:
    rate: float = 0.60
    minutes: int = 45
    batch: int = 4
    min_rate: float = 0
    model: str = ""
    offer_id: int | None = None

    @classmethod
    def from_settings(cls, settings, *, max_minutes=60):
        try:
            offer = settings.get("vastOffer", "")
            limits = cls(float(settings.get("vastRate", cls.rate)), int(settings.get("vastMinutes", cls.minutes)),
                         int(settings.get("vastBatch", cls.batch)), float(settings.get("vastMinRate", cls.min_rate)),
                         settings.get("vastModel", ""), int(offer) if offer else None)
        except (ValueError, TypeError) as exc:
            raise StoryError("Giới hạn thuê GPU phải là số hợp lệ.") from exc
        if not 0.01 <= limits.rate <= 2 or not 0 <= limits.min_rate <= limits.rate:
            raise StoryError("Vast.ai cần giá tối đa từ 0,01 đến 2 USD/giờ và giá tối thiểu nằm trong giới hạn đó.")
        if not 5 <= limits.minutes <= max_minutes or not 1 <= limits.batch <= 8:
            raise StoryError(f"Vast.ai cần 5–{max_minutes} phút mỗi lượt và batch 1–8 ảnh.")
        if limits.model not in ("", *PROFILES) or limits.offer_id is not None and (
            limits.offer_id <= 0 or not limits.model or str(limits.offer_id) != str(offer)
        ):
            raise StoryError("Chọn một cặp máy và model có trong danh sách Vast.ai.")
        return limits


class VastAPI:
    def __init__(self, key=None):
        self.key = key or vast_key()
        self.http = build_opener(NoRedirect())

    def request(self, method, path, data=None, *, query=None, timeout=12):
        url = BASE_URL + path
        if query:
            url += "?" + urlencode(query)
        body = json.dumps(data).encode() if data is not None else None
        headers = {"Authorization": "Bearer " + self.key, "Accept": "application/json"}
        if body:
            headers["Content-Type"] = "application/json"
        request = Request(url, data=body, method=method, headers=headers)
        try:
            with self.http.open(request, timeout=timeout) as response:
                return json.load(response)
        except HTTPError as exc:
            status = exc.code
            retry_after = retry_after_seconds(exc.headers.get("Retry-After")) if status == 429 and exc.headers else None
            try:
                payload = json.load(exc)
            except (ValueError, OSError):
                payload = {}
            finally:
                exc.close()
            detail = payload.get("msg", "") if isinstance(payload, dict) else ""
            detail = str(detail).replace(self.key, "[đã ẩn]")[:220]
            raise VastError(f"Vast.ai {method} {path} trả HTTP {status}. {detail}".strip(),
                            status=status, retry_after=retry_after) from None
        except (URLError, OSError, ValueError) as exc:
            raise VastError(f"Chưa nhận được phản hồi hợp lệ từ Vast.ai ({method} {path}).") from exc

    def instances(self):
        result = self.request("GET", "/v1/instances/")
        rows = result.get("instances", result.get("data")) if isinstance(result, dict) else result
        if not isinstance(rows, list):
            raise VastError("Danh sách máy Vast.ai trả về sai định dạng.")
        return rows

    def template(self):
        if configured := os.environ.get("TRUYEN_AI_VAST_TEMPLATE"):
            return configured
        response = self.request("GET", "/v0/template/", query={
            "select_filters": json.dumps({"recommended": {"eq": True}}),
            "select_cols": json.dumps(["name", "image", "hash_id"]),
        })
        items = response.get("templates", response.get("data", [])) if isinstance(response, dict) else response
        for row in items:
            if row.get("name", "").casefold() == "comfyui" and row.get("image", "").split(":")[0] in {
                "vastai/comfy", "vastai/comfyui",
            } and row.get("hash_id"):
                return row["hash_id"]
        raise VastError("Không tìm thấy template ComfyUI chính thức trên Vast.ai.")

    def offers(self, limits, profile, *, exact=False):
        gpu = os.getenv("TRUYEN_AI_VAST_GPU")
        if gpu and gpu not in profile.gpus:
            return []
        families = (gpu,) if gpu else profile.gpus
        if not families:
            return []
        fp8 = profile.id in QWEN_EN_PROFILES
        speed = 500 if fp8 else 350
        filters = {
            "type": "on-demand", "gpu_name": {"in": list(families)}, "num_gpus": {"eq": 1},
            "rentable": {"eq": True}, "rented": {"eq": False}, "verified": {"eq": True},
            "gpu_ram": {"gte": profile.vram_mib}, "cpu_ram": {"gte": profile.ram_mib},
            "disk_space": {"gte": profile.disk_gb}, "allocated_storage": profile.disk_gb,
            "direct_port_count": {"gte": 1}, "reliability": {"gte": 0.98 if fp8 else 0.97},
            "inet_down": {"gte": speed},
            "inet_down_cost": {"lte": TRAFFIC_LIMIT}, "inet_up_cost": {"lte": TRAFFIC_LIMIT},
            "dph_total": {"gte": limits.min_rate, "lte": limits.rate}, "duration": {"gte": limits.minutes * 60},
            "cuda_max_good": {"gte": 12.8}, "order": [["dph_total", "asc"]], "limit": 100 if exact else 40,
        }
        result = self.request("POST", "/v0/bundles", filters)
        offers = []
        for item in result.get("offers", []):
            values = {key: metric(item.get(key)) for key in (
                "id", "dph_total", "gpu_ram", "cpu_ram", "inet_down", "inet_down_cost", "inet_up_cost",
            )}
            if None in values.values() or item.get("gpu_name") not in families:
                continue
            price = values["dph_total"]
            if not 0 < price <= limits.rate or price < limits.min_rate or (exact and values["id"] != limits.offer_id):
                continue
            if (values["gpu_ram"] < profile.vram_mib or values["cpu_ram"] < profile.ram_mib or values["inet_down"] < speed
                    or not all(0 <= values[key] <= TRAFFIC_LIMIT for key in ("inet_down_cost", "inet_up_cost"))):
                continue
            offers.append({**item, **values, "id": int(values["id"])})
        return offers

    def create(self, offer, template, label, profile=KLEIN):
        env = {"PROVISIONING_SCRIPT": "", "OPEN_BUTTON_PORT": "8188"}
        if profile == QWEN:
            env["COMFYUI_ARGS"] = ("--disable-auto-launch --port 18188 --bf16-unet --bf16-text-enc "
                                   "--disable-all-custom-nodes")
        elif profile.id in QWEN_EN_PROFILES:
            env["COMFYUI_ARGS"] = ("--disable-auto-launch --port 18188 --use-pytorch-cross-attention "
                                   "--disable-all-custom-nodes")
        result = self.request("PUT", f"/v0/asks/{int(offer['id'])}/", {
            "label": label, "template_hash_id": template, "disk": profile.disk_gb, "runtype": "ssh_direct",
            "cancel_unavail": True, "env": env,
        }, timeout=20)
        if not result.get("success") or not result.get("new_contract"):
            raise VastError("Vast.ai chưa xác nhận hợp đồng thuê máy.")
        return int(result["new_contract"])

    def attach(self, instance, public_key):
        result = self.request("POST", f"/v0/instances/{instance}/ssh", {"ssh_key": public_key})
        if not result.get("success"):
            raise VastError("Vast.ai chưa xác nhận gắn khóa SSH tạm.")

    def instance_keys(self, instance):
        rows = self.request("GET", f"/v0/instances/{instance}/ssh").get("ssh_keys")
        try:
            rows = json.loads(rows) if isinstance(rows, str) else rows
        except ValueError as exc:
            raise VastError("Vast.ai chưa trả được danh sách khóa SSH của máy.") from exc
        if not isinstance(rows, list):
            raise VastError("Vast.ai chưa trả được danh sách khóa SSH của máy.")
        return rows

    def detach(self, instance, key_id):
        result = self.request("DELETE", f"/v0/instances/{instance}/ssh/{int(key_id)}")
        if not result.get("success"):
            raise VastError("Vast.ai chưa xác nhận gỡ khóa SSH tạm.")

    def destroy(self, instance):
        result = self.request("DELETE", f"/v0/instances/{instance}/")
        if not result.get("success"):
            raise VastError("Vast.ai chưa xác nhận yêu cầu hủy máy.")


def metric(value):
    try:
        number = float(value)
    except (ValueError, TypeError):
        return None
    return number if math.isfinite(number) else None


def offer_cost(offer, limits, profile):
    return offer["dph_total"] * limits.minutes / 60 + profile.download_gb * offer["inet_down_cost"]


def ranked_offers(api, limits, *, searching=False, profile=None):
    if profile is not None:
        profiles = (profile,)
    else:
        profiles = (PROFILES[limits.model],) if limits.model and not searching else PROFILES.values()
    exact = bool(limits.offer_id) and not searching
    for profile in profiles:
        rows = api.offers(limits, profile, exact=exact)
        for offer in sorted(rows, key=lambda row: (offer_cost(row, limits, profile), -row["inet_down"]))[:6]:
            yield profile, offer


def quote_vast(settings):
    limits = VastLimits.from_settings(settings)
    rows = []
    for profile, offer in ranked_offers(VastAPI(), limits, searching=True):
        rows.append({
            "id": offer["id"], "gpu": offer["gpu_name"], "model": profile.id, "label": profile.label,
            "vramGiB": round(offer["gpu_ram"] / 1024, 1), "ramGiB": round(offer["cpu_ram"] / 1024, 1),
            "diskGB": profile.disk_gb, "hourlyUsd": offer["dph_total"], "batchMax": profile.max_batch,
            "downloadGB": profile.download_gb, "downloadUsd": round(profile.download_gb * offer["inet_down_cost"], 4),
            "estimatedUsd": round(offer_cost(offer, limits, profile), 4),
        })
    return {"offers": rows, "checkedAt": utc_now()}


class Rental:
    def __init__(self, folder, job, limits, profile, offer, callback):
        self.job, self.limits, self.callback = job, limits, callback
        self.profile = profile
        self.lock = RLock()
        self.release_lock = RLock()
        self.stop_reason = ""
        self.busy = 1  # Provisioning, until the worker can accept image jobs.
        self.last_work = self.started = time.monotonic()
        label = PREFIX + uuid.uuid4().hex[:18]
        self.path = folder / f"{label}.json"
        self.deadline = self.started + limits.minutes * 60
        self.row = {
            "label": label, "jobId": job.data["id"], "story": job.data["story"], "chapter": job.data["chapter"],
            "step": job.data["step"], "steps": [],
            "state": "requesting", "requestedAt": utc_now(), "expiresAt": time.time() + limits.minutes * 60,
            "gpu": offer["gpu_name"], "model": profile.label, "modelId": profile.id, "limitMinutes": limits.minutes,
            "batches": [], "samples": [], "renderSeconds": 0, "images": 0,
        }

    def save(self, **values):
        with self.lock:
            if values.get("state") and self.row["state"] in {"destroying", "cleanup-pending", "destroyed", "not-created"}:
                if values["state"] not in {"destroying", "cleanup-pending", "destroyed", "not-created"}:
                    values.pop("state")
            self.row.update(values)
            write_json(self.path, self.row)
            self.callback({key: value for key, value in self.row.items() if key not in {"batches", "samples", "gpuSamples"}})

    def checkpoint(self):
        self.job.checkpoint()
        if self.stop_reason:
            raise VastUnavailable(self.stop_reason)
        if time.monotonic() >= self.deadline:
            raise VastDeadline(f"Đã đến giới hạn thuê máy {self.limits.minutes} phút.")

    def bind(self, job):
        with self.lock:
            self.job, self.callback = job, job.report_gpu
            self.save(jobId=job.id, step=job.data["step"])

    @contextmanager
    def work(self):
        with self.lock:
            self.checkpoint()
            self.busy += 1
        try:
            yield
        finally:
            with self.lock:
                self.busy -= 1
                self.last_work = time.monotonic()

    def pause(self, seconds):
        stop_at = min(self.deadline, time.monotonic() + seconds)
        while time.monotonic() < stop_at:
            self.checkpoint()
            time.sleep(min(0.25, max(0, stop_at - time.monotonic())))
        self.checkpoint()

    def remaining(self):
        return max(0, int(self.deadline - time.monotonic()))


def matching_instance(api, row):
    return next((item for item in api.instances() if item.get("label") == row["label"]
                 and (not row.get("instanceId") or int(item["id"]) == row["instanceId"])), None)


def release(api, row, *, emergency=False):
    """Reconcile ambiguous creates and confirm absence of this exact labeled instance."""
    started = time.monotonic()
    pending = row.get("state") == "cleanup-pending"
    row["state"] = "destroying"
    row.setdefault("destroyStartedAt", utc_now())
    last = None
    if emergency and row.get("instanceId"):
        try:
            api.destroy(row["instanceId"])
        except VastError as exc:
            last = exc
            if exc.status == 429:
                delay = rate_limit_delay(exc, 0)
                if delay <= 90:
                    time.sleep(delay)
                else:
                    row.update(state="cleanup-pending", cleanupError=str(exc))
                    raise
        else:
            time.sleep(2)
    for attempt in range(6):
        delay = 2
        try:
            matches = [item for item in api.instances() if item.get("label") == row["label"]]
            expected = row.get("instanceId")
            if len(matches) == 1 and (not expected or int(matches[0]["id"]) == expected):
                row["instanceId"] = int(matches[0]["id"])
                pending = False  # This check established that the rental was still live.
                api.destroy(row["instanceId"])
            elif matches:
                last = VastError("Nhãn máy Vast.ai khớp nhưng mã máy không duy nhất hoặc không đúng mã đã lưu.")
                break
            elif expected or not row.get("creationUncertain"):
                row.update(state="destroyed" if expected else "not-created", destroyConfirmedAt=utc_now(),
                           destroySeconds=round(time.monotonic() - started, 2))
                if expected and not pending:
                    elapsed = (datetime.now(timezone.utc) - datetime.fromisoformat(
                        row.get("createdAt", row["requestedAt"]))).total_seconds()
                    row["rentalSeconds"] = round(elapsed, 2)
                    row["estimatedRentalUsd"] = round(elapsed * row.get("hourlyUsd", 0) / 3600, 4)
                row.pop("cleanupError", None)
                return
            else:
                last = VastError("Lệnh thuê chưa có kết quả xác định. Vast.ai chưa hiện máy có nhãn đã ghi.")
        except VastError as exc:
            last = exc
            if exc.status == 429:
                delay = rate_limit_delay(exc, attempt)
        if attempt < 5 and time.monotonic() - started + delay <= 90:
            time.sleep(delay)
        else:
            break
    row.update(state="cleanup-pending", cleanupError=str(last or "Máy vẫn có trong danh sách Vast.ai."))
    raise VastError(f"Chưa xác nhận hủy máy Vast.ai có nhãn {row['label']}. Mở nhật ký GPU để thử lại.")


class RentalJournal:
    def __init__(self, data, runtime):
        self.folder = data / "_studio" / "vast"
        runtime.mkdir(parents=True, exist_ok=True)
        self.lock_path = runtime / "vast-rental.lock"

    @property
    def lock(self):
        # Each acquisition gets a separate lock. A parked session can close on the control thread.
        return FileLock(self.lock_path, timeout=0, thread_local=False)

    def history(self):
        rows = []
        for path in sorted(self.folder.glob(f"{PREFIX}*.json"), key=lambda item: item.stat().st_mtime, reverse=True):
            try:
                row = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if isinstance(row, dict) and row.get("label") == path.stem and "state" in row:
                rows.append(row)
        return rows

    def recover_locked(self, api):
        for row in self.history():
            if row["state"] in {"destroyed", "not-created"}:
                continue
            try:
                release(api, row)
            finally:
                write_json(self.folder / f"{row['label']}.json", row)

    def recover(self):
        try:
            with self.lock:
                self.recover_locked(VastAPI())
        except Timeout as exc:
            raise StoryError("Có lượt Vast.ai đang chạy. Hủy lượt đó trong Studio hoặc chờ thu hồi máy.") from exc
