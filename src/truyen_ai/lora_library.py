"""Version and verify local LoRA weights before a Vast worker can use them."""
from __future__ import annotations

import hashlib
import json
import math
import re
import tempfile
from dataclasses import dataclass, replace
from pathlib import Path

from .store import StoryError, digest, read_json, write_json
from .providers.gpu_profiles import EDIT_FP8_SHA, NEW_FP8_SHA

MODEL = "Qwen-Image-Edit-2511"
STYLE_MODES = {
    "NEW_2512": ("qwen-image-2512", NEW_FP8_SHA, (0.0, 0.60, 0.85)),
    "EDIT_2511": ("qwen-image-edit-2511", EDIT_FP8_SHA, (0.0, 0.50)),
    "MASK_INPAINT": ("qwen-image-edit-2511", EDIT_FP8_SHA, (0.0, 0.40)),
}
MAX_BYTES = 2 * 1024**3
CHUNK_BYTES = 1024**2
SHA256 = re.compile(r"[a-f0-9]{64}")
TRIGGER = re.compile(r"[A-Za-z0-9 _.,-]{0,120}")
WEIGHT = re.compile(r"^(.+)\.lora_(down|up|A|B)\.weight$")
DTYPE_BYTES = {
    "BOOL": 1, "I8": 1, "U8": 1, "F8_E4M3": 1, "F8_E5M2": 1, "F8_E8M0": 1,
    "BF16": 2, "F16": 2, "I16": 2, "U16": 2, "F32": 4, "I32": 4, "U32": 4,
    "F64": 8, "I64": 8, "U64": 8,
}


@dataclass(frozen=True)
class Adapter:
    id: str
    label: str
    path: Path
    sha256: str
    strength: float
    trigger: str

    @property
    def filename(self):
        return f"studio-{self.sha256}.safetensors"


def _unique_pairs(pairs):
    value = dict(pairs)
    if len(value) != len(pairs):
        raise ValueError("duplicate tensor")
    return value


def verify_weights(path, base_model=""):
    """Read the safetensors index, with checks for truncation and LoRA weights."""
    try:
        size = path.stat().st_size
        with path.open("rb") as source:
            length = int.from_bytes(source.read(8), "little")
            if not 2 <= length <= min(16 * CHUNK_BYTES, size - 8) or size > MAX_BYTES:
                raise ValueError("header size")
            raw = source.read(length)
        if not raw.startswith(b"{"):
            raise ValueError("header")
        tensors = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_pairs)
        metadata = tensors.pop("__metadata__", {})
        if not isinstance(metadata, dict) or any(not isinstance(value, str) for value in metadata.values()):
            raise ValueError("metadata")
        spans, pairs = [], {}
        for name, tensor in tensors.items():
            start, end = tensor["data_offsets"]
            shape = tensor["shape"]
            width = DTYPE_BYTES[tensor["dtype"]]
            if (type(start) is not int or type(end) is not int or not 0 <= start <= end <= size - 8 - length
                    or not isinstance(shape, list) or len(shape) > 32
                    or any(type(axis) is not int or axis < 0 or axis > MAX_BYTES for axis in shape)
                    or end - start != width * math.prod(shape)):
                raise ValueError("tensor layout")
            spans.append((start, end))
            pair = WEIGHT.fullmatch(name)
            if pair and end > start and "transformer_blocks" in pair[1]:
                key = "kohya" if pair[2] in {"up", "down"} else "peft"
                pairs.setdefault((pair[1], key), set()).add(pair[2])
        cursor = 0
        for start, end in sorted(spans):
            if start != cursor:
                raise ValueError("tensor offset")
            cursor = end
        if cursor != size - 8 - length:
            raise ValueError("tensor size")
    except (ValueError, TypeError, KeyError, RecursionError, AttributeError) as exc:
        raise StoryError("File safetensors không hợp lệ hoặc chưa ghi xong.") from exc
    if not any(len(pair) == 2 for pair in pairs.values()):
        raise StoryError("Chưa tìm thấy cặp trọng số LoRA cho khối Qwen trong file này.")
    if base_model and any(re.search(r"(?:^|[._])(?:down_blocks|up_blocks|mid_block)[._]|^lora_te[12]_",
                                   name) for name in tensors):
        raise StoryError("Các lớp LoRA trong file thuộc một kiến trúc khác Qwen-Image.")
    for key in ("modelspec.architecture", "ss_base_model_version"):
        declared = metadata.get(key, "")
        family = re.sub(r"[^a-z0-9]", "", declared.lower())
        expected = (base_model or MODEL).lower().replace("-", "")
        original = base_model == "qwen-image-20b-base" and "qwenimage2508" in family
        if (any(word in family for word in ("qwenimage21", "sdxl", "stablediffusion", "flux", "noobai", "illustrious"))
                or re.search(r"qwenimage(?:edit)?\d{4}", family) and expected not in family and not original):
            raise StoryError(f"File khai báo model nền {declared[:100]}. Kiểm tra checkpoint gốc của LoRA.")


class LoraLibrary:
    def __init__(self, store, story):
        self.store, self.story = store, story
        self.folder = store.story_dir(story) / "loras"
        self.index = self.folder / "index.json"

    def _rows(self):
        try:
            return read_json(self.index)
        except FileNotFoundError:
            return []

    def _weight_path(self, checksum, *, shared=False):
        if not SHA256.fullmatch(checksum):
            raise StoryError("Mã kiểm tra file LoRA chưa hợp lệ.")
        folder = self.store.data / "_studio" / "style-lora" if shared else self.folder
        return folder / f"{checksum}.safetensors"

    def _row_path(self, row):
        return self._weight_path(row["sha256"], shared=row.get("sharedStyle", False))

    def binding(self, value, filename):
        story = self.store.story(self.story)
        kind, character = value.get("kind"), value.get("character", "")
        if kind not in ("style", "character"):
            raise StoryError("Chọn LoRA phong cách hoặc nhân vật.")
        name = value.get("name") or filename
        trigger = value.get("trigger", "")
        try:
            strength = float(value.get("strength", 0.85))
        except (TypeError, ValueError) as exc:
            raise StoryError("Nhập mức LoRA từ 0,05 đến 2.") from exc
        if not isinstance(name, str) or not 1 <= len(name.strip()) <= 120 or not isinstance(character, str):
            raise StoryError("Nhập tên LoRA hợp lệ.")
        if not isinstance(trigger, str) or not TRIGGER.fullmatch(trigger) or not 0.05 <= strength <= 2:
            raise StoryError("Dùng từ khóa tiếng Anh và mức LoRA từ 0,05 đến 2.")
        reference = self.store.references(self.story).get(character) if kind == "character" else None
        if kind == "character" and (not reference or not self.store.asset(reference["file"]).is_file()):
            raise StoryError("Duyệt mẫu nhân vật trong thư viện trước khi gắn LoRA.")
        binding = {
            "name": name.strip(), "model": MODEL, "kind": kind, "character": character if reference else "",
            "sampleVersion": reference["version"] if reference else 0,
            "styleVersion": "" if reference else digest(story["style"]),
            "trigger": trigger.strip(), "strength": strength,
        }
        if base := value.get("baseModel"):
            if kind != "style" or base not in {"qwen-image-2512", "qwen-image-edit-2511", "qwen-image-20b-base"}:
                raise StoryError("Chọn checkpoint nền hợp lệ cho Style LoRA.")
            license_note = value.get("license", "").strip()
            if len(license_note) > 160:
                raise StoryError("Ghi giấy phép tối đa 160 ký tự.")
            binding.update(model=base, scopedStyle=True, sharedStyle=value.get("shared") in ("1", True),
                           license=license_note)
        return binding

    def training_binding(self, reference):
        character = reference["character_id"]
        trigger = f"studio_{character.replace('-', '_')[:48]}_{digest(character)[:6]}"
        name = f"{reference['name'][:85]} · LoRA mẫu v{reference['version']}"
        binding = self.binding({"kind": "character", "character": character, "trigger": trigger}, name)
        if binding["sampleVersion"] != reference["version"]:
            raise StoryError("Mẫu nhân vật vừa thay đổi. Chạy tiếp với phiên bản đang được dùng trong chương.")
        return binding

    def import_file(self, chunks, binding, *, expected=None, checkpoint=lambda: None):
        if expected is not None and not SHA256.fullmatch(expected):
            raise StoryError("SHA-256 của file LoRA chưa hợp lệ.")
        self.folder.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".import-", dir=self.folder) as temporary:
            staged = Path(temporary) / "upload.safetensors"
            checksum, size = hashlib.sha256(), 0
            with staged.open("wb") as target:
                for block in chunks:
                    checkpoint()
                    size += len(block)
                    if size > MAX_BYTES:
                        raise StoryError("File LoRA vượt quá 2 GiB.")
                    target.write(block)
                    checksum.update(block)
            key = checksum.hexdigest()
            if expected and key != expected:
                raise StoryError("SHA-256 sau khi tải về sai. Kiểm tra file train rồi thử lại.")
            verify_weights(staged, binding["model"] if binding.get("scopedStyle") else "")
            checkpoint()
            with self.store.lock(self.story, timeout=3):
                entries = self._rows()
                duplicate = next((row for row in entries if row["sha256"] == key and all(
                    row.get(field) == value for field, value in binding.items()
                )), None)
                output = self._weight_path(key, shared=binding.get("sharedStyle", False))
                output.parent.mkdir(parents=True, exist_ok=True)
                saved = None
                if output.is_file() and output.stat().st_size == size:
                    with output.open("rb") as previous:
                        saved = hashlib.file_digest(previous, "sha256").hexdigest()
                if saved != key:
                    staged.replace(output)
                if duplicate:
                    return duplicate
                row = {**binding, "id": digest(f"{key}:{len(entries)}")[:24],
                       "sha256": key, "bytes": size, "approved": False}
                if binding.get("training", {}).get("automatic"):
                    row["pendingActivation"] = True
                write_json(self.index, [*entries, row])
                return row

    def trained(self, fingerprint):
        for row in reversed(self._rows()):
            if row.get("training", {}).get("fingerprint") != fingerprint:
                continue
            weight = self._weight_path(row["sha256"])
            if weight.is_file() and weight.stat().st_size == row["bytes"]:
                with weight.open("rb") as source:
                    if hashlib.file_digest(source, "sha256").hexdigest() == row["sha256"]:
                        return row
        return None

    def for_sample(self, reference):
        """Find a usable active or staged file for this exact character sample."""
        rows = [row for row in reversed(self._rows())
                if (row["kind"], row["model"], row["character"], row["sampleVersion"]) ==
                ("character", MODEL, reference["character_id"], reference["version"])]
        for row in sorted(rows, key=lambda row: (not row["approved"], not row.get("pendingActivation"))):
            path = self._weight_path(row["sha256"])
            if path.is_file() and path.stat().st_size == row["bytes"]:
                return row
        return None

    @staticmethod
    def _current(row, references, style):
        if row["kind"] == "style":
            return row["styleVersion"] == digest(style)
        return row["sampleVersion"] == references.get(row["character"], {}).get("version")

    def _status(self, row, references, style):
        if not self._row_path(row).is_file():
            return "missing"
        if not self._current(row, references, style):
            return "stale"
        return "approved" if row["approved"] else "draft"

    def view(self):
        story = self.store.story(self.story)
        refs = self.store.references(self.story)
        return {
            "model": MODEL, "folder": str(self.folder), "maxBytes": MAX_BYTES, "characters": list(refs.values()),
            "items": [{**row, "status": self._status(row, refs, story["style"])} for row in reversed(self._rows())],
        }

    def approve(self, tag, enabled):
        with self.store.lock(self.story, timeout=3):
            rows = self._rows()
            row = next((entry for entry in rows if entry["id"] == tag), None)
            if row is None:
                raise StoryError("Mở lại thư viện để chọn bản LoRA hiện có.")
            if row.get("scopedStyle"):
                raise StoryError("Duyệt Style LoRA theo từng chế độ trong tab Phong cách tranh.")
            if enabled:
                refs = self.store.references(self.story)
                if self._status(row, refs, self.store.story(self.story)["style"]) in {"missing", "stale"}:
                    raise StoryError("LoRA cần đúng phiên bản mẫu và còn file trước khi duyệt.")
                for entry in rows:
                    if (entry["kind"], entry["character"], entry["model"]) == (
                        row["kind"], row["character"], row["model"]
                    ):
                        entry["approved"] = False
                        entry.pop("pendingActivation", None)
            row["approved"] = enabled
            row.pop("pendingActivation", None)
            write_json(self.index, rows)

    def adapter(self, row):
        path = self._row_path(row)
        if not path.is_file() or path.stat().st_size != row["bytes"]:
            raise StoryError(f"Thiếu file LoRA đã duyệt của {row['name']}. Kiểm tra thư viện LoRA.")
        return Adapter(row["id"], row["name"], path, row["sha256"], row["strength"], row["trigger"])

    def style_asset(self, tag):
        row = next((row for row in self._rows() if row["id"] == tag and row.get("scopedStyle")), None)
        if not row:
            raise StoryError("Chọn bản Style LoRA đang có trong thư viện.")
        self.verify_adapter(self.adapter(row))
        return row

    @staticmethod
    def verify_adapter(adapter):
        with adapter.path.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != adapter.sha256:
                raise StoryError(f"File LoRA {adapter.label} đã đổi SHA-256. Nhập lại file.")

    def shared_styles(self):
        result = {}
        for story in self.store.stories():
            library = LoraLibrary(self.store, story["id"])
            for row in library._rows():
                if row.get("sharedStyle") and library._row_path(row).is_file():
                    result.setdefault((row["sha256"], row["model"]), {
                        **{key: row[key] for key in ("id", "name", "sha256", "model")}, "story": story["id"],
                    })
        return list(result.values())

    def attach_style(self, story, tag):
        self.store.story(story)
        source = LoraLibrary(self.store, story)
        shared = source.style_asset(tag)
        if not shared.get("sharedStyle"):
            raise StoryError("Style LoRA này chỉ được lưu cho bộ truyện nguồn.")
        binding = self.binding({"kind": "style", "baseModel": shared["model"], "shared": True,
                                **{key: shared[key] for key in ("name", "trigger", "strength", "license")}}, shared["name"])
        with source.adapter(shared).path.open("rb") as stream:
            return self.import_file(iter(lambda: stream.read(CHUNK_BYTES), b""), binding, expected=shared["sha256"])

    def save_style_trial(self, tag, checksum, mode, result):
        with self.store.lock(self.story, timeout=3):
            rows = self._rows()
            row = next(row for row in rows if row["id"] == tag)
            if row["sha256"] != checksum or not self._current(row, {}, self.store.story(self.story)["style"]):
                raise StoryError("Style LoRA hoặc phong cách của bộ truyện đã đổi. Chạy lại bài thử.")
            row.setdefault("styleTrials", {})[mode] = result
            write_json(self.index, rows)

    def approve_style(self, tag, mode, trial_id, strength):
        if not isinstance(mode, str) or mode not in STYLE_MODES:
            raise StoryError("Chọn chế độ kiểm thử LoRA.")
        checkpoint, checksum, strengths = STYLE_MODES[mode]
        if strength is not None:
            if type(strength) not in (int, float) or strength not in strengths:
                raise StoryError("Chọn một mức strength trong kết quả bài thử.")
            self.style_asset(tag)
        with self.store.lock(self.story, timeout=3):
            rows = self._rows()
            row = next((item for item in rows if item["id"] == tag and item.get("scopedStyle")), None)
            if not row:
                raise StoryError("Chọn bản Style LoRA đang có.")
            trial = row.get("styleTrials", {}).get(mode, {})
            if strength is not None and (not trial_id or trial.get("id") != trial_id
                    or trial.get("checkpointSha256") != checksum
                    or strength not in [sample["strength"] for sample in trial.get("samples", [])]
                    or not self._current(row, {}, self.store.story(self.story)["style"])):
                raise StoryError("Bài thử vừa đổi hoặc đã cũ. Mở lại trước khi duyệt.")
            for other in rows if strength is not None else (row,):
                other.get("verifiedCheckpoints", {}).get(checkpoint, {}).pop(mode, None)
            if strength is not None:
                row.setdefault("verifiedCheckpoints", {}).setdefault(checkpoint, {})[mode] = {
                    "strength": strength, "checkpointSha256": checksum, "trialId": trial_id,
                }
            write_json(self.index, rows)

    def style_selection(self, mode):
        checkpoint, checksum, _ = STYLE_MODES[mode]
        story_style = self.store.story(self.story)["style"]
        for row in self._rows():
            approval = row.get("verifiedCheckpoints", {}).get(checkpoint, {}).get(mode)
            if approval and approval["checkpointSha256"] == checksum and self._current(row, {}, story_style):
                return True, replace(self.adapter(row), strength=approval["strength"]) if approval["strength"] else None
        return False, None

    def for_image(self, plan, item, *, allow_missing_character=False):
        cast = item["references"]
        subjects = cast if item["kind"] == "shot" and len(cast) == 1 else []
        return self.select(MODEL, subjects, plan, allow_missing_character=allow_missing_character)

    def select(self, model, tags, plan, *, allow_missing_character=False):
        story = self.store.story(self.story)
        refs = self.store.references(self.story)
        planned = plan.get("references", {})
        wanted = set(tags)
        rows = [row for row in self._rows() if row["approved"] and row["model"] == model
                and self._current(row, refs, story["style"])]
        result = []
        for row in sorted(rows, key=lambda row: row["kind"] != "style"):
            name = row["character"]
            if name and (name not in wanted or row["sampleVersion"] != planned.get(name, {}).get("version")):
                continue
            if name and allow_missing_character:
                weight = self._weight_path(row["sha256"])
                if not weight.is_file() or weight.stat().st_size != row["bytes"]:
                    continue
            if all(adapter.sha256 != row["sha256"] for adapter in result):
                result.append(self.adapter(row))
        return tuple(result)
