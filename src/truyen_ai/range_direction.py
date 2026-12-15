"""Re-direct a contiguous passage without preparing the whole chapter again."""
from copy import deepcopy

from . import director, environment, scene_art, sequence_review
from .prompt_library import image_prompt_file
from .store import StoryError, write_json


def selection(plan):
    # Use group membership, not IDs or lexicographic order. Include Director's later cuts.
    ids = {tag for group in plan["scene_groups"].values() if group.get("passage") == plan["passage"]["revision"]
           for tag in group["shots"]}
    return [s["scene_id"] for s in plan["scenes"] if s["scene_id"] in ids]


def pending(run, plan):
    frames = set(selection(plan))
    if not frames:
        raise StoryError("Không còn đoạn truyện đã chọn.")
    items = [item for item in plan["jobs"] if item["id"] in frames]
    backgrounds = {plan["scene_groups"][item["group"]]["background"] for item in items}
    refs = {k for item in items for k in item["references"]}
    required = frames | backgrounds | {"ref-" + k for k in refs}
    for item in reversed(run.image_jobs(plan)):
        if item["id"] in required:
            required.update("ref-" + k for k in item["references"])
            if item.get("base_id") and not item.get("base"):
                required.add(item["base_id"])
    return set(run.pending_images(plan)) & required


def interval(run, plan, first, last):
    ids = [s["scene_id"] for s in plan["scenes"]]
    if not plan.get("direction") or first not in ids or last not in ids or ids.index(first) > ids.index(last):
        raise StoryError("Chọn đoạn storyboard có thứ tự từ đầu đến cuối.")
    rows = plan["scenes"][ids.index(first):ids.index(last)+1]
    for scene in rows:
        tag = scene["scene_id"]
        job = run.job(plan, tag)
        group = plan["scene_groups"][job["group"]]
        if (job.get("custom_prompt") or job.get("layout_file") or scene.get("shot_override") or
                scene.get("landmarks") or group.get("edited") or scene.get("recall", {}).get("mode") or
                image_prompt_file(run.path, plan["script_hash"], tag).exists()):
            raise StoryError("Giữ nguyên chỉ dẫn đã khóa ở " + tag + ". Chọn đoạn khác.")
        if len(scene["lines"]) != 1 or scene.get("frame_setting"):
            raise StoryError("Cần giữ riêng cảnh đã chuyển địa điểm " + tag)
    final_group = plan["scene_groups"][run.job(plan, last)["group"]]
    if final_group["shots"][-1] != last or any(g.get("previous") == last for g in plan["scene_groups"].values()):
        raise StoryError("Chọn đến hết cụm liên tục để giữ nguyên các ảnh bên ngoài đoạn.")
    return rows


def source(run, rows):
    requested = {row["source_scene_id"] for row in rows}
    return [scene for scene in run.scenes(run.approved()) if scene["scene_id"] in requested]


def plan_passage(run, plan, first, last, agent, density):
    rows = interval(run, plan, first, last)
    scenes = source(run, rows)
    world = deepcopy(plan["direction"]["world"])
    world["scenes"] = [s for s in world["scenes"] if s["id"] in {row["scene_id"] for row in scenes}]
    roles = {role for s in world["scenes"] for role in s["residents"]}
    world["forms"] = [f for f in world["forms"] if f["id"] in roles]
    world.pop("baseline_forms", None)
    units = [dict(s["lines"][0], beat=s["scene_id"]) for s in rows]
    start = plan["scenes"].index(rows[0])
    if start:
        agent.instructions += "\nNgay trước đoạn này: " + plan["scenes"][start-1]["shot"][:600]
    return director.stage(run, agent, run.approved(), scenes, world, units, density)


def replace(run, before, first, last, direction):
    """Build a candidate in memory. Validate text coverage and external references before writing."""
    if direction.get("script_hash") != before["script_hash"] or direction.get("edition") != "7.1":
        raise StoryError("Bản phân cảnh không khớp kịch bản hoặc phiên bản.")
    plan = deepcopy(before)
    revision = run.image_plan_hash(before)
    rows = interval(run, plan, first, last)
    old = {row["scene_id"] for row in rows}
    updated = director.expand(source(run, rows), direction)
    ids = [row["scene_id"] for row in updated]
    outside = {j["id"] for j in plan["jobs"]} - old
    if len(ids) != len(set(ids)) or set(ids) & outside or not old.issubset(ids):
        raise StoryError("Mã khung trùng hoặc thiếu trong đoạn thay thế.")
    start = plan["scenes"].index(rows[0])
    jobs = {j["id"]: j for j in plan["jobs"]}
    samples = {a["form"]: a for s in plan["scenes"] for a in s["cast"] if a.get("form")}
    for scene in updated:
        scene.update(design_active=True, panel_role="wide" if scene["motion"]["phase"] == "peak" else "regular")
        for actor in scene["cast"]:
            sample = samples.get(actor["form"])
            if not sample or sample["name"] != actor["name"] or sample["sample"] not in plan["references"]:
                raise StoryError("Thiếu mẫu đã thiết lập cho " + actor["name"])
            actor.update(character_id=sample["character_id"], sample=sample["sample"],
                         location=scene["location"], timeline=scene["timeline"])
    groups = scene_art.scene_groups(updated)
    director.configure_groups(groups, updated)
    for key, group in list(plan["scene_groups"].items()):
        group["shots"] = [tag for tag in group["shots"] if tag not in old]
        if not group["shots"]:
            del plan["scene_groups"][key]
    if start:
        prior = plan["scenes"][start-1]
        if jobs[prior["scene_id"]]["group"] == jobs[first]["group"]:
            groups["canh-" + first]["previous"] = prior["scene_id"]
            updated[0]["continuous"] = True
    library = scene_art.background_library(run)
    for group in groups.values():
        group.update(passage=revision)
        plan["scene_groups"][group["id"]] = group
        scene_art.bind_background(run, plan, group, library)
    by_id = {s: group["id"] for group in groups.values() for s in group["shots"]}
    new_jobs = []
    for row in updated:
        tag = row["scene_id"]
        refs = list(dict.fromkeys(a["sample"] for a in row["cast"]))
        item = run.new_job(tag, "shot", row["title"], row["shot"], refs)
        item.update(group=by_id[tag], negative=row["negative"], source_scene_id=row["source_scene_id"],
                    duration=row["duration"])
        if tag in jobs and jobs[tag].get("file"):
            item["before_passage"] = jobs[tag]["file"]
        new_jobs.append(item)
    plan["scenes"][start:start+len(rows)] = updated
    pos = plan["jobs"].index(jobs[first])
    plan["jobs"] = [item for item in plan["jobs"] if item["id"] not in old]
    plan["jobs"][pos:pos] = new_jobs
    plan["passage"] = dict(revision=revision, first=first, last=last, old_count=len(rows),
                           density=direction["density"], edition=direction["edition"])
    plan["direction"]["checks"].extend(direction["checks"])
    plan["direction"]["edition"] = "7.1"
    sequence_review.verify_coverage(run, plan)
    return plan


def commit(run, before, candidate):
    with run.store.image_lock(run.story_id):
        revision = run.image_plan_hash(before)
        if run.image_plan_hash(run.plan()) != revision or candidate["passage"]["revision"] != revision:
            raise StoryError("Các ảnh đã đổi trong lúc lập kế hoạch. Vui lòng tải lại.")
        backup = run.path / "versions" / ("pre-7.1-" + revision[:16])
        write_json(backup / "image-jobs.json", before)
        write_json(run.path / "image-jobs.json", candidate)

