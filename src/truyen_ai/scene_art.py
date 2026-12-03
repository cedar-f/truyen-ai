"""Scene groups and approved background versions shared by chapters of a story."""
import re
from collections import defaultdict
from itertools import groupby

from .contracts import NARRATIVE_MODES
from .prompt_library import prompt as render_prompt
from .store import StoryError, character_key, digest, json_text, read_json, write_json
from .visual_prompts import language_profile, remember_native


PANEL_COMPOSITION = render_prompt("visual-panel")
NARRATION_CAMERAS = tuple(render_prompt("visual-camera").splitlines())


def vary_narration_camera(scenes, background_by_shot):
    """Give recurring solo dialogue a camera rhythm within the approved set."""
    groups = defaultdict(list)
    for scene in scenes:
        if scene.get("narrative_mode", "hien-tai") != "hien-tai" or len(scene["cast"]) != 1:
            continue
        subject = scene["cast"][0]["character_id"]
        if any(line.get("kind") in {"thoai", "ke"} and character_key(line["speaker"]) == subject for line in scene["lines"]):
            groups[(background_by_shot[scene["scene_id"]], subject)].append(scene)

    for moments in groups.values():
        if len(moments) < 2:
            continue
        for index, scene in enumerate(moments):
            if scene.get("shot_override") or re.search(
                r"đặc tả|cực cận|chỉ thấy (?:tay|mắt|vật|đạo cụ)|giữ nguyên (?:góc|khung|bố cục)", scene["shot"].lower()
            ):
                continue
            scene["camera_cue"] = (
                NARRATION_CAMERAS[index % len(NARRATION_CAMERAS)] +
                " Áp dụng cho góc máy của nhịp kể. Giữ hành động, tư thế và chi tiết bắt buộc trong mô tả cảnh. "
                "Có thể đổi cử chỉ nhỏ theo nhịp thoại. Giữ trục nhìn, vị trí vật mốc, ánh sáng và ngoại trang."
            )


def scene_groups(scenes, *, runner=None, library=None, style="", instructions=""):
    def scene_key(scene):
        return character_key(scene["location"]), scene["timeline"], scene.get("narrative_mode") or "hien-tai"

    result = {}
    for (_, timeline, mode), members in groupby(scenes, key=scene_key):
        shots = list(members)
        first_id = shots[0]["scene_id"]
        location = shots[0]["location"]
        openings = {first_id: {}}
        if runner:
            nearby = [{"variant": row["variant"], "prompt": row["prompt"][:600]}
                      for row in (library or {}).values()
                      if character_key(row["location"]) == character_key(location) and row["style"] == style]
            last_opening = {}
            for start in range(0, len(shots), 6):
                batch = shots[start:start + 6]
                ids = [row["scene_id"] for row in batch]

                def check(result):
                    proposed_ids = [row["shot"] for row in result["openings"]]
                    if (proposed_ids != [tag for tag in ids if tag in proposed_ids]
                            or not start and proposed_ids[:1] != ids[:1]):
                        raise StoryError(f"Agent dựng bối cảnh trả sai mã khung ở {ids[0]}.")

                proposed = runner.run("scene-art", ids[0], {
                    "location": location, "timeline": timeline, "narrative_mode": mode,
                    "style": style, "instructions": instructions, "approved_sets": nearby[:8],
                    "starts_new_location_block": not start,
                    "previous_opening": last_opening,
                    "previous_shot": scene_context(shots[start - 1]) if start else None,
                    "scenes": [scene_context(shot) for shot in batch],
                }, check=check)
                check(proposed)
                for row in proposed["openings"]:
                    last_opening = {field: row[field].strip()[:limit]
                                    for field, limit in (("variant", 100), ("layout", 4000), ("staging", 4000))}
                    if row.get("layout_en"):
                        last_opening["layout_en"] = row["layout_en"].strip()[:3000]
                    openings[row["shot"]] = last_opening
        for shot in shots:
            shot_id = shot["scene_id"]
            if shot_id in openings:
                opening = openings[shot_id]
                tag = "canh-" + shot_id
                result[tag] = {
                    "id": tag, "location": location, "timeline": timeline, "mode": mode,
                    "shots": [], "variant": opening.get("variant", ""), "layout": opening.get("layout", ""),
                    "staging": opening.get("staging") or opening_staging(shot),
                }
                if opening.get("layout_en"):
                    result[tag]["layout_en"] = opening["layout_en"]
            result[tag]["shots"].append(shot_id)
    return result


def scene_context(scene):
    return {
        "id": scene["scene_id"], "title": scene["title"], "shot": scene["shot"][:850],
        "cast": scene["cast"],
        "lines": [{key: line[key] for key in ("speaker", "listener", "emotion") if key in line}
                  | {"text": line["text"][:240]} for line in scene["lines"][:4]],
    }


def opening_staging(scene):
    cast = ", ".join(person["name"] for person in scene["cast"])
    return "\n".join(filter(None, (
        "Dữ kiện mở cảnh dùng để giữ vị trí, hướng nhìn và ánh sáng. Góc máy chọn riêng cho từng khung.",
        scene["shot"][:3000], f"Vai ở nhịp mở cảnh · {cast[:400]}." if cast else "",
    )))


def background_id(location, variant, style):
    return "nen-" + digest(json_text([character_key(location), character_key(variant), style]))[:14]


def background_prompt(group):
    variant = f"Biến thể bối cảnh {group['variant']}." if group["variant"] else ""
    layout = group["layout"] or "Xác lập mặt bằng, lối vào, đường chân trời và các dấu mốc dễ nhận ra khi đổi góc máy."
    return render_prompt("visual-background", location=group["location"], variant=variant,
                         layout=layout, staging=group["staging"]).replace("\n\n\n\n", "\n\n")


def library_file(run):
    return run.store.story_dir(run.story_id) / "backgrounds.json"


def background_library(run):
    path = library_file(run)
    return read_json(path) if path.is_file() else {}


def approve_background(run, job, style):
    library = background_library(run)
    old = library.get(job["id"], {})
    version = old.get("version", 0)
    if old.get("file") != job["file"] or old.get("prompt") != job["prompt"]:
        version += 1
    entry = {key: job[key] for key in ("id", "location", "variant", "file", "prompt", "origin")}
    if job.get("landmarks"):
        entry["landmarks"] = job["landmarks"]
    library[job["id"]] = {**entry, "style": style, "version": version}
    write_json(library_file(run), library)
    return version


def bind_background(run, plan, group, library):
    style = run.plan_style(plan)
    location = group["location"]
    identity = location if location != "Địa điểm chưa xác định" else f"{location} · {run.number} · {group['id']}"
    tag = background_id(identity, group["variant"], style)
    group["background"] = tag
    jobs = plan["background_jobs"]
    if tag in jobs:
        return
    job = run.new_job(tag, "background", " · ".join(filter(None, (group["location"], group["variant"]))),
                      background_prompt(group), [])
    job.update(location=group["location"], variant=group["variant"], version=0)
    saved = library.get(tag)
    if saved and run.store.asset(saved["file"]).is_file():
        job.update(**{key: saved[key] for key in ("file", "prompt", "origin", "version")}, approved=True)
        if saved.get("landmarks"):
            job["landmarks"] = saved["landmarks"]
    elif group["variant"]:
        job["base_id"] = background_id(identity, "", style)
        base = library.get(job["base_id"])
        if base and run.store.asset(base["file"]).is_file():
            job["base"] = base
    if not saved and group.get("layout_en"):
        profile = language_profile(run.store.story_dir(run.story_id))
        remember_native(run, plan, job, {
            "camera": "Wide establishing view of the set", "pose_action": group["layout_en"],
            "expression": "", "lighting_mood": "", "render_tier": "B", "in_image_text": "",
        }, profile)
    jobs[tag] = job


def group_revision(plan, group):
    return digest(json_text([plan["script_hash"], group]))


def mode_note(group):
    mode = NARRATIVE_MODES.get(group["mode"], "")
    return f"Lớp kể {mode.lower()}. Dùng ánh sáng và chất liệu để thể hiện." if mode else ""
