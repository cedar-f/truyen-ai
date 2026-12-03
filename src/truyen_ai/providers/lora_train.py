"""Run the pinned LoRA recipe on a disposable, metered Vast.ai worker."""
import re
import shlex
import time

from .gpu_profiles import ImageProfile, QWEN, QWEN_FP8
from .lora_collect import receive
from .vast import VastDeadline, VastError, VastLimits, utc_now

PROFILE = ImageProfile("qwen-2511-lora-training", "Qwen-Image-Edit-2511 · train LoRA", 120, 47000, 60000,
                       QWEN.download_gb, 1, QWEN.gpus, {})
WORKDIR = "/workspace/studio-lora"
FINAL = f"{WORKDIR}/output/studio-final.safetensors"
PHASES = {"setup": "cài trainer và tải model nền", "cache": "chuẩn bị dữ liệu trên GPU",
          "train": "train LoRA", "done": "xác nhận file cuối"}


def limits_for(config, minutes):
    settings = config["settings"]
    if config["needsReview"] or settings.get("imageProvider") != "vast" or settings.get("vastModel") != QWEN_FP8.id:
        raise VastError("Lưu Cấu hình ảnh của dự án với Vast.ai và Qwen-Image-Edit-2511 FP8 mixed trước khi train LoRA.")
    if type(minutes) is not int or not 20 <= minutes <= 180:
        raise VastError("Nhập giới hạn thuê train từ 20 đến 180 phút.")
    # Use the project price range. Training has its own GPU requirements and time window.
    return VastLimits.from_settings({"vastRate": settings.get("vastRate", VastLimits.rate),
                                     "vastMinRate": settings.get("vastMinRate", VastLimits.min_rate),
                                     "vastMinutes": minutes, "vastBatch": 1}, max_minutes=180)


def _start(ssh, rental, archive, steps, workdir):
    folder = shlex.quote(workdir)
    upload = f"mkdir -p {folder} && tar -xf - -C {folder}"
    if not ssh.transfer(upload, rental.checkpoint, source=archive):
        raise VastError("Chưa gửi được bộ ảnh train lên Vast.ai.")
    rental.checkpoint()
    remaining = rental.remaining()
    if remaining < 5:
        raise VastDeadline("Đã hết thời gian khởi động trainer LoRA trong lượt thuê này.")
    command = (f"timeout --kill-after=8s {remaining}s bash train.sh {steps} {WORKDIR}/resources; code=$?; "
               "printf '%s\\n' \"$code\" >status.tmp && mv status.tmp status")
    result = ssh.remote(f"cd {folder} && (nohup bash -c {shlex.quote(command)} </dev/null >trainer.log 2>&1 &)")
    if result is None or result.returncode != 0:
        raise VastError("Chưa khởi động được trainer LoRA trên Vast.ai.")


def _wait(ssh, rental, job, steps, started, workdir):
    probe = (f"cd {shlex.quote(workdir)} && printf '%s %s %s\\n' \"$(cat phase 2>/dev/null || echo pending)\" "
             "\"$(cat status 2>/dev/null || echo running)\" \"$(cat training-seconds 2>/dev/null || echo 0)\" "
             "; tail -c 3500 trainer.log")
    stage = None
    completed = -1
    interval = re.compile(rf"(?<!\d)(\d+)/{steps}\s*\[")
    while True:
        rental.checkpoint()
        result = ssh.remote(probe)
        if result is not None and result.returncode == 0:
            header, _, log = result.stdout.decode("utf-8", errors="replace").partition("\n")
            phase, status, seconds = header.split()
            if phase != stage and phase in PHASES:
                job.log(f"Đang {PHASES[phase]}.")
                stage = phase
                if phase == "train":
                    now = time.monotonic()
                    fields = {"state": "training", "trainStartedAt": utc_now(),
                              "trainPrepSeconds": round(now - started, 2)}
                    if rental.row["purpose"] == "lora-training":
                        fields.update(readyAt=fields["trainStartedAt"], startupSeconds=round(now - rental.started, 2))
                    rental.save(**fields)
            if phase == "train" and (counters := interval.findall(log)):
                current = max(int(value) for value in counters)
                if completed < current <= steps:
                    completed = current
                    job.progress("lora-training", "Đang train LoRA.", completed, steps)
            if status == "0" and phase == "done":
                rental.save(state="collecting", trainingSeconds=int(seconds), trainCompleted=steps)
                job.progress("lora-training", "Đang xác nhận file cuối.", steps, steps)
                return
            if status.isdigit():
                detail = re.sub(r"https?://\S+", "[URL]", log).strip().splitlines()
                raise VastError(f"Trainer LoRA dừng ở bước {PHASES.get(phase, 'khởi động')} (mã {status}). "
                                + " ".join(detail[-4:])[-500:])
        rental.pause(5)


def train(worker, library, binding, folder, archive, limits, job):
    metadata = binding["training"]
    if row := library.trained(metadata["fingerprint"]):
        job.log("Đã có LoRA train từ đúng bộ ảnh và cấu hình này. Dùng lại file trên host.")
        return row
    job.log(f"Đã chuẩn bị {metadata['images']} ảnh riêng của nhân vật · {metadata['steps']} bước train.")
    with worker.training(job, limits, PROFILE) as (ssh, rental):
        return train_connected(library, binding, folder, archive, job, ssh, rental)


def train_connected(library, binding, folder, archive, job, ssh, rental, *, workdir=WORKDIR):
    metadata = binding["training"]
    started = time.monotonic()
    rental.save(state="training-setup", trainImages=metadata["images"], trainSteps=metadata["steps"],
                trainCompleted=0, trainingSeconds=None, trainCharacter=binding["name"])
    _start(ssh, rental, archive, metadata["steps"], workdir)
    try:
        _wait(ssh, rental, job, metadata["steps"], started, workdir)
    finally:
        if rental.row["state"] == "training":
            elapsed = time.monotonic() - started - rental.row["trainPrepSeconds"]
            rental.save(trainingSeconds=round(max(0, elapsed), 2))
    artifact = f"{workdir}/output/studio-final.safetensors"
    row = receive(library, binding, ssh, folder, artifact, rental.checkpoint, lambda: rental.pause(3), job.log,
                  wait_for_marker=False)
    trained = {"id": row["id"], "label": row["name"], "sha256": row["sha256"], "images": metadata["images"],
               "steps": metadata["steps"], "seconds": rental.row["trainingSeconds"]}
    rental.save(trainedLora=trained, trainedLoras=[*rental.row.get("trainedLoras", []), trained])
    return row
