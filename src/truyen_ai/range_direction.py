"""Re-direct a contiguous passage without preparing the whole chapter again."""
from copy import deepcopy
from itertools import groupby

from . import action_direction, director, environment, scene_art, sequence_review, visual_locks, spatial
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
    backgrounds.update(spatial.selected(plan["scene_groups"][item["group"]], item["id"]) for item in items)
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
        if (visual_locks.director_locked(job) or job.get("custom_prompt") or job.get("layout_file") or scene.get("shot_override") or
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
    for unit in units:
        unit.pop("combat", None)
        unit.pop("event", None)
        unit.pop("residue", None)
    start = plan["scenes"].index(rows[0])
    if start:
        agent.instructions += "\nNgay trước đoạn này: " + plan["scenes"][start-1]["shot"][:600]
    return director.stage(run, agent, run.approved(), scenes, world, units, density)


def replace(run, before, first, last, direction):
    """Build a candidate in memory. Validate text coverage and external references before writing."""
    if direction.get("script_hash") != before["script_hash"] or direction.get("edition") not in ("7.1", "7.2", "7.3", "7.4", "7.5", "7.6", "7.7", "7.8"):
        raise StoryError("Bản phân cảnh không khớp kịch bản hoặc phiên bản.")
    plan = deepcopy(before)
    revision = run.image_plan_hash(before)
    rows = interval(run, plan, first, last)
    old = {row["scene_id"] for row in rows}
    updated = director.expand(source(run, rows), direction)
    ids = [row["scene_id"] for row in updated]
    outside = {j["id"] for j in plan["jobs"]} - old
    # A re-timed line may need fewer subframes. Only retire undrawn beats, never
    # remove an existing drawing or its external links. Full word coverage is checked below.
    retired = old - set(ids)
    protected = {run.job(plan,tag)["id"] for tag in retired if run.job(plan,tag).get("file")}
    linked = {item.get("continuity_anchor",{}).get("id") for item in plan["jobs"] if item["id"] not in old}
    if len(ids) != len(set(ids)) or set(ids) & outside or protected or retired & linked:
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
        for tag in old:
            group.get("view_map",{}).pop(tag,None)
        if not group["shots"]:
            del plan["scene_groups"][key]
    if start:
        prior = plan["scenes"][start-1]
        if jobs[prior["scene_id"]]["group"] == jobs[first]["group"]:
            groups["canh-" + first]["previous"] = prior["scene_id"]
            updated[0]["continuous"] = True
            updated[0]["environment_reset"] = False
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
    spatial.bind_views(run,plan,direction.get("views",{}),library)
    pos = plan["jobs"].index(jobs[first])
    plan["jobs"] = [item for item in plan["jobs"] if item["id"] not in old]
    plan["jobs"][pos:pos] = new_jobs
    plan["passage"] = dict(revision=revision, first=first, last=last, old_count=len(rows),
                           density=direction["density"], edition=direction["edition"])
    plan["direction"]["checks"].extend(direction["checks"])
    plan["direction"]["edition"] = direction["edition"]
    if "abilities" in direction:
        plan["direction"].setdefault("abilities", {}).update(direction["abilities"])
        plan["passage"]["combat_options"] = direction["combat_options"]
    sequence_review.verify_coverage(run, plan)
    return plan


def condense(run, before, density="normal"):
    """Thin a prepared passage at original speech boundaries, retaining its key drawings."""
    plan = deepcopy(before)
    ids = set(selection(plan))
    selected = [row for row in plan["scenes"] if row["scene_id"] in ids]
    if not selected:
        raise StoryError("Chưa có đoạn để giảm mật độ.")
    interval(run, plan, selected[0]["scene_id"], selected[-1]["scene_id"])
    removed = set()
    for _, block in groupby(selected, key=lambda row: (row["lines"][0].get("section"),
                                                       row["lines"][0]["id"], row["lines"][0].get("full_text"))):
        rows = list(block)
        if len(rows) < 2 or rows[0]["kind"] not in environment.ACTIVE:
            continue
        parts = [row["lines"][0] for row in rows]
        text = " ".join(u["text"] for u in parts)
        if text.split() != parts[0]["full_text"].split() or any(row.get("director_split") for row in rows):
            raise StoryError("Nhịp đã tách thủ công hoặc có nhiều lời giống nhau. Cần phân cảnh lại.")
        base = dict(parts[0], text=text, seconds=sum(u["seconds"] for u in parts), end=parts[-1]["end"])
        timing = action_direction.pace([base], density)
        count = len(timing)
        if count >= len(rows):
            continue
        peak = next((i for i in reversed(range(len(rows))) if rows[i]["motion"]["phase"]=="peak"), len(rows)-1)
        wanted = [peak] if count == 1 else [0, peak]
        if count >= 3:
            wanted.append(len(rows)-1)
        for i in range(len(rows)):
            if len(wanted) >= count:
                break
            if i not in wanted:
                wanted.append(i)
        keep = sorted(set(wanted))
        if len(keep) != count:
            raise StoryError("Không tìm được đủ khung khác nhau cho đoạn đã chọn.")
        for i,row in enumerate(rows):
            if i not in keep:
                removed.add(row["scene_id"])
                continue
            target = timing[keep.index(i)]
            unit = row["lines"][0]
            unit.update({k: target[k] for k in ("text","start","end","seconds")})
            row["duration"] = unit["seconds"]
            job = run.job(plan,row["scene_id"])
            job["duration"] = row["duration"]
            if not job.get("file") and i > 0 and i-1 not in keep:
                # Old bridge notes may refer to an omitted intermediate panel.
                row["change"] = row["motion"]["direction"]
                row["shot"] = row["shot"].split("Diễn biến · ")[0] + "Diễn biến · " + row["change"] + (
                    "\nTrục không gian · " + row["shot"].split("Trục không gian · ")[-1])
                job["prompt"] = row["shot"]
            if row["motion"]["presentation"] in ("diagonal","split"):
                row["motion"]["presentation"] = unit["presentation"] = "full"
    if not removed:
        return plan
    plan["jobs"] = [j for j in plan["jobs"] if j["id"] not in removed]
    plan["scenes"] = [s for s in plan["scenes"] if s["scene_id"] not in removed]
    revision = run.image_plan_hash(before)
    for group in plan["scene_groups"].values():
        if group.get("passage") == plan["passage"]["revision"]:
            group["passage"] = revision
            group["shots"] = [t for t in group["shots"] if t not in removed]
            if not group["shots"]:
                raise StoryError("Không được bỏ cả một mốc môi trường.")
            if group.get("previous") in removed:
                index = next(i for i,s in enumerate(plan["scenes"]) if s["scene_id"] == group["shots"][0])
                group["previous"] = plan["scenes"][index-1]["scene_id"]
    plan["passage"].update(density=density, original=plan["passage"]["revision"], revision=revision)
    sequence_review.verify_coverage(run,plan)
    return plan


def commit(run, before, candidate):
    with run.store.image_lock(run.story_id):
        revision = run.image_plan_hash(before)
        if run.image_plan_hash(run.plan()) != revision or candidate["passage"]["revision"] != revision:
            raise StoryError("Các ảnh đã đổi trong lúc lập kế hoạch. Vui lòng tải lại.")
        backup = run.path / "versions" / ("pre-" + candidate["passage"]["edition"] + "-" + revision[:16])
        write_json(backup / "image-jobs.json", before)
        write_json(run.path / "image-jobs.json", candidate)

