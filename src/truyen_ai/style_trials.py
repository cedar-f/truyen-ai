"""Repeatable Style LoRA comparisons on saved project inputs."""
from dataclasses import replace

from .image_masks import mask_box
from .lora_library import LoraLibrary, STYLE_MODES
from .providers.gpu_profiles import QWEN_2512, QWEN_DUAL, QWEN_FP8
from .store import StoryError, write_bytes
from .studio_state import media_url
from .visual_prompts import VI_MARKS


def approved_images(run):
    plan = run.plan()
    return [{"id": item["id"], "title": item["title"], "revision": run.image_request(plan, item)["revision"]}
            for item in run.image_jobs(plan) if item["kind"] == "shot" and run.job_status(plan, item) == "Đã duyệt"]


def start(studio, story, chapter, body):
    mode, tag = body.get("mode"), body.get("id")
    seed = body.get("seed", 42)
    prompt = body.get("prompt", "")
    if not isinstance(mode, str) or mode not in STYLE_MODES or type(seed) is not int or not 0 <= seed < 2**52:
        raise StoryError("Chọn chế độ thử và seed nguyên hợp lệ.")
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 3000 or VI_MARKS.search(prompt):
        raise StoryError("Nhập prompt thử bằng tiếng Anh, tối đa 3.000 ký tự.")
    with studio.jobs.while_idle(story, include_images=True, all_jobs=True):
        library = LoraLibrary(studio.store, story)
        asset = library.style_asset(tag)
        adapter = library.adapter(asset)
        checkpoint, checksum, strengths = STYLE_MODES[mode]
        profile = QWEN_2512 if mode == "NEW_2512" else QWEN_FP8
        image_settings = studio.get_image_settings(story)["settings"]
        settings = dict(image_settings)
        rental_profile = QWEN_DUAL
        if settings.get("vastModel") != rental_profile.id:
            settings.pop("vastOffer", None)
        settings["vastModel"] = rental_profile.id
        paths, region, input_revision = [], None, ""
        if mode != "NEW_2512":
            run = studio.chapter(story, chapter)
            plan = run.plan()
            item = run.job(plan, body.get("shot"))
            if item["kind"] != "shot" or run.job_status(plan, item) != "Đã duyệt":
                raise StoryError("Chọn khung đã duyệt của chương làm đầu vào thử Edit-2511.")
            inputs = run.image_request(plan, item, with_previous="approved")
            input_revision = inputs["revision"]
            if body.get("revision") != run.image_request(plan, item)["revision"]:
                raise StoryError("Ảnh mẫu vừa đổi. Nạp lại thư viện LoRA.")
            ordered = sorted(inputs["references"], key=lambda ref: {
                "background": 0, "base": 0, "character": 1, "layout": 2,
            }.get(ref["role"], 3))
            candidates = [studio.store.asset(ref["file"]) for ref in ordered if ref["file"]]
            if mode == "MASK_INPAINT":
                region = mask_box(body.get("box"))
                if not region:
                    raise StoryError("Chọn vùng sửa trước khi thử Style LoRA với mask.")
                paths = list(dict.fromkeys([studio.store.asset(item["file"]), *candidates]))[:3]
            else:
                paths = list(dict.fromkeys(candidates))[:3]
                if len(paths) < 2:
                    raise StoryError("Khung thử đa tham chiếu cần từ hai ảnh nguồn đã duyệt.")
        prompt = ", ".join(filter(None, (adapter.trigger, prompt.strip())))
        frames = [studio.gpu_worker.frame(
            f"style-{index + 1}", prompt, paths, (1664, 928), profile=profile, region=region, seed=seed,
            loras=(replace(adapter, strength=strength),) if strength else (),
        ) for index, strength in enumerate(strengths)]

        def perform(job):
            samples = []
            folder = library.folder / "style-trials" / job.id
            job.configure_model({"model": profile.label})
            job.set_model(profile.label)

            def saved(tag, content):
                job.checkpoint()
                index = int(tag.rsplit("-", 1)[-1]) - 1
                path = folder / f"{tag}.png"
                write_bytes(path, content)
                samples.append({"strength": strengths[index], "image": media_url(studio.store.relative(path))})
                job.progress("style-trial", tag, len(samples), len(frames), saved=True)

            job.log(f"Thử Style LoRA · {mode} · {len(frames)} ảnh cùng seed {seed}")
            with studio.gpu_worker.session(job, settings) as session:
                session.draw(frames, saved)
            job.checkpoint()
            result = {"id": job.id, "seed": seed, "checkpoint": checkpoint, "checkpointSha256": checksum,
                      "samples": samples, "prompt": prompt, "inputRevision": input_revision,
                      "chapter": chapter, "shot": body.get("shot", ""), "box": region}
            library.save_style_trial(asset["id"], asset["sha256"], mode, result)
            job.update(message="Đã lưu ảnh thử. Chọn mức strength để duyệt.")

        return studio.jobs.start(story, 0, "lora", perform, scope="1", surface="style-trial")
