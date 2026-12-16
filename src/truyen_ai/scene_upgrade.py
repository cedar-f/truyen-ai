"""Selective upgrade of unfinished Director storyboards. No retiming or redraws."""
from copy import deepcopy

from . import character_design, design_library, scene_design, sequence_review
from .prompt_library import image_prompt_file
from .store import StoryError, write_json


def eligible(run, plan):
    direction = (plan or {}).get("direction", {})
    return (direction.get("version") == 7 and direction.get("edition", "7.0") in ("7.0", "7.1", "7.2", "7.3")
            and not (run.path / "published.json").exists()
            and not (run.path / "studio" / "candidate.json").exists()
            and any(j["kind"] == "shot" and not j["file"] and not j.get("custom_prompt")
                    for j in plan["jobs"]))


def _template(run, plan, scene):
    from .workflow import prompts_from_script
    request = dict(style=run.plan_style(plan), scenes=[dict(scene, acting=run.acting(scene))], new_characters=[])
    return prompts_from_script(request)["shots"][0]["prompt"].strip()


def targets(run, plan):
    """Leave every image, authored prompt and exported prompt file intact."""
    jobs = {job["id"]: job for job in plan["jobs"]}
    tags = []
    for scene in plan["scenes"]:
        tag = scene["scene_id"]
        job = jobs[tag]
        if (job["file"] or job["approved"] or job.get("custom_prompt") or job.get("director_lock")
                or scene.get("shot_override") or job.get("image_repair") or job.get("directorHistory")
                or image_prompt_file(run.path, plan["script_hash"], tag).exists()):
            continue
        if job["prompt"] == scene["shot"] or job["prompt"] == _template(run, plan, scene):
            tags.append(tag)
    return tags


def candidate(run, before, agent):
    if not eligible(run, before) or not (tags := targets(run, before)):
        return None
    plan = deepcopy(before)
    world = plan["direction"]["world"]
    design = character_design.saved(run, before)
    profiles = design_library.profiles(run)
    scene_design.prepare(run, agent, world, run.scenes(run.approved()), profiles, design)
    settings = {row["id"]: row for row in world["scenes"]}
    states = {(s["character_id"], s["timeline"]): s for s in plan["states"]}
    last = {}
    selected = set(tags)
    for scene in plan["scenes"]:
        tag = scene["scene_id"]
        for actor in scene["cast"]:
            last[actor["character_id"], actor["timeline"]] = (tag, actor)
        if tag not in selected:
            continue
        setting = settings[scene["source_scene_id"]]
        if override := scene.get("frame_setting"):
            override["occasion"] = setting["occasion"]
        scene_design.bind(scene, setting)
        job = run.job(plan, tag)
        if job["prompt"] != scene["shot"]:
            job["prompt"] = _template(run, plan, scene)
    for key, (tag, actor) in last.items():
        if tag in selected and key in states:
            states[key].update(outfit=actor["outfit"], props=actor["props"])
    plan["direction"]["edition"] = "7.4"
    plan["scene_upgrade"] = dict(previous=before["direction"].get("edition", "7.0"),
                                 revision=run.image_plan_hash(before), applied=tags)
    sequence_review.verify_coverage(run, plan)
    return plan


def migrate(run, before, agent, job):
    revised = candidate(run, before, agent)
    if revised is None:
        return 0
    report = revised["scene_upgrade"]
    job.checkpoint(between_sections=True)
    with run.store.image_lock(run.story_id):
        current = run.plan()
        if current != before or not eligible(run, current) or targets(run, current) != report["applied"]:
            raise StoryError("Storyboard đã thay đổi trong khi nâng cấp. Hãy tải lại.")
        backup = run.path / "versions" / ("pre-v7.4-" + report["revision"][:14])
        if not (backup / "image-jobs.json").exists():
            write_json(backup / "image-jobs.json", current)
        write_json(run.path / "image-jobs.json", revised)
    count = len(report["applied"])
    job.log(f"Studio 7.4 · Áp dụng tạo hình theo hoàn cảnh cho {count} khung chưa vẽ. Giữ các ảnh đã tạo.")
    job.result_saved()
    return count
