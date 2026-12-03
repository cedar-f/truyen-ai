"""Collect a completed trainer artifact from a Vast instance owned by the account."""
import shlex
import tempfile
import time
from pathlib import Path, PurePosixPath

from ..lora_library import CHUNK_BYTES, MAX_BYTES, SHA256
from ..store import StoryError
from .vast import VastAPI, VastError
from .worker import SSH, port_for_ssh


def training_output(value):
    if not isinstance(value, str) or not 1 <= len(value) <= 600:
        raise StoryError("Nhập đường dẫn tuyệt đối của file .safetensors trên máy train.")
    path = PurePosixPath(value)
    if (not path.is_absolute() or path.suffix.lower() != ".safetensors" or ".." in path.parts
            or any(ord(letter) < 32 for letter in value) or "\\" in value):
        raise StoryError("Nhập đường dẫn Linux tuyệt đối của file .safetensors trên máy train.")
    return str(path)


def _address(api, instance):
    row = next((row for row in api.instances() if str(row.get("id")) == str(instance)), None)
    if row is None:
        raise StoryError(f"Tài khoản Vast.ai của Studio không thấy máy #{instance}.")
    address = port_for_ssh(row)
    if address is None:
        raise StoryError("Máy train cần bật SSH trực tiếp trên Vast.ai.")
    return address


def _remove_key(api, instance, public_key, log):
    token = public_key.split()[:2]
    for attempt in range(3):
        try:
            rows = api.instance_keys(instance)
            for row in rows:
                if str(row.get("public_key", "")).split()[:2] == token:
                    api.detach(instance, row["id"])
                    return
        except VastError as exc:
            if exc.status == 404:
                return
            if attempt == 2:
                log(f"Chưa xác nhận gỡ được khóa SSH tạm trên máy #{instance}.")
                return
        if attempt < 2:
            time.sleep(1)


def receive(library, binding, ssh, folder, path, checkpoint, pause, log, *, wait_for_marker=True):
    quoted = shlex.quote(path)
    marker = shlex.quote(path + ".ready")
    probe = f"test -s {marker} && test -f {quoted} || exit 3; head -c 66 -- {marker}; stat -c ' %s' -- {quoted}"
    while True:
        checkpoint()
        result = ssh.remote(probe)
        if result is not None and result.returncode == 0:
            break
        if result is not None and result.returncode == 3 and not wait_for_marker:
            raise StoryError("Trainer báo xong nhưng chưa có file LoRA cuối và xác nhận SHA-256.")
        if result is not None and result.returncode not in (3, 255):
            raise StoryError("Không đọc được xác nhận từ thư mục chứa LoRA trên máy train.")
        pause()
    try:
        checksum, bytes_text = result.stdout.decode("ascii").split()
        size = int(bytes_text)
        if not SHA256.fullmatch(checksum) or not 0 < size <= MAX_BYTES:
            raise ValueError
    except (ValueError, UnicodeError) as exc:
        raise StoryError("Xác nhận trainer cần SHA-256 và file LoRA không quá 2 GiB.") from exc

    target = folder / "from-vast.safetensors"
    log("Đang tải LoRA thẳng về máy Studio.")
    for attempt in range(2):
        if ssh.transfer(f"cat -- {quoted}", checkpoint, destination=target, limit=size) and target.stat().st_size == size:
            break
        if not attempt:
            log("Kết nối gửi LoRA gián đoạn. Thử lại một lần.")
            pause()
    else:
        raise StoryError("File LoRA chưa tải đủ sau hai lần thử.")
    with target.open("rb") as source:
        return library.import_file(iter(lambda: source.read(CHUNK_BYTES), b""), binding,
                                   expected=checksum, checkpoint=checkpoint)


def collect(library, binding, instance, path, minutes, job):
    api = VastAPI()
    address = _address(api, instance)
    api.instance_keys(instance)
    deadline = time.monotonic() + minutes * 60

    def checkpoint():
        job.checkpoint()
        if time.monotonic() >= deadline:
            raise StoryError("Hết thời gian chờ nhận file LoRA từ máy train.")

    def pause():
        job.cancel.wait(3)
        checkpoint()

    with tempfile.TemporaryDirectory(prefix="studio-lora-") as temporary:
        folder = Path(temporary)
        ssh = SSH(folder)
        try:
            api.attach(instance, ssh.public_key)
            job.log(f"Đang kết nối máy train Vast.ai #{instance}.")
            while True:
                checkpoint()
                if ssh.connect(address):
                    break
                pause()
            job.log("Đang chờ trainer xác nhận file LoRA đã ghi xong.")
            return receive(library, binding, ssh, folder, path, checkpoint, pause, job.log)
        finally:
            _remove_key(api, instance, ssh.public_key, job.log)
