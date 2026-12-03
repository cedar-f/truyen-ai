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
from .comfy import FLUX, WORKFLOWS, Comfy, Frame, frame_dimensions
from .vast import DISK_GB, Rental, RentalJournal, VastAPI, VastError, VastLimits, matching_instance, metric, release, utc_now

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
MODEL_NAME = "FLUX.2 Klein 4B FP8"


def bootstrap_script():
    commands = [
        "set -euo pipefail",
        'cd "${WORKSPACE:-/workspace}/ComfyUI"',
        "mkdir -p custom_nodes models",
        "cd models",
        "pids=()",
    ]
    for target, url in FLUX["models"].items():
        target, url = shlex.quote(target), shlex.quote(url)
        commands.extend([
            f"mkdir -p $(dirname {target})",
            f"if [ ! -s {target} ]; then",
            f"  (curl -fLsS --retry 2 --retry-delay 2 --connect-timeout 20 --max-time 950 {url} "
            f"-o {target}.part && mv {target}.part {target}) &",
            "  pids+=($!)",
            "fi",
        ])
    commands.extend([
        'for pid in "${pids[@]}"; do wait "$pid"; done',
        "cd ..",
        "cat > custom_nodes/studio_flux_batch.py <<'STUDIO_NODE'",
        (WORKFLOWS / "studio_flux_batch.py").read_text(encoding="utf-8"),
        "STUDIO_NODE",
        "supervisorctl restart comfyui",
    ])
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
            "test -e /tmp/studio-flux-started && exit 0; "
            "cat >/tmp/studio-flux.sh && touch /tmp/studio-flux-started && "
            "(nohup bash -c 'bash /tmp/studio-flux.sh; echo $? >/tmp/studio-flux-exit' "
            "</dev/null >/tmp/studio-flux.log 2>&1 &)"
        )
        while True:
            rental.checkpoint()
            result = self.remote(start, bootstrap_script())
            if result is not None and result.returncode == 0:
                break
            wait_for_ssh(api, self, rental, attach=False)
            rental.pause(2)
        while True:
            rental.checkpoint()
            result = self.remote(
                "if test -s /tmp/studio-flux-exit; then cat /tmp/studio-flux-exit; "
                "tail -c 750 /tmp/studio-flux.log; else echo LAUNCHING; fi"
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


def offer_cost(offer, limits):
    # Account for transferring the public weights as well as the quoted rental.
    setup_hours = (11 * 8000 / offer["inet_down"]) / 3600
    return offer["dph_total"] * (limits.minutes / 60 + setup_hours) + offer["inet_down_cost"] * 11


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
    while True:
        rental.checkpoint()
        try:
            options = comfy.request("/object_info/StudioFluxBatchConditioning")
            if "StudioFluxBatchConditioning" in options:
                return
        except VastError:
            pass
        rental.pause(1)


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
    def frame(tag, prompt, references, target):
        paths = list(dict.fromkeys(references))
        for path in paths:
            with Image.open(path) as image:
                image.verify()
        return Frame(tag, prompt, paths, *frame_dimensions(target))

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
                offers = api.offers(limits)
                if not offers:
                    raise VastError(f"Chưa có {limits.gpu} đủ cấu hình với giá tối đa {limits.rate:g} USD/giờ.")
                job.checkpoint()
                offer = min(offers, key=lambda item: offer_cost(item, limits))
                rental = Rental(self.journal.folder, job, limits, lambda data: job.update(gpu=data))
                rental.save(offerId=offer["id"], hourlyUsd=offer["dph_total"], diskGB=DISK_GB,
                            downloadUsdPerGB=offer["inet_down_cost"], uploadUsdPerGB=offer["inet_up_cost"])
                job.log(f"Đang thuê {limits.gpu} · {offer['dph_total']:.3f} USD/giờ · tối đa {limits.minutes} phút")
                try:
                    try:
                        instance = api.create(offer, template, rental.row["label"])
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

    def render(self, job, frames, settings, accept):
        if not frames:
            return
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
                job.log("Đang khởi tạo ComfyUI và tải trọng số FLUX.2.")
                ssh.bootstrap(api, rental)
                with ssh.tunnel() as origin, ssh.gpu_monitor(record_gpu):
                    comfy = Comfy(origin, rental)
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

                    for index, (frame, data) in enumerate(comfy.batches(frames, rental.limits.batch, record), 1):
                        rental.checkpoint()
                        accept(frame.tag, data)
                        rental.save(images=index)
            finally:
                stop.set()
                monitor_thread.join(timeout=3)
