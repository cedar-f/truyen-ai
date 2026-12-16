"""Scene groups and approved background versions shared by chapters of a story."""
import re
from collections import defaultdict
from itertools import groupby

from . import environment, style_reference
from .contracts import NARRATIVE_MODES
from .prompt_library import prompt as render_prompt
from .store import StoryError, character_key, digest, json_text, read_json, write_json


PANEL_COMPOSITION = render_prompt("visual-panel")
NARRATION_CAMERAS = tuple(render_prompt("visual-camera").splitlines())


_FRAMING = re.compile(
    r"\b(?:đặc tả|cực cận|cận (?:cảnh|mặt|nghiêng|đôi|mắt|tay|sát)|"
    r"(?:trung|toàn|viễn) (?:cảnh|rộng|thân)|bán thân|từ (?:ngực|vai|eo|thắt lưng) trở lên|"
    r"góc (?:máy|nhìn|cao|thấp|nghiêng|bên|sau|trên|dưới|ba phần tư|3/4)|"
    r"chính diện|(?:qua|sau) vai|ngang (?:tầm|vai)|nhìn từ|từ phía sau|"
    r"máy (?:quay|đặt|ngang|nhìn|giữ|lia|lùi|tiến)|"
    r"chỉ (?:thấy|lấy|giữ|hiện|còn)|giữ (?:nguyên )?(?:góc|khung|bố cục)|"
    r"(?:lấy gần|tập trung vào|dừng ở|giữ trên) (?:đôi |gương |khuôn |bàn )?(?:mặt|mắt|tay|chân)|"
    r"close[ -]?up|(?:medium|wide|full|long) shot|(?:high|low)[ -]angle|over[ -]the[ -]shoulder)\b",
    re.IGNORECASE,
)


def _camera_locked(scene):
    shot = " ".join(scene.get("shot", "").split())
    return scene.get("shot_override") or scene.get("panel_role") in {"detail", "wide"} or _FRAMING.search(shot)


def effective_camera_cue(scene):
    """Respect the authored shot even in plans containing older automatic cues."""
    return "" if _camera_locked(scene) else scene.get("camera_cue") or ""


def vary_narration_camera(scenes, background_by_shot):
    """Give recurring solo dialogue a camera rhythm within the approved set."""
    groups = defaultdict(list)
    for scene in scenes:
        scene.pop("camera_cue", None)
        if scene.get("narrative_mode", "hien-tai") != "hien-tai" or len(scene["cast"]) != 1:
            continue
        subject = scene["cast"][0]["character_id"]
        if any(line.get("kind") in {"thoai", "ke"} and character_key(line["speaker"]) == subject for line in scene["lines"]):
            groups[(background_by_shot[scene["scene_id"]], subject)].append(scene)

    for moments in groups.values():
        if len(moments) < 2:
            continue
        for index, scene in enumerate(item for item in moments if not _camera_locked(item)):
            scene["camera_cue"] = (
                NARRATION_CAMERAS[index % len(NARRATION_CAMERAS)] +
                " Áp dụng cho góc máy của nhịp kể. Giữ hành động, tư thế và chi tiết bắt buộc trong mô tả cảnh. "
                "Có thể đổi cử chỉ nhỏ theo nhịp thoại. Giữ trục nhìn, vị trí vật mốc, ánh sáng và ngoại trang."
            )


def scene_groups(scenes, *, runner=None, library=None, style="", instructions=""):
    def scene_key(scene):
        return (character_key(scene["location"]), scene["timeline"], scene.get("narrative_mode") or "hien-tai",
                environment.variant(scene))

    result = {}
    for (_, timeline, mode, variant), members in groupby(scenes, key=scene_key):
        shots = list(members)
        first_id = shots[0]["scene_id"]
        location = shots[0]["location"]
        openings = {first_id: {}}
        if variant:
            for row in shots:
                if row is shots[0] or not row.get("continuous"):
                    openings[row["scene_id"]] = dict(variant=variant)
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
            result[tag]["shots"].append(shot_id)
    environment.connect(result, scenes)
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
    if env := group.get("environment"):
        return (f"Mẫu môi trường · {group['location']} · {group['timeline']}\n"
                + environment.describe(env) + ("\nGóc tổng thể từ ngưỡng vào hướng về tâm, thấy rõ "
                  "bề rộng và các lớp không gian." if env.get("space") and not group.get("auxiliary") else "")
                + "\nNền trống không người và không chữ. Giữ đặc trưng địa danh. "
                "Ưu tiên hiện trạng, thời điểm và vùng nhìn ở đây hơn ảnh nền nguồn. Không đóng băng chuyển động "
                "của bụi, nước, mây hoặc lửa. Không đưa hiệu ứng nhất thời của nhân vật vào ảnh chuẩn.")
    variant = f"Biến thể bối cảnh {group['variant']}." if group["variant"] else ""
    layout = group["layout"] or "Xác lập mặt bằng, lối vào, đường chân trời và các dấu mốc dễ nhận ra khi đổi góc máy."
    return render_prompt("visual-background", location=group["location"], variant=variant,
                         layout=layout).replace("\n\n\n\n", "\n\n")


def clean_background_prompt(authored):
    """Drop the auto-inserted opening action in saved v5 background prompts."""
    header = "\nDữ kiện mở cảnh. Lấy chi tiết kiến trúc, thiên nhiên, ánh sáng và vật cố định. Áp dụng trạng thái của biến thể nếu đã nêu."
    before, separator, after = authored.partition(header)
    if not separator:
        return authored
    # Keep any directions the artist appended after the old generated footer.
    tail = after.partition("Một ảnh không gian hoàn chỉnh, nền rõ và có chiều sâu. Bỏ nhân vật, chữ và nhãn.")[2]
    return (before.rstrip() + "\n" + tail).strip()


def shot_continuity(group, background, scene):
    """Use fixed set data, never another frame's opening action or camera."""
    staging = group.get("staging", "")
    if staging.startswith("Dữ kiện mở cảnh dùng để giữ vị trí, hướng nhìn và ánh sáng."):
        staging = ""
    selected = set(scene.get("landmarks", []))
    # Explicitly selected anchors are described separately as interaction targets.
    points = [f"{row['label']} · {row['position']}" for row in background.get("landmarks", [])
              if row["id"] not in selected]
    if scene.get("environment"):
        return "\n".join(filter(None, (
            "Giữ nhận diện địa danh và mốc thực sự nằm trong góc nhìn. Dựng lại phối cảnh theo máy, "
            "cho phép địa hình, vật liệu, ánh sáng và khí quyển phản ứng với diễn biến mới.",
            environment.describe(scene["environment"]), *points, staging, mode_note(group),
        )))
    return "\n".join(filter(None, (
        f"Giữ mặt bằng của ảnh chuẩn {background['title']}. "
        "Đổi góc nhìn theo cỡ cảnh, giữ trục nhân vật và hướng nhìn trừ khi kịch bản đổi vị trí.",
        group.get("layout"),
        "Mốc không gian nếu lọt vào góc nhìn\n" + "\n".join(points) if points else "",
        "" if selected else staging, mode_note(group),
    )))


def library_file(run):
    return run.store.story_dir(run.story_id) / "backgrounds.json"


def background_library(run):
    path = library_file(run)
    if not path.is_file():
        return {}
    return {key: row for key, row in read_json(path).items() if run.style_matches(row)}


def approve_background(run, job, style):
    library = read_json(library_file(run)) if library_file(run).is_file() else {}
    old = library.get(job["id"], {})
    version = old.get("version", 0)
    if old.get("file") != job["file"] or old.get("prompt") != job["prompt"]:
        version += 1
    entry = {key: job[key] for key in ("id", "location", "variant", "file", "prompt", "origin")}
    if fingerprint := style_reference.style_hash(run):
        entry["style_hash"] = fingerprint
    if job.get("landmarks"):
        entry["landmarks"] = job["landmarks"]
    if job.get("environment"):
        entry.update(environment=job["environment"], timeline=job["timeline"], chapter=run.number)
    if job.get("view"):
        entry.update(view=job["view"],view_source=job.get("view_source"))
    library[job["id"]] = {**entry, "style": style, "version": version}
    write_json(library_file(run), library)
    return version


def bind_background(run, plan, group, library):
    style = run.plan_style(plan)
    location = group["location"]
    identity = location if location != "Địa điểm chưa xác định" else f"{location} · {run.number} · {group['id']}"
    design = style + "\n" + plan["style_hash"] if plan.get("style_hash") else style
    tag = background_id(identity, group["variant"], design)
    group["background"] = tag
    jobs = plan["background_jobs"]
    if tag in jobs:
        return
    job = run.new_job(tag, "background", " · ".join(filter(None, (group["location"], group["variant"]))),
                      background_prompt(group), [])
    job.update(location=group["location"], variant=group["variant"], version=0)
    if group.get("environment"):
        job.update(environment=group["environment"], timeline=group["timeline"])
    saved = library.get(tag)
    if saved and saved.get("chapter", 0) > run.number:
        saved = None
    if saved and run.store.asset(saved["file"]).is_file():
        job.update(**{key: saved[key] for key in ("file", "prompt", "origin", "version")}, approved=True)
        if saved.get("landmarks"):
            job["landmarks"] = saved["landmarks"]
    elif group["variant"]:
        job["base_id"] = background_id(identity, "", design)
        base = library.get(job["base_id"])
        if group.get("environment"):
            candidates = [b for b in jobs.values() if b.get("location") == location
                          and b.get("timeline") == group["timeline"] and b.get("environment")
                          and b["id"] in {g.get("background") for g in plan["scene_groups"].values()}]
            prior = [b for b in library.values() if b["location"] == location and b.get("timeline") == group["timeline"]
                     and b.get("chapter", 0) < run.number and run.store.asset(b["file"]).is_file()]
            if space := group["environment"].get("space"):
                candidates = [b for b in candidates if not b.get("view") and b["environment"].get("space")==space]
                prior = [b for b in prior if not b.get("view") and b.get("environment",{}).get("space")==space]
                if base and base.get("environment",{}).get("space")!=space:
                    base = None
            if place := group["environment"].get("place"):
                candidates = [b for b in candidates if b["environment"].get("place")==place]
                prior = [b for b in prior if b.get("environment",{}).get("place")==place]
                if base and base.get("environment",{}).get("place") != place:
                    base = None
            if group.get("environment_reset") or (place and not (candidates or prior or base)):
                base = None
                job.pop("base_id", None)
            elif candidates and not base:
                job["base_id"] = candidates[-1]["id"]
                base = None
            elif prior:
                base = max(prior, key=lambda b: b["chapter"])
                job["base_id"] = base["id"]
        if base and base.get("chapter", 0) <= run.number and run.store.asset(base["file"]).is_file():
            job["base"] = base
    jobs[tag] = job


def group_revision(plan, group):
    return digest(json_text([plan["script_hash"], group]))


def mode_note(group):
    mode = NARRATIVE_MODES.get(group["mode"], "")
    return f"Lớp kể {mode.lower()}. Dùng ánh sáng và chất liệu để thể hiện." if mode else ""
