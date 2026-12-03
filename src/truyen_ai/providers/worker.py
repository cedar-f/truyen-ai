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
from contextlib import contextmanager
from pathlib import Path

from filelock import Timeout
from PIL import Image

from ..store import StoryError
from .comfy import Comfy, Frame, frame_dimensions
from .gpu_profiles import KLEIN, QWEN, WORKFLOWS
from .vast import Rental, RentalJournal, VastAPI, VastError, VastLimits, VastUnavailable, matching_instance, metric, ranked_offers, release, utc_now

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
        target, url = shlex.quote(target), shlex.quote(url)
        commands.extend([
            f"mkdir -p $(dirname {target})",
            f"if [ ! -s {target} ]; then",
            f"  (curl -fLsS --retry 2 --retry-delay 2 --connect-timeout 20 --max-time {download_timeout} {url} "
            f"-o {target}.part && mv {target}.part {target}) &",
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


def wait_for_ssh(api, ssh, rental, *, attach=True):
    attached = not attach
    last = None
    while True:
        rental.checkpoint()
        instance = matching_instance(api, rental.row)
        if instance:
            status = instance.get("actual_status") or instance.get("cur_state") or "đang chuẩn bị"
            if status != last:
                rental.job.log(f"Vast.ai · {status}")
                last = status
            if not attached:
                api.attach(rental.row["instanceId"], ssh.public_key)
                attached = True
            if address := port_for_ssh(instance):
                if ssh.connect(address):
                    return
        rental.pause(5)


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
        for loader, field in (("UNETLoader", "unet_name"), ("CLIPLoader", "clip_name"), ("VAELoader", "vae_name")):
            options = comfy.request("/object_info/" + loader)
            types = options.get(loader, {}).get("input", {}).get("required", {}).get(field, [[]])
            names = types[1].get("options", []) if types[0] == "COMBO" else types[0]
            expected = rental.profile.manifest[field]
            if expected not in names:
                raise VastError(f"ComfyUI chưa nhận trọng số {expected}.")
        return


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
        sample.update(comfy.usage())
    return sample


class GPUWorker:
    def __init__(self, store):
        self.journal = RentalJournal(store.data, store.project / ".runtime")

    @staticmethod
    def frame(tag, prompt, references, target, *, profile=KLEIN, edit=False):
        paths = list(dict.fromkeys(references))
        for path in paths:
            with Image.open(path) as image:
                image.verify()
        size = tuple(max(n, minimum) for n, minimum in zip(target, (1792, 1008))) if profile == QWEN else target
        return Frame(tag, prompt, paths, *frame_dimensions(size), edit=edit)

    @contextmanager
    def _lease(self, job, settings):
        limits = VastLimits.from_settings(settings)
        try:
            with self.journal.lock, tempfile.TemporaryDirectory(prefix="studio-vast-") as folder:
                api = VastAPI()
                self.journal.recover_locked(api)
                job.checkpoint()
                ssh = SSH(folder)
                template = api.template()
                selected = next(ranked_offers(api, limits), None)
                if not selected:
                    if limits.offer_id:
                        raise VastUnavailable("Máy đã chọn hết chỗ, đổi giá hoặc đổi cấu hình. Tải lại danh sách máy của bước.")
                    raise VastUnavailable(f"Chưa có máy phù hợp trong tầm {limits.min_rate:g}–{limits.rate:g} USD/giờ.")
                profile, offer = selected
                job.checkpoint()
                rental = Rental(self.journal.folder, job, limits, profile, offer, lambda data: job.update(gpu=data))
                rental.save(offerId=offer["id"], hourlyUsd=offer["dph_total"], diskGB=profile.disk_gb,
                            downloadUsdPerGB=offer["inet_down_cost"], uploadUsdPerGB=offer["inet_up_cost"],
                            modelDownloadGB=profile.download_gb, maxHourlyUsd=limits.rate)
                job.log(f"Đang thuê {offer['gpu_name']} · {offer['dph_total']:.3f} USD/giờ · tối đa {limits.minutes} phút")
                try:
                    try:
                        instance = api.create(offer, template, rental.row["label"], profile)
                    except VastError as exc:
                        rental.save(creationUncertain=exc.status is None or exc.status >= 500)
                        raise
                    rental.save(instanceId=instance, createdAt=utc_now(), state="starting")
                    yield api, ssh, rental
                except BaseException as exc:
                    rental.save(error=str(exc)[:600])
                    raise
                finally:
                    try:
                        rental.save(state="destroying", destroyStartedAt=utc_now())
                        job.log(f"Đang thu hồi máy Vast.ai · {rental.row['label']}")
                    finally:
                        try:
                            release(api, rental.row)
                        finally:
                            rental.save()
                    job.log(f"Đã xác nhận thu hồi máy · {rental.row.get('instanceId', rental.row['label'])}")
        except Timeout as exc:
            raise VastError("Đang có lượt Vast.ai hoạt động. Chờ lượt hiện tại thu hồi máy rồi thử lại.") from exc

    @contextmanager
    def session(self, job, settings):
        with self._lease(job, settings) as (api, ssh, rental):
            stop = threading.Event()
            live = {}

            def monitor():
                while not stop.is_set():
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
                    except VastError:
                        pass
                    stop.wait(6)

            def record_gpu(data):
                with rental.lock:
                    rental.row.setdefault("gpuSamples", []).append(data)

            monitor_thread = threading.Thread(target=monitor, daemon=True)
            monitor_thread.start()
            try:
                wait_for_ssh(api, ssh, rental)
                rental.save(sshReadyAt=utc_now(), state="provisioning")
                job.log(f"Đang khởi tạo ComfyUI · {rental.profile.label}.")
                ssh.bootstrap(api, rental)
                with ssh.tunnel() as origin, ssh.gpu_monitor(record_gpu):
                    comfy = Comfy(origin, rental, rental.profile)
                    wait_for_comfy(comfy, rental)
                    live["comfy"] = comfy
                    startup = time.monotonic() - rental.started
                    rental.save(readyAt=utc_now(), startupSeconds=round(startup, 2), state="rendering")
                    job.log("ComfyUI đã sẵn sàng. Đang xử lý ảnh chờ.")

                    def record(batch, info, count):
                        row = {**info, "at": utc_now(), "batchSize": count, "items": [frame.tag for frame in batch]}
                        with rental.lock:
                            rental.row["batches"].append(row)
                            seconds = info.get("computeSeconds")
                            render_seconds = rental.row["renderSeconds"] + (
                                info.get("seconds", 0) if seconds is None else seconds
                            )
                            rental.save(lastBatch=row, renderSeconds=round(render_seconds, 2))
                        if info.get("error"):
                            job.log(f"Batch {count} ảnh gặp lỗi · {info['error']}")
                        else:
                            job.log(f"Batch {count} ảnh · {info['seconds']} giây · {', '.join(row['items'])}")

                    def render(frames, accept):
                        rental.checkpoint()
                        rental.save(state="rendering")
                        maximum = min(rental.limits.batch, rental.profile.max_batch)
                        for frame, data in comfy.batches(frames, maximum, record):
                            rental.checkpoint()
                            accept(frame.tag, data)
                            rental.save(images=rental.row["images"] + 1)

                    yield rental, render
            finally:
                stop.set()
                monitor_thread.join(timeout=3)
