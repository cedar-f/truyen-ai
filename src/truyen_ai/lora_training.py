"""Prepare training pairs from an approved character design and distinct example images."""
from __future__ import annotations

import io
import json
import tarfile
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

from .prompt_library import prompt
from .providers.gpu_profiles import WORKFLOWS
from .store import StoryError, digest, json_text
from .workflow import ChapterRun

MIN_IMAGES = 6
MAX_IMAGES = 24
MAX_IMAGE_BYTES = 12 * 1024**2
MAX_UPLOAD_BYTES = 64 * 1024**2
RECIPE = WORKFLOWS / "qwen-character-lora.sh"

DATASET = """[general]
resolution = [768, 768]
batch_size = 1
enable_bucket = true
bucket_no_upscale = true

[[datasets]]
image_jsonl_file = "dataset.jsonl"
cache_directory = "cache"
"""


def approved_examples(store, story, references):
    """Use shots still approved for the exact character sample used at training time."""
    examples = {character: {} for character in references}
    if not examples:
        return examples
    for chapter in reversed(store.chapters(story)):
        run = ChapterRun(store, story, chapter["number"])
        try:
            plan = run.plan()
        except (StoryError, FileNotFoundError):
            continue
        for item in plan["jobs"]:
            cast = item["references"]
            if len(cast) != 1 or cast[0] not in examples or not item["approved"]:
                continue
            character = cast[0]
            matches = examples[character]
            file = item["file"]
            if not file or file in matches or len(matches) >= MAX_IMAGES:
                continue
            current = references[character]
            previous = plan["references"][character]
            if (previous["version"], previous["file"]) != (current["version"], current["file"]):
                continue
            if run.job_status(plan, item) != "Đã duyệt":
                continue
            direction = item.get("prompt_exec", {}).get("exec_en", {})
            matches[file] = " ".join(direction.get(key, "") for key in (
                "camera", "pose_action", "expression", "lighting_mood",
            )).strip()[:1600]
        if all(len(matches) == MAX_IMAGES for matches in examples.values()):
            break
    return examples


def normalized_image(source):
    try:
        with Image.open(source) as original:
            width, height = original.size
            if (original.format not in {"PNG", "JPEG", "WEBP"} or getattr(original, "n_frames", 1) != 1
                    or min(width, height) < 384 or width * height > 24_000_000):
                raise StoryError("Ảnh train cần là PNG, JPEG hoặc WebP tĩnh, mỗi cạnh từ 384 px, tối đa 24 MP.")
            image = ImageOps.exif_transpose(original).convert("RGBA")
            image.thumbnail((1408, 1408), Image.Resampling.LANCZOS)
            background = Image.new("RGB", image.size, "white")
            background.paste(image, mask=image.getchannel("A"))
            output = io.BytesIO()
            background.save(output, format="JPEG", quality=92)
            return output.getvalue()
    except (OSError, UnidentifiedImageError, Image.DecompressionBombError) as exc:
        raise StoryError("Có ảnh train bị hỏng hoặc chưa đọc được. Chọn lại ảnh rồi thử lại.") from exc


def collect_samples(store, reference, examples, uploads, checkpoint, *, skip_invalid=None):
    control = normalized_image(store.asset(reference["file"]))
    control_hash = digest(control)
    samples = {}
    candidates = [(io.BytesIO(data), "") for data in uploads]
    candidates.extend((store.asset(file), direction) for file, direction in examples.items())
    for source, direction in candidates:
        checkpoint()
        try:
            photo = normalized_image(source)
        except StoryError:
            if skip_invalid is None or not isinstance(source, Path):
                raise
            skip_invalid(f"Bỏ ảnh train {source.name} vì ảnh nhỏ hoặc không đọc được.")
            continue
        key = digest(photo)
        if key != control_hash and key not in samples:
            samples[key] = (photo, direction)
        if len(samples) == MAX_IMAGES:
            break
    return control, samples


def pack(folder: Path, control, samples, binding, steps, *, automatic=False):
    if len(samples) < MIN_IMAGES:
        raise StoryError(f"Có {len(samples)} ảnh train khác nhau. Cần ít nhất {MIN_IMAGES} ảnh riêng của nhân vật, "
                         "ngoài mẫu chuẩn. Thêm ảnh từ nhiều góc trong Thư viện LoRA.")

    recipe = RECIPE.read_text(encoding="utf-8").encode()
    directions = {key: prompt("lora-character-caption", trigger=binding["trigger"], direction=direction).strip()
                  for key, (_, direction) in samples.items()}
    fingerprint = digest(json_text([binding, steps, digest(control), digest(recipe), digest(DATASET),
                                    list(directions.items())]))
    archive = folder / "training.tar"
    with tarfile.open(archive, "w") as package:
        def add(name, data):
            info = tarfile.TarInfo(name)
            info.size = len(data)
            package.addfile(info, io.BytesIO(data))

        add("train.sh", recipe)
        add("dataset.toml", DATASET.encode())
        add("reference.jpg", control)
        rows = []
        for number, (key, (photo, _)) in enumerate(samples.items(), 1):
            name = f"images/{number:03d}.jpg"
            add(name, photo)
            rows.append(json.dumps({"image_path": name, "control_path": "reference.jpg", "caption": directions[key]},
                                   ensure_ascii=False))
        add("dataset.jsonl", ("\n".join(rows) + "\n").encode())
    training = {"fingerprint": fingerprint, "steps": steps, "images": len(samples)}
    if automatic:
        training["automatic"] = True
    return archive, {**binding, "training": training}


def prepare(folder: Path, store, reference, examples, uploads, binding, steps, checkpoint):
    control, samples = collect_samples(store, reference, examples, uploads, checkpoint)
    return pack(folder, control, samples, binding, steps)
