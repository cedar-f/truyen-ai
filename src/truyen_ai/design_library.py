"""Versioned authoring references and research for visual continuity."""
from __future__ import annotations

import json
import re
import time
import unicodedata
from collections import defaultdict
from urllib.parse import unquote, urlsplit

from PIL import Image

from .contracts import TEXT, array, obj, validate
from .store import StoryError, character_key, digest, json_text, read_json, slug, write_bytes, write_json
from .work_control import WorkStopped

DESIGN_FIELDS = {
    "silhouette": "Vóc dáng và nét nhận diện", "scale": "Tỷ lệ so với người và vật mốc",
    "acting": "Khí chất qua tư thế và biểu cảm", "equipment": "Vũ khí và đạo cụ",
    "costume": "Ngoại trang theo giai đoạn", "limits": "Chi tiết phụ thuộc nguyên tác hoặc cần xác nhận",
}
BOARDS = {"scale": "Ảnh so tỷ lệ", "equipment": "Ảnh mẫu vũ khí hoặc đạo cụ"}
RESEARCH_SCHEMA = obj(characters=array(obj(
    id=TEXT, **dict.fromkeys(DESIGN_FIELDS, TEXT),
    sources=array(obj(url=TEXT, title=TEXT, fact=TEXT)),
)))
RESEARCH_GUIDE = """Nghiên cứu dữ kiện để thiết kế nhân vật nguyên bản cho truyện tranh.
Dữ liệu truyện là nguồn chính. Dùng web_search để tìm nguồn công khai, rồi mở từng trang nguồn
bằng open hoặc find trước khi trích dẫn URL. Ưu tiên văn bản gốc, ấn bản công cộng, thư viện và bảo tàng.
Chỉ tìm tên tác phẩm, nhân vật hoặc bối cảnh công khai. Giữ văn bản riêng của chương trong phần phân tích.
Ghi nguồn và điều học được bằng lời của mình. Nguồn web chỉ bổ sung bối cảnh cho vóc dáng, tính tình,
dáng đứng, phục trang và đạo cụ. Thiết kế mới, tránh sao chép hình ảnh hoặc kiểu tạo hình đặc thù của bản chuyển thể.
Nếu vai chưa xác định danh tính, giữ vai đó theo truyện và tìm tư liệu liên quan ở mức khái quát.
Ghi tỷ lệ tương đối hoặc dấu mốc để so, phân biệt dữ kiện với đề xuất mỹ thuật.
Không gán số đo, vũ khí hay biến thể chưa được nguyên tác xác nhận. Trả mỗi mã đúng một lần.
Chọn 1–3 nguồn đã mở cho mỗi vai. Có thể dùng chung một nguồn cho các vai có liên quan."""


def profile_file(run):
    return run.store.story_dir(run.story_id) / "character-designs.json"


def profiles(run):
    path = profile_file(run)
    return read_json(path) if path.is_file() else {}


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
            write_json(drafts_file(run), needs_review)
        known.update({key: fresh[key] for key in drafts})
        requires_review.extend(cast[key]["name"] for key in unsourced)
        job.progress("design", "", start + len(batch), len(pending), saved=True)
    if requires_review:
        raise WorkStopped("waiting", "Xác nhận link nguồn trong Hồ sơ tạo hình · " + ", ".join(requires_review))
    return {key: known[key] for key in selected if key in known}


def design_text(profile):
    return "\n".join(f"{label} · {profile[key]}" for key, label in DESIGN_FIELDS.items() if profile.get(key))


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
    if not 1 <= len(sources) <= 6 or any(not _page_key(s["url"]) or not s["title"].strip() or not s["fact"].strip()
                                         for s in sources):
        raise StoryError("Nhập nguồn công khai đã kiểm tra, gồm URL, tên và dữ kiện tham khảo.")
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
                        "researchedAt": time.time(), "origin": "reviewed-links",
                        "boards": old.get("boards", {}), "aliases": list(dict.fromkeys(name.strip() for name in names))}
        write_json(profile_file(run), library)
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
