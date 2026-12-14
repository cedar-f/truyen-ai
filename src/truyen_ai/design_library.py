"""Versioned authoring references and research for visual continuity."""
from __future__ import annotations

import json
import re
import time
import unicodedata
from collections import defaultdict
from urllib.parse import unquote, urlsplit

from PIL import Image

from . import style_reference
from .contracts import TEXT, array, obj, validate
from .prompt_library import prompt as render_prompt
from .store import StoryError, character_key, digest, json_text, read_json, slug, write_bytes, write_json
from .work_control import WorkStopped

DESIGN_FIELDS = {
    "silhouette": "Vóc dáng và nét nhận diện", "scale": "Tỷ lệ so với người và vật mốc",
    "acting": "Khí chất qua tư thế và biểu cảm", "equipment": "Vũ khí và đạo cụ",
    "costume": "Ngoại trang theo giai đoạn", "limits": "Chi tiết phụ thuộc nguyên tác hoặc cần xác nhận",
}
BOARDS = {"scale": "Ảnh so tỷ lệ", "equipment": "Ảnh mẫu đạo cụ", "weapon": "Ảnh mẫu vũ khí"}
PROP_BOARDS = ("equipment", "weapon")
RESEARCH_SCHEMA = obj(characters=array(obj(
    id=TEXT, **dict.fromkeys(DESIGN_FIELDS, TEXT),
    sources=array(obj(url=TEXT, title=TEXT, fact=TEXT)),
)))
RESEARCH_GUIDE = render_prompt("design-research")


def profile_file(run):
    return run.store.story_dir(run.story_id) / "character-designs.json"


def profiles(run):
    path = profile_file(run)
    return read_json(path) if path.is_file() else {}


def _approved_styles(run):
    return run.store.story_dir(run.story_id) / "studio" / "approved-style-hashes.json"


def mark_style(run, reference):
    """Keep original approvals intact when selecting another drawing style."""
    path = _approved_styles(run)
    style = style_reference.style_hash(run)
    if not style and not path.is_file():
        return
    styles = read_json(path) if path.is_file() else {}
    current = styles.setdefault(reference["file"], [])
    if style not in current:
        current.append(style)
        write_json(path, styles)


def approved_references(run):
    style = style_reference.style_hash(run)
    path = _approved_styles(run)
    if not path.is_file():
        return {} if style else run.store.references(run.story_id)
    styles = read_json(path)
    with run.store.db() as db:
        rows = db.execute("SELECT * FROM reference_images WHERE story_id = ? ORDER BY version", (run.story_id,))
        return {row["character_id"]: dict(row) for row in rows if style in styles.get(row["file"], [""])}


def sync_plans(run, key, *, profile=None, reference=None):
    """Refresh affected chapter snapshots under the caller's story lock.

    Keep existing picture files and their original image_basis so changed inputs
    invalidate dependent shots. A new sample draft never replaces an approved one.
    """
    aliases = character_aliases(profiles(run)) if profile else {}
    for chapter in run.store.chapters(run.story_id):
        number = chapter["number"]
        if reference and number == run.number:
            continue  # The caller saves this chapter as part of the approval.
        path = run.store.chapter_dir(run.story_id, number) / "image-jobs.json"
        if not path.is_file():
            continue
        plan = read_json(path)
        if not run.style_matches(plan):
            continue
        if profile and any(person["character_id"] != aliases.get(raw, raw)
                           for scene in plan.get("scenes", []) for person in scene["cast"]
                           if person.get("character_id") and (raw := character_key(person["name"]))):
            # Rebuild the affected job IDs through prepare(), not by silently
            # relabelling a reviewed sample as a different character.
            plan["cast_outdated"] = True
            write_json(path, plan)
            continue
        if key not in plan.get("references", {}):
            continue
        if profile:
            plan.setdefault("character_designs", {})[key] = profile
            for scene in plan["scenes"]:
                if any(person.get("character_id") == key for person in scene["cast"]):
                    scene.setdefault("design_active", True)
        if reference:
            plan["references"][key] = reference
            for job in plan["jobs"]:
                if job["kind"] == "reference" and job["character_id"] == key:
                    if job["approved"] or not job["file"] and not job.get("custom_prompt"):
                        job.update(file=reference["file"], origin=reference["origin"], approved=True)
                        for field in ("size", "image_repair", "approved_sample", "prior_sample", "needs_regeneration"):
                            job.pop(field, None)
                elif key in job["references"] and job["file"] and not job.get("group"):
                    job.update(approved=False, needs_regeneration=True)
        write_json(path, plan)


def drafts_file(run):
    return profile_file(run).with_name("design-source-drafts.json")


def source_drafts(run):
    path = drafts_file(run)
    return read_json(path) if path.is_file() else {}


def character_aliases(library):
    return {character_key(name): key for key, profile in library.items() for name in profile.get("aliases", [])}


def chapter_cast(run):
    people = {}
    library = profiles(run)
    aliases = character_aliases(library)
    for scene in run.scenes(run.approved()):
        nearby = " ".join(line["text"] for line in scene["lines"][:2])[:250]
        for person in scene["cast"]:
            raw = character_key(person["name"])
            key = aliases.get(raw, raw)
            row = people.setdefault(key, {"id": key, "name": library.get(key, {}).get("name", person["name"]), "scenes": []})
            row["scenes"].append({field: scene.get(field, "") for field in ("title", "timeline", "narrative_mode", "shot")}
                                 | {"outfit": person["outfit"], "props": person["props"], "context": nearby})
    return people


def _page_key(url):
    try:
        parts = urlsplit(url)
        if parts.scheme in {"http", "https"} and parts.hostname and not parts.username and not parts.password:
            return parts.hostname.removeprefix("www."), unquote(parts.path).rstrip("/"), parts.query
    except ValueError:
        pass
    return None


def research(run, job, provider, options, timeout, *, keys=None, refresh=False):
    cast = chapter_cast(run)
    known = profiles(run)
    selected = list(dict.fromkeys(keys if keys is not None else cast))
    if any(key not in cast for key in selected):
        raise StoryError("Nhân vật cần nghiên cứu ở ngoài kịch bản đã duyệt.")
    awaiting = source_drafts(run)
    pending = [key for key in selected if refresh or key not in known and key not in awaiting]
    requires_review = [cast[key]["name"] for key in selected if key in awaiting and key not in known and not refresh]
    for start in range(0, len(pending), 3):
        batch = pending[start:start + 3]
        for key in batch:
            job.progress("design", cast[key]["name"], start, len(pending))
        data = {"story": run.story["title"], "chapter": run.number, "characters": []}
        for key in batch:
            scenes = cast[key]["scenes"]
            sample = scenes if len(scenes) <= 3 else [scenes[0], scenes[len(scenes)//2], scenes[-1]]
            data["characters"].append({**cast[key], "scenes": [{**row, "shot": row["shot"][:450]} for row in sample]})
        job.log("Tra cứu tạo hình · " + ", ".join(cast[key]["name"] for key in batch))
        result = job.codex_turn(provider, RESEARCH_GUIDE + "\n\nDữ liệu truyện\n" + json_text(data),
                                options, label="Tra cứu tạo hình", schema=RESEARCH_SCHEMA, timeout=timeout,
                                research=True)
        response = json.loads(result["text"])
        validate(response, RESEARCH_SCHEMA, "Nghiên cứu tạo hình")
        if sorted(row["id"] for row in response["characters"]) != sorted(batch):
            raise StoryError("Kết quả tra cứu thiếu hoặc trùng mã nhân vật.")
        opened = {key for url in result.get("webPages", []) if (key := _page_key(url))}
        drafts, unsourced = {}, {}
        for row in response["characters"]:
            sources = [s for s in row["sources"] if _page_key(s["url"]) and s["fact"].strip()][:3]
            confirmed = [s for s in sources if _page_key(s["url"]) in opened]
            target = drafts if confirmed else unsourced
            target[row["id"]] = {
                **{field: row[field].strip()[:800] for field in DESIGN_FIELDS},
                "sources": [{key: value.strip()[:1800] for key, value in s.items()} for s in (confirmed or sources)],
                "name": cast[row["id"]]["name"], "chapter": run.number, "researchedAt": time.time(),
            }
        with run.store.lock(run.story_id):
            job.checkpoint()
            fresh = profiles(run)
            needs_review = source_drafts(run)
            for key, row in drafts.items():
                old = fresh.get(key, {})
                version = old.get("version", 0) + 1
                if old:
                    archive = profile_file(run).with_name("design-versions") / f"{key}-{old['version']}.json"
                    write_json(archive, old)
                fresh[key] = {**row, "version": version, "origin": "codex-web", "boards": old.get("boards", {}),
                              "aliases": old.get("aliases", [])}
                needs_review.pop(key, None)
            needs_review.update(unsourced)
            write_json(profile_file(run), fresh)
            for key in drafts:
                sync_plans(run, key, profile=fresh[key])
            write_json(drafts_file(run), needs_review)
        known.update({key: fresh[key] for key in drafts})
        requires_review.extend(cast[key]["name"] for key in unsourced)
        job.progress("design", "", start + len(batch), len(pending), saved=True)
    if requires_review:
        raise WorkStopped("waiting", "Xác nhận link nguồn trong Hồ sơ tạo hình · " + ", ".join(requires_review))
    return {key: known[key] for key in selected if key in known}


def design_text(profile, *, include_equipment=True):
    return "\n".join(f"{label} · {profile[key]}" for key, label in DESIGN_FIELDS.items()
                     if profile.get(key) and (include_equipment or key != "equipment"))


def prop_board_id(character, board):
    return character if board == "equipment" else f"{board}:{character}"


def search_text(value):
    plain = unicodedata.normalize("NFKD", value.casefold().replace("đ", "d"))
    return " ".join(re.findall(r"[a-z0-9]+", "".join(ch for ch in plain if not unicodedata.combining(ch))))


def upload_board(run, key, board, file, revision):
    if board not in BOARDS:
        raise StoryError("Chọn loại ảnh mẫu hợp lệ.")
    try:
        with Image.open(file) as image:
            extension = {"PNG": "png", "JPEG": "jpg", "WEBP": "webp"}.get(image.format)
            image.verify()
    except (OSError, Image.DecompressionBombError) as exc:
        raise StoryError("Không đọc được ảnh mẫu.") from exc
    if not extension:
        raise StoryError("Ảnh mẫu cần là PNG, JPEG hoặc WebP.")
    data = file.read_bytes()
    name = f"{key}-{board}-{digest(data)[:16]}.{extension}"
    with run.store.lock(run.story_id):
        library = profiles(run)
        profile = library.get(key)
        if not profile or profile["version"] != revision:
            raise StoryError("Hồ sơ đã đổi. Mở lại để gắn ảnh đúng phiên bản.")
        target = profile_file(run).parent / "design-assets" / name
        if not target.exists():
            write_bytes(target, data)
        current = {**profile.get("boards", {}), board: run.store.relative(target)}
        write_json(profile_file(run).with_name("design-versions") / f"{key}-{revision}.json", profile)
        library[key] = {**profile, "boards": current, "version": revision + 1}
        write_json(profile_file(run), library)
        sync_plans(run, key, profile=library[key])
    return library[key]


def save_profile(run, key, value, revision):
    if not isinstance(value, dict):
        raise StoryError("Hồ sơ tạo hình cần là một đối tượng.")
    person = chapter_cast(run).get(key)
    if not person:
        raise StoryError("Nhân vật nằm ngoài kịch bản đã duyệt.")
    draft = {"id": key, **{field: value.get(field, "") for field in DESIGN_FIELDS}, "sources": value.get("sources", [])}
    validate({"characters": [draft]}, RESEARCH_SCHEMA, "Hồ sơ tạo hình")
    sources = draft.pop("sources")
    if len(sources) > 6 or any(not _page_key(s["url"]) or not s["title"].strip() or not s["fact"].strip()
                               for s in sources):
        raise StoryError("Có thể để trống nguồn. Mỗi nguồn đã nhập cần URL, tên và dữ kiện tham khảo.")
    draft.pop("id")
    names = value.get("aliases", [])
    if not isinstance(names, list) or len(names) > 20 or any(not isinstance(name, str) or not 0 < len(name.strip()) <= 120 for name in names):
        raise StoryError("Nhập tối đa 20 tên gọi, mỗi tên không quá 120 ký tự.")
    with run.store.lock(run.story_id):
        library = profiles(run)
        old = library.get(key, {})
        if old.get("version", 0) != revision:
            raise StoryError("Hồ sơ đã đổi. Mở lại trước khi lưu.")
        aliases = character_aliases(library)
        for name in names:
            alias = character_key(name)
            if alias == key or alias in library or aliases.get(alias, key) != key:
                raise StoryError(f"Tên gọi {name} đã thuộc một hồ sơ. Kiểm tra trước khi lưu.")
        if old:
            write_json(profile_file(run).with_name("design-versions") / f"{key}-{revision}.json", old)
        library[key] = {**{field: value.strip()[:800] for field, value in draft.items()},
                        "sources": [{field: value.strip()[:1800] for field, value in row.items()} for row in sources],
                        "version": revision + 1, "name": person["name"], "chapter": run.number,
                        "researchedAt": time.time(), "origin": "reviewed-links" if sources else "manual",
                        "boards": old.get("boards", {}), "aliases": list(dict.fromkeys(name.strip() for name in names))}
        write_json(profile_file(run), library)
        sync_plans(run, key, profile=library[key])
        drafts = source_drafts(run)
        if key in drafts:
            drafts.pop(key)
            write_json(drafts_file(run), drafts)
        return library[key]


def earlier_frames(run):
    """Read earlier approved visuals with their immutable files, scoped to the current story."""
    rows = []
    for chapter in run.store.chapters(run.story_id):
        number = chapter["number"]
        if number >= run.number:
            break
        folder = run.store.chapter_dir(run.story_id, number)
        plan_path = folder / "image-jobs.json"
        published = folder / "published.json"
        if not published.is_file() or not plan_path.is_file():
            continue
        plan = read_json(plan_path)
        if not run.style_matches(plan):
            continue
        jobs = {job["id"]: job for job in plan["jobs"] if job["kind"] == "shot" and job["approved"]}
        for scene in plan["scenes"]:
            tag = scene["scene_id"]
            if not (job := jobs.get(tag)) or run.job_status(plan, job) != "Đã duyệt":
                continue
            rows.append({
                "id": f"{number}:{tag}", "chapter": number, "scene": tag, "title": scene["title"],
                "file": job["file"], "location": scene["location"], "timeline": scene["timeline"],
                "mode": scene.get("narrative_mode", ""), "cast": [character_key(p["name"]) for p in scene["cast"]],
                "words": search_text(" ".join((scene["title"], scene["location"], scene["timeline"], scene["shot"],
                                               " ".join(line["text"][:140] for line in scene["lines"][:3]))))[:2000],
                "revision": digest(job["file"]),
            })
    return rows


def recall_options(run, scenes):
    memories = [scene for scene in scenes if scene.get("narrative_mode") == "hoi-tuong"]
    if not memories:
        return {}
    rows = earlier_frames(run)
    if not rows:
        return {}
    sources = {row["id"]: row for row in rows}
    identities = defaultdict(list)
    for row in rows:
        identities[slug(row["location"]), slug(row["timeline"])].append(row)
    output = {}
    with run.store.db() as db:
        db.execute("CREATE VIRTUAL TABLE temp.recall_search USING fts5(id UNINDEXED, words)")
        db.executemany("INSERT INTO recall_search VALUES (?, ?)", ((row["id"], row["words"]) for row in rows))
        for scene in memories:
            location, timeline = slug(scene["location"]), slug(scene["timeline"])
            cast = {character_key(p["name"]) for p in scene["cast"]}
            exact = [row for row in identities[location, timeline] if cast.intersection(row["cast"])]
            if len(exact) == 1:
                output[scene["scene_id"]] = {"selected": exact[0]["id"], "mode": "redraw", "options": exact}
                continue
            terms = list(dict.fromkeys(re.findall(r"\b[a-z0-9]{3,}\b", f"{location} {timeline}")))[:9]
            if not exact and terms:
                hits = db.execute("SELECT id FROM recall_search WHERE recall_search MATCH ? ORDER BY rank LIMIT 12",
                                  (" OR ".join(terms),))
                exact = [sources[item["id"]] for item in hits if cast.intersection(sources[item["id"]]["cast"])]
            ambiguous = len(exact) > 1
            if exact:
                output[scene["scene_id"]] = {"selected": "", "mode": "", "options": exact[:4],
                                             "needsReview": ambiguous and any(
                                                 (slug(row["location"]), slug(row["timeline"])) == (location, timeline)
                                                 for row in exact)}
    return output


def inferred_panel(shot):
    value = shot.casefold()
    if re.search(r"\b(?:toàn cảnh|toàn thân|trung rộng|toàn rộng)\b", value):
        return "wide"
    if re.search(r"\b(?:đặc tả|cực cận|cận đôi mắt)\b", value):
        return "detail"
    return "regular"


def selected_recall(scene):
    memory = scene.get("recall", {})
    return next((row for row in memory.get("options", []) if row["id"] == memory.get("selected")), None)


def bind_scene_briefs(run, scenes, previous):
    matches = recall_options(run, scenes)
    old = {scene["scene_id"]: scene for scene in previous.get("scenes", [])}
    for scene in scenes:
        saved = old.get(scene["scene_id"], {})
        scene["panel_role"] = saved.get("panel_role", inferred_panel(scene["shot"]))
        for key in ("landmarks", "equipment_boards", "design_active"):
            if key in saved:
                scene[key] = saved[key]
        if memory := saved.get("recall") or matches.get(scene["scene_id"]):
            scene["recall"] = memory
