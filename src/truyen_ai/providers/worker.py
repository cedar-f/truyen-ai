"""Bootstrap and use a disposable ComfyUI worker through an ephemeral SSH key."""
from __future__ import annotations

import ipaddress
import re
import shlex
import shutil
import socket
import subprocess
import tempfile
import threading
import time
from collections.abc import Callable
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from pathlib import Path

from filelock import Timeout
from PIL import Image

from ..store import StoryError
from .comfy import Comfy, Frame, frame_dimensions
from .gpu_profiles import KLEIN, PROFILES, QWEN, QWEN_2512, QWEN_DUAL, QWEN_DUAL_LORA, QWEN_EN_PROFILES, QWEN_FP8, QWEN_FP8_LORA, WORKFLOWS
from .vast import (
    Rental, RentalJournal, VastAPI, VastError, VastLimits, VastUnavailable, matching_instance, metric,
    ranked_offers, rate_limit_delay, utc_now,
)
from .vast_control import VastControl

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def bootstrap_script(profile):
    download_timeout = 2100 if profile == QWEN else 950
    commands = [
        "set -euo pipefail",
        'cd "${WORKSPACE:-/workspace}/ComfyUI"',
        "mkdir -p custom_nodes models",
        "cd models",
        "pids=()",
    ]
    for target, url in profile.manifest["models"].items():
        checksum = profile.manifest.get("checksums", {}).get(target)
        target, url = shlex.quote(target), shlex.quote(url)
        verify = f" && echo '{checksum}  {target}.part' | sha256sum -c -" if checksum else ""
        cached = f" && echo '{checksum}  {target}' | sha256sum -c --status" if checksum else ""
        commands.extend([
            f"mkdir -p $(dirname {target})",
            f"if ! (test -s {target}{cached}); then",
            f"  (curl -fLsS --retry 2 --retry-delay 2 --connect-timeout 20 --max-time {download_timeout} {url} "
            f"-o {target}.part{verify} && mv {target}.part {target}) &",
            "  pids+=($!)",
            "fi",
        ])
    commands.extend(['for pid in "${pids[@]}"; do wait "$pid"; done', "cd .."])
    if profile == KLEIN:
        commands.extend(["cat > custom_nodes/studio_flux_batch.py <<'STUDIO_NODE'",
                         (WORKFLOWS / "studio_flux_batch.py").read_text(encoding="utf-8"), "STUDIO_NODE"])
    commands.append("supervisorctl restart comfyui")
    return ("\n".join(commands) + "\n").encode("utf-8")


def gpu_sample(line):
    values = [metric(value) for value in line.split(",")]
    if len(values) != 3 or any(value is None for value in values):
        return None
    gpu, used, total = values
    if not 0 <= gpu <= 100 or not 0 <= used <= total:
        return None
    return {"at": utc_now(), "gpuPct": gpu, "vramUsedMiB": used, "vramTotalMiB": total}


def port_for_ssh(item):
    ports = item.get("ports") or {}
    configs = ports.get("22/tcp") or []
    port = configs[0].get("HostPort") if configs else None
    ip = item.get("public_ipaddr")
    if not ip or not port:
        return None
    try:
        return str(ipaddress.IPv4Address(ip)), int(port)
    except (TypeError, ValueError):
        return None


class SSH:
    def __init__(self, folder):
        self.folder = Path(folder)
        self.key = self.folder / "lease"
        self.known = self.folder / "known_hosts"
        self.ssh = shutil.which("ssh")
        keygen = shutil.which("ssh-keygen")
        if not self.ssh or not keygen:
            raise StoryError("Cần OpenSSH Client (ssh và ssh-keygen) để dùng Vast.ai.")
        process = subprocess.run([keygen, "-q", "-t", "ed25519", "-N", "", "-f", str(self.key)],
                                 capture_output=True, timeout=12, creationflags=NO_WINDOW)
        if process.returncode:
            raise StoryError("Không tạo được khóa SSH tạm cho máy Vast.ai.")
        self.public_key = self.key.with_suffix(".pub").read_text(encoding="utf-8").strip()

    def connect(self, address):
        host, port = address
        self.host = f"root@{host}"
        self.command = [
            self.ssh, "-T", "-i", str(self.key), "-p", str(port), "-o", "BatchMode=yes",
            "-o", "ConnectTimeout=5", "-o", "IdentitiesOnly=yes", "-o", "StrictHostKeyChecking=accept-new",
            "-o", f"UserKnownHostsFile={self.known}", "-o", "ServerAliveInterval=10",
            "-o", "ServerAliveCountMax=2",
        ]
        try:
            result = subprocess.run([*self.command, self.host, "true"], timeout=8,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW)
            return result.returncode == 0
        except subprocess.TimeoutExpired:
            return False

    @contextmanager
    def tunnel(self):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        forward = f"127.0.0.1:{port}:127.0.0.1:18188"
        process = subprocess.Popen([*self.command, "-N", "-o", "ExitOnForwardFailure=yes", "-L", forward, self.host],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW)
        try:
            yield f"http://127.0.0.1:{port}"
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()

    @contextmanager
    def gpu_monitor(self, accept):
        command = ("LC_ALL=C stdbuf -oL nvidia-smi --query-gpu=utilization.gpu,memory.used,memory.total "
                   "--format=csv,noheader,nounits --loop=1")
        try:
            process = subprocess.Popen([*self.command, self.host, command], stdout=subprocess.PIPE,
                                       stderr=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace",
                                       creationflags=NO_WINDOW)
        except OSError:
            yield
            return

        def capture():
            for line in process.stdout:
                if sample := gpu_sample(line):
                    accept(sample)

        watcher = threading.Thread(target=capture, daemon=True)
        watcher.start()
        try:
            yield
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
            watcher.join(timeout=3)
            process.stdout.close()

    def remote(self, command, data=None):
        try:
            return subprocess.run([*self.command, self.host, command], input=data, capture_output=True,
                                  timeout=12, creationflags=NO_WINDOW)
        except subprocess.TimeoutExpired:
            return None

    def transfer(self, command, checkpoint, *, source=None, destination=None, limit=None):
        """Stream binary files over this session instead of buffering them in memory."""
        with ExitStack() as stack:
            stream_in = stack.enter_context(source.open("rb")) if source else subprocess.DEVNULL
            stream_out = stack.enter_context(destination.open("wb")) if destination else subprocess.DEVNULL
            process = subprocess.Popen([*self.command, self.host, command], stdin=stream_in, stdout=stream_out,
                                       stderr=subprocess.DEVNULL, creationflags=NO_WINDOW)
            try:
                while True:
                    checkpoint()
                    if destination and limit is not None and destination.stat().st_size > limit:
                        raise VastError("File Vast.ai lớn hơn dung lượng đã xác nhận.")
                    try:
                        return process.wait(timeout=0.4) == 0
                    except subprocess.TimeoutExpired:
                        pass
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait(timeout=3)

    def bootstrap(self, api, rental):
        start = (
            "test -e /tmp/studio-comfy-started && exit 0; "
            "cat >/tmp/studio-comfy.sh && touch /tmp/studio-comfy-started && "
            "(nohup bash -c 'bash /tmp/studio-comfy.sh; echo $? >/tmp/studio-comfy-exit' "
            "</dev/null >/tmp/studio-comfy.log 2>&1 &)"
        )
        while True:
            rental.checkpoint()
            result = self.remote(start, bootstrap_script(rental.profile))
            if result is not None and result.returncode == 0:
                break
            wait_for_ssh(api, self, rental, attach=False)
            rental.pause(2)
        while True:
            rental.checkpoint()
            result = self.remote(
                "if test -s /tmp/studio-comfy-exit; then cat /tmp/studio-comfy-exit; "
                "tail -c 750 /tmp/studio-comfy.log; else echo LAUNCHING; fi"
            )
            if result is not None and result.returncode == 0:
                status, _, logs = result.stdout.decode("utf-8", errors="replace").partition("\n")
                if status.strip() == "0":
                    return
                if status.strip().isdigit():
                    info = re.sub(r"https?://\S+", "[URL]", logs)
                    raise VastError(f"Khởi tạo ComfyUI chưa xong. {info.strip()}")
            else:
                wait_for_ssh(api, self, rental, attach=False)
            rental.pause(4)


def wait_for_ssh(api, ssh, rental, *, attach=True, reconnect_seconds=None):
    attached = not attach
    last = None
    throttled = 0
    deadline = time.monotonic() + reconnect_seconds if reconnect_seconds is not None else None

    def pause(seconds):
        if deadline is not None and time.monotonic() + seconds >= deadline:
            raise VastError("Hết thời gian kết nối lại SSH trên máy Vast.ai đang thuê.")
        rental.pause(seconds)

    while True:
        rental.checkpoint()
        if deadline is not None and time.monotonic() >= deadline:
            raise VastError("Hết thời gian kết nối lại SSH trên máy Vast.ai đang thuê.")
        try:
            instance = matching_instance(api, rental.row)
            if instance and not attached:
                api.attach(rental.row["instanceId"], ssh.public_key)
                attached = True
        except VastError as exc:
            if exc.status != 429:
                raise
            delay = rate_limit_delay(exc, throttled)
            throttled += 1
            rental.job.log(f"Vast.ai trả 429 khi kết nối SSH. Chờ {delay} giây trước khi thử lại.")
            pause(delay)
            continue
        throttled = 0
        if instance:
            status = instance.get("actual_status") or instance.get("cur_state") or "đang chuẩn bị"
            if status != last:
                rental.job.log(f"Vast.ai · {status}")
                last = status
            if address := port_for_ssh(instance):
                if ssh.connect(address):
                    return
        pause(10)


@contextmanager
def comfy_tunnel(api, ssh, rental):
    with ExitStack() as stack:
        def reconnect():
            rental.job.log("Mất kết nối ComfyUI. Đang nối lại SSH trên cùng máy Vast.ai.")
            stack.close()
            wait_for_ssh(api, ssh, rental, attach=False, reconnect_seconds=60)
            return stack.enter_context(ssh.tunnel())

        yield stack.enter_context(ssh.tunnel()), reconnect


def wait_for_comfy(comfy, rental):
    node = "StudioFluxBatchConditioning" if rental.profile == KLEIN else "TextEncodeQwenImageEditPlus"
    while True:
        rental.checkpoint()
        try:
            options = comfy.request("/object_info/" + node)
        except VastError:
            rental.pause(2)
            continue
        if node not in options:
            raise VastError(f"Template ComfyUI chưa có node {node}. Chọn template chính thức tương thích.")
        if rental.profile.id in QWEN_EN_PROFILES:
            required = {"TextEncodeQwenImageEditPlus", "FluxKontextMultiReferenceLatentMethod", "ModelSamplingAuraFlow",
                        "CFGNorm", "EmptySD3LatentImage", "KSampler", "VAEDecode", "SaveImage"}
            if rental.profile == QWEN_DUAL:
                required.update(("CLIPTextEncode", "LoraLoaderModelOnly"))
            missing = required - comfy.request("/object_info").keys()
            if missing:
                raise VastError("Phiên bản ComfyUI thiếu node: " + ", ".join(sorted(missing)))
        for loader, field in (("UNETLoader", "unet_name"), ("CLIPLoader", "clip_name"), ("VAELoader", "vae_name")):
            expected = rental.profile.manifest[field]
            if expected not in loader_files(comfy, loader, field):
                raise VastError(f"ComfyUI chưa nhận trọng số {expected}.")
        if rental.profile == QWEN_DUAL and QWEN_2512.manifest["unet_name"] not in loader_files(comfy, "UNETLoader", "unet_name"):
            raise VastError("ComfyUI chưa nạp được checkpoint Qwen-Image-2512 đã chọn.")
        return


def loader_files(comfy, node, field):
    options = comfy.request("/object_info/" + node)
    schema = options.get(node, {}).get("input", {}).get("required", {}).get(field, [[]])
    return schema[1].get("options", []) if schema[0] == "COMBO" else schema[0]


def stage_lora(ssh, comfy, rental, adapter):
    command = (
        'set -eu; dir="${WORKSPACE:-/workspace}"/ComfyUI/models/loras; mkdir -p "$dir"; '
        f'file="$dir/{adapter.filename}"; tmp="$file.part"; '
        f'cat > "$tmp"; test "$(sha256sum < "$tmp" | cut -d " " -f 1)" = {adapter.sha256}; '
        'mv -f -- "$tmp" "$file"'
    )
    if not ssh.transfer(command, rental.checkpoint, source=adapter.path):
        raise VastError(f"Không chép được LoRA {adapter.label} hoặc SHA-256 không khớp.")
    if adapter.filename not in loader_files(comfy, "LoraLoaderModelOnly", "lora_name"):
        raise VastError(f"ComfyUI chưa nhận file LoRA {adapter.label}. Kiểm tra phiên bản worker.")


def sample_usage(row, comfy):
    sample = {"at": utc_now()}
    for source, target in (
        ("cpu_util", "cpuPct"), ("gpu_util", "gpuPct"), ("gpu_ram", "vramTotalMiB"),
    ):
        if (value := metric(row.get(source))) is not None:
            sample[target] = value
    for source, target, factor in (
        ("mem_usage", "ramUsedMiB", 1e9 / 1024**2), ("mem_limit", "ramLimitMiB", 1e9 / 1024**2),
        ("vmem_usage", "vramUsedMiB", 1024),
    ):
        if (value := metric(row.get(source))) is not None:
            sample[target] = round(value * factor)
    if comfy:
        sample.update(comfy.usage(retry=False))
    return sample


@dataclass(frozen=True)
class ImageSession:
    rental: Rental
    draw: Callable
    train: Callable | None = None
    stage: Callable | None = None


class SharedRental:
    """Lazily acquire at most one worker for a Studio job."""

    def __init__(self, worker, job, config):
        self.worker, self.job, self.config = worker, job, config
        self.stack = ExitStack()
        self.session = None
        self.requested = False
        self.training_minutes = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        session = self.session
        self.session = None
        if session and exc[0] is None and not self.job.data.get("stopRequested") and self.worker.control.park(
                self.job, self.config, session, self.stack):
            self.stack = ExitStack()
            self.job.log("Giữ máy Vast.ai để tiếp tục duyệt và sửa ảnh của chương.")
            return
        return self.stack.__exit__(*exc)

    def close(self):
        self.session = None
        self.stack.close()

    def acquire(self):
        if self.session is None:
            if self.requested:
                raise VastUnavailable("Lượt chạy này đã dùng lượt thuê GPU. Bấm tiếp tục để xử lý ảnh còn thiếu.")
            if self.config["needsReview"]:
                raise VastUnavailable("Các bước có giới hạn thuê Vast.ai cũ khác nhau. Lưu cấu hình Vast.ai chung của dự án để tiếp tục.")
            self.requested = True
            if parked := self.worker.control.borrow(self.job, self.config, self.training_minutes):
                self.session, self.stack = parked
                return self.session
            options = {"training_minutes": self.training_minutes} if self.training_minutes is not None else {}
            self.session = self.stack.enter_context(self.worker.session(self.job, self.config["settings"], **options))
        return self.session


class GPUWorker:
    def __init__(self, store):
        self.journal = RentalJournal(store.data, store.project / ".runtime")
        self.control = VastControl(self.journal)

    @staticmethod
    def frame(tag, prompt, references, target, *, profile=KLEIN, edit=False, region=None, loras=(),
              seed=None, negative=None):
        paths = list(dict.fromkeys(references))
        for path in paths:
            with Image.open(path) as image:
                image.verify()
        size = tuple(max(n, minimum) for n, minimum in zip(target, (1792, 1008))) if profile == QWEN else target
        if profile in (QWEN_FP8, QWEN_2512):
            size = profile.manifest["landscape"]
        return Frame(tag, prompt, paths, *frame_dimensions(size), edit=edit, region=region, loras=loras,
                     profile=profile.id, seed=seed, negative=negative)

    @contextmanager
    def _lease(self, job, limits, *, requirements=None):
        with self.control.lock:
            sequence = self.control.destroy_sequence
        try:
            with self.journal.lock, tempfile.TemporaryDirectory(prefix="studio-vast-") as folder:
                api = VastAPI()
                self.journal.recover_locked(api)
                job.checkpoint()
                ssh = SSH(folder)
                template = api.template()
                selected = next(ranked_offers(api, limits, profile=requirements), None)
                if not selected:
                    if requirements:
                        raise VastUnavailable(f"Chưa có máy đủ cấu hình train LoRA trong tầm "
                                              f"{limits.min_rate:g}–{limits.rate:g} USD/giờ.")
                    if limits.offer_id:
                        raise VastUnavailable("Máy đã chọn hết chỗ, đổi giá hoặc đổi cấu hình. Tải lại danh sách trong Cấu hình Vast.ai của dự án.")
                    raise VastUnavailable(f"Chưa có máy phù hợp trong tầm {limits.min_rate:g}–{limits.rate:g} USD/giờ.")
                profile, offer = selected
                job.checkpoint()
                runtime_profile = PROFILES.get(profile.id, profile)
                rental = Rental(self.journal.folder, job, limits, runtime_profile, offer, job.report_gpu)
                purpose = "images-and-lora" if requirements in (QWEN_FP8_LORA, QWEN_DUAL_LORA) else "lora-training" if requirements else "images"
                rental.save(offerId=offer["id"], hourlyUsd=offer["dph_total"], diskGB=profile.disk_gb,
                            downloadUsdPerGB=offer["inet_down_cost"], uploadUsdPerGB=offer["inet_up_cost"],
                            modelDownloadGB=profile.download_gb, maxHourlyUsd=limits.rate,
                            purpose=purpose)
                self.control.register(rental, api, sequence)
                job.log(f"Đang thuê {offer['gpu_name']} · {offer['dph_total']:.3f} USD/giờ · tối đa {limits.minutes} phút")
                lease_error = None
                try:
                    try:
                        rental.checkpoint()
                        instance = api.create(offer, template, rental.row["label"], profile)
                    except VastError as exc:
                        rental.save(creationUncertain=exc.status is None or exc.status >= 500)
                        raise
                    rental.save(instanceId=instance, createdAt=utc_now(), state="starting")
                    rental.checkpoint()
                    yield api, ssh, rental
                except BaseException as exc:
                    lease_error = exc
                    rental.save(error=str(exc)[:600])
                    raise
                finally:
                    try:
                        rental.job.log(f"Đang thu hồi máy Vast.ai · {rental.row['label']}")
                        self.control.release_rental(rental, api, emergency=bool(rental.stop_reason))
                    except VastError as exc:
                        if lease_error is None:
                            raise
                        rental.job.log(str(exc))
                    finally:
                        self.control.forget(rental)
                    if rental.row["state"] in {"destroyed", "not-created"} and not rental.stop_reason:
                        rental.job.log(f"Đã xác nhận thu hồi máy · {rental.row.get('instanceId', rental.row['label'])}")
        except Timeout as exc:
            raise VastError("Đang có lượt Vast.ai hoạt động. Chờ lượt hiện tại thu hồi máy rồi thử lại.") from exc

    @contextmanager
    def _connected(self, job, limits, *, requirements=None):
        with self._lease(job, limits, requirements=requirements) as (api, ssh, rental):
            stop = threading.Event()
            live = {}

            def monitor():
                delay = 25
                throttled = 0
                while not stop.wait(delay):
                    try:
                        row = matching_instance(api, rental.row) or {}
                        sample = sample_usage(row, live.get("comfy"))
                        if stop.is_set():
                            return
                        with rental.lock:
                            rental.row["samples"].append(sample)
                            raw = rental.row.get("gpuSamples", [])
                            if raw:
                                sample = {**sample, **raw[-1], "at": sample["at"]}
                            rental.save(lastSample=sample)
                        throttled = 0
                        delay = 25
                    except VastError as exc:
                        if exc.status == 429:
                            delay = max(25, rate_limit_delay(exc, throttled))
                            throttled += 1

            def record_gpu(data):
                with rental.lock:
                    rental.row.setdefault("gpuSamples", []).append(data)

            monitor_thread = threading.Thread(target=monitor, daemon=True)
            wait_for_ssh(api, ssh, rental)
            rental.save(sshReadyAt=utc_now(), state="provisioning")
            monitor_thread.start()
            try:
                with ssh.gpu_monitor(record_gpu):
                    yield api, ssh, rental, live
            finally:
                stop.set()
                monitor_thread.join(timeout=3)

    @contextmanager
    def training(self, job, limits, profile):
        with self._connected(job, limits, requirements=profile) as (_, ssh, rental, _):
            yield ssh, rental

    @contextmanager
    def session(self, job, settings, *, training_minutes=None):
        requirements = None
        limits = VastLimits.from_settings(settings)
        if training_minutes is not None:
            settings_for_training = {**settings, "vastMinutes": training_minutes, "vastOffer": ""}
            limits = VastLimits.from_settings(settings_for_training, max_minutes=180)
            requirements = QWEN_DUAL_LORA if limits.model == QWEN_DUAL.id else QWEN_FP8_LORA
        with self._connected(job, limits, requirements=requirements) as (api, ssh, rental, live):
            job.log(f"Đang khởi tạo ComfyUI · {rental.profile.label}.")
            ssh.bootstrap(api, rental)
            with comfy_tunnel(api, ssh, rental) as (origin, reconnect):
                comfy = Comfy(origin, rental, rental.profile, reconnect=reconnect)
                wait_for_comfy(comfy, rental)
                live["comfy"] = comfy
                startup = time.monotonic() - rental.started
                rental.save(readyAt=utc_now(), startupSeconds=round(startup, 2), state="rendering")
                job.log("ComfyUI đã sẵn sàng. Đang xử lý ảnh chờ.")
                staged_loras = set()

                def record(batch, info, count):
                    row = {**info, "at": utc_now(), "batchSize": count, "items": [frame.tag for frame in batch],
                           "step": rental.row["step"]}
                    with rental.lock:
                        rental.row["batches"].append(row)
                        seconds = info.get("computeSeconds")
                        render_seconds = rental.row["renderSeconds"] + (
                            info.get("seconds", 0) if seconds is None else seconds
                        )
                        rental.save(lastBatch=row, renderSeconds=round(render_seconds, 2))
                    if info.get("error"):
                        rental.job.log(f"Batch {count} ảnh gặp lỗi · {info['error']}")
                    else:
                        rental.job.log(f"Batch {count} ảnh · {info['seconds']} giây · {', '.join(row['items'])}")

                def stage(adapter):
                    if adapter.sha256 in staged_loras:
                        return
                    with rental.work():
                        rental.job.log(f"Chép LoRA từ host Studio · {adapter.label}")
                        began = time.monotonic()
                        stage_lora(ssh, comfy, rental, adapter)
                        staged_loras.add(adapter.sha256)
                        rental.save(loraUploads=[*rental.row.get("loraUploads", []), {
                            "id": adapter.id, "label": adapter.label, "sha256": adapter.sha256,
                            "seconds": round(time.monotonic() - began, 2),
                        }])

                def render(frames, accept):
                    with rental.work():
                        tag = rental.job.data["step"]
                        steps = list(dict.fromkeys([*rental.row["steps"], tag]))
                        rental.save(state="rendering", step=tag, steps=steps)
                        maximum = min(rental.limits.batch, rental.profile.max_batch)
                        for adapter in (adapter for frame in frames for adapter in frame.loras):
                            stage(adapter)
                        for frame, data in comfy.batches(frames, maximum, record):
                            rental.checkpoint()
                            accept(frame.tag, data)
                            rental.save(images=rental.row["images"] + 1)

                def train(perform):
                    with rental.work():
                        live.pop("comfy", None)
                        result = perform(ssh, rental)
                        rental.checkpoint()
                        reply = ssh.remote("supervisorctl start comfyui || "
                                           "supervisorctl status comfyui | grep -qE 'comfyui +RUNNING'")
                        if reply is None or reply.returncode != 0:
                            raise VastError("Đã lưu LoRA nhưng chưa mở lại được ComfyUI. Bấm tiếp tục để dựng với file đã lưu.")
                        wait_for_comfy(comfy, rental)
                        live["comfy"] = comfy
                        rental.save(state="rendering", comfyResumedAt=utc_now())
                        return result

                with rental.lock:
                    rental.busy = 0
                    rental.last_work = time.monotonic()
                yield ImageSession(rental, render, train if requirements else None, stage)
