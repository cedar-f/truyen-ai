"""Prepare a missing character LoRA before drawing that character's next frame."""
import io
import json
import tempfile
from pathlib import Path

from . import lora_training
from .contracts import TEXT, array, obj, validate
from .lora_library import LoraLibrary
from .prompt_library import prompt
from .providers.gpu_profiles import QWEN_EN_PROFILES
from .providers.lora_train import WORKDIR, train_connected
from .providers.vast import VastUnavailable
from .store import StoryError, digest, json_text, write_bytes
from .visual_prompts import language_profile

AUTO_STEPS = 300
AUTO_MINUTES = 120
TRAINABLE_STATUSES = {"Chờ mẫu", "Chờ bối cảnh", "Chờ ảnh", "Cần tạo lại", "Chờ duyệt"}
CHECKS = obj(items=array(obj(id=TEXT, usable={"type": "boolean"}, note=TEXT)))


def supported(config):
    settings = config["settings"]
    return (not config["needsReview"] and settings.get("imageProvider") == "vast"
            and settings.get("vastModel") in QWEN_EN_PROFILES)


class AutoLoraRun:
    def __init__(self, run, job, worker, provider):
        self.run, self.job, self.worker, self.provider = run, job, worker, provider
        self.library = LoraLibrary(run.store, run.story_id)
        self.checked = set()

    @staticmethod
    def _reference(plan, item):
        cast = item["references"]
        if item["kind"] == "shot" and len(cast) == 1:
            return plan["references"].get(cast[0])
        return None

    def needs_training_worker(self, plan, candidates):
        reused = {row["scene_id"] for row in plan["scenes"] if row.get("recall", {}).get("mode") == "reuse"}
        latest = self.run.store.references(self.run.story_id)
        for item, status in candidates:
            if item["id"] in reused or status not in TRAINABLE_STATUSES:
                continue
            reference = self._reference(plan, item)
            if not reference:
                continue
            current = latest.get(reference["character_id"], {})
            if reference["file"] and (current.get("version"), current.get("file")) != (reference["version"], reference["file"]):
                continue
            if not self.library.for_sample(reference):
                return True
        return False

    def prepare_for_shot(self, plan, item, session, options):
        reference = self._reference(plan, item)
        if not reference:
            return
        key = reference["character_id"], reference["version"]
        if key in self.checked:
            return
        self.checked.add(key)
        current = self.run.store.references(self.run.story_id).get(key[0], {})
        if (current.get("version"), current.get("file")) != (key[1], reference["file"]):
            self.job.log(f"Mẫu {reference['name']} trong chương thuộc phiên bản cũ. Đang dùng ảnh mẫu của chương.")
            return
        row = self.library.for_sample(reference)
        if row:
            if row.get("pendingActivation") and not row["approved"]:
                self._activate(session, row)
            elif not row["approved"]:
                self.job.log(f"{row['name']} đang tắt hoặc chờ duyệt. Đang dùng ảnh mẫu cho nhân vật này.")
            return
        if session.train is None:
            raise VastUnavailable("Máy hiện tại chỉ dùng để dựng ảnh. Bấm tiếp tục để chọn máy có thể train LoRA.")

        name = reference["name"]
        rental = session.rental
        if rental.remaining() < 120:
            self.job.log(f"Thời gian thuê còn ngắn để train {name}. Đang dùng ảnh mẫu cho nhân vật này.")
            return
        self.job.log(f"Chưa có LoRA cho {name} · mẫu v{reference['version']}. Đang chuẩn bị bộ ảnh train.")
        examples = lora_training.approved_examples(self.run.store, self.run.story_id, {key[0]: reference})[key[0]]
        reference_path = self.run.store.asset(reference["file"])
        control, samples = lora_training.collect_samples(self.run.store, reference, examples, (), rental.checkpoint,
                                                         skip_invalid=self.job.log)
        with tempfile.TemporaryDirectory(prefix="studio-lora-auto-") as temporary:
            folder = Path(temporary)
            if len(samples) < lora_training.MIN_IMAGES:
                self._complete_dataset(session, reference_path, control, samples, folder, options)
            if len(samples) < lora_training.MIN_IMAGES:
                self.job.log(f"Chỉ {len(samples)}/{lora_training.MIN_IMAGES} ảnh train của {name} đạt yêu cầu. "
                             "Đang dùng ảnh mẫu cho nhân vật này.")
                return
            binding = self.library.training_binding(reference)
            archive, metadata = lora_training.pack(folder, control, samples, binding, AUTO_STEPS, automatic=True)
            workdir = f"{WORKDIR}/run-{metadata['training']['fingerprint'][:24]}"
            row = session.train(lambda ssh, lease: train_connected(self.library, metadata, folder, archive, self.job,
                                                                  ssh, lease, workdir=workdir))
            self._activate(session, row)

    def _activate(self, session, row):
        session.rental.checkpoint()
        session.stage(self.library.adapter(row))
        session.rental.checkpoint()
        self.library.approve(row["id"], True)
        self.job.log(f"Đã bật {row['name']} cho khung tiếp theo.")
        self.job.result_saved()

    def _complete_dataset(self, session, reference_path, control, samples, folder, options):
        minimum = lora_training.MIN_IMAGES
        directions = prompt("lora-training-angles").splitlines()
        style = language_profile(self.library.folder.parent).get("canonical_style_en", "")
        cache_id = digest(json_text([digest(control), style, directions, session.rental.profile.manifest,
                                     prompt("lora-bootstrap-review", slots=""),
                                     prompt("lora-bootstrap-image", style="", direction="")]))[:24]
        cache = self.library.folder / "bootstrap" / cache_id
        by_tag = {f"angle-{index + 1:02d}": direction for index, direction in enumerate(directions)}
        control_hash = digest(control)

        def accept(tag, data):
            session.rental.checkpoint()
            try:
                photo = lora_training.normalized_image(io.BytesIO(data))
            except StoryError:
                self.job.log(f"Bỏ ảnh train {tag} vì ảnh nhỏ hoặc không đọc được.")
                return False
            key = digest(photo)
            if key != control_hash and key not in samples:
                samples[key] = (photo, by_tag[tag])
                return True
            return False

        unfinished = []
        for tag in by_tag:
            file = cache / (tag + ".png")
            if not file.is_file() or not accept(tag, file.read_bytes()):
                unfinished.append(tag)
            if len(samples) >= minimum:
                return

        # Generate only the shortfall first. The two extra angles are available if QA rejects candidates.
        while unfinished and len(samples) < minimum:
            slots = unfinished[:minimum - len(samples)]
            del unfinished[:len(slots)]
            frames = [self.worker.frame(f"lora-{tag}", prompt("lora-bootstrap-image", style=style, direction=by_tag[tag]),
                                        [reference_path], (1664, 928), profile=session.rental.profile)
                      for tag in slots]
            photos = {}
            session.draw(frames, lambda tag, data: photos.__setitem__(tag.removeprefix("lora-"), data))
            paths = []
            for tag in slots:
                file = folder / (tag + ".png")
                write_bytes(file, photos[tag])
                paths.append(file)
            for tag in self._review(session, reference_path, paths, slots, by_tag, options):
                data = photos[tag]
                if accept(tag, data):
                    write_bytes(cache / (tag + ".png"), data)
            self.job.log(f"Ảnh train đạt yêu cầu: {len(samples)}/{minimum}.")

    def _review(self, session, reference, paths, slots, by_tag, options):
        timeout = min(45, (session.rental.remaining() - 5) // 2)
        if timeout < 5:
            raise VastUnavailable("Máy sắp hết thời gian thuê trong lúc kiểm tra ảnh train. Bấm tiếp tục để dùng các ảnh đã lưu.")
        guidance = "\n".join(f"Ảnh {index + 2} · {tag} · {by_tag[tag]}" for index, tag in enumerate(slots))
        try:
            value = self.job.codex_turn(self.provider, prompt("lora-bootstrap-review", slots=guidance), options,
                                        label="Kiểm tra ảnh train LoRA", schema=CHECKS,
                                        images=[reference, *paths], timeout=timeout)
            result = json.loads(value["text"])
            validate(result, CHECKS, "Báo cáo ảnh train LoRA")
            checked = {row["id"]: row for row in result["items"]}
            if len(checked) != len(slots) or len(result["items"]) != len(slots) or checked.keys() != set(slots):
                raise StoryError("Báo cáo cần chứa đúng mã của từng ảnh được gửi.")
        except (StoryError, ValueError) as exc:
            self.job.log(f"Chưa kiểm định được ảnh train LoRA · {exc}")
            return []
        for tag in slots:
            if not checked[tag]["usable"]:
                self.job.log(f"Bỏ ảnh train {tag} · {checked[tag]['note'][:180]}")
        return [tag for tag in slots if checked[tag]["usable"]]
