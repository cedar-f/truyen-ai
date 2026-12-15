"""Check all picture transitions using ordered artwork, including cuts between locations."""
import json
from concurrent.futures import ThreadPoolExecutor

from .contracts import TEXT, array, obj, validate
from .store import StoryError, digest, json_text, read_json, write_json

REVIEW = obj(issues=array(obj(frame=TEXT, cause={"type": "string", "enum": [
    "casting", "wardrobe", "staging", "anatomy", "coverage", "storyboard", "asset"
]}, evidence=TEXT, fix=TEXT)))
GUIDE = """Kiểm định các ảnh liên tiếp như một người xem truyện. Ảnh đính kèm theo đúng thứ tự dữ liệu,
đầu tiên là ảnh số 1. Chỉ báo lỗi cụ thể nhìn thấy làm sai mạch truyện. Đối chiếu từng ảnh thật với lời đọc
và nhịp trước/sau. Kiểm tra nhân vật đang trong cảnh bỗng biến mất hoặc tự xuất hiện, hướng nhìn, vị trí,
đạo cụ chuyển chủ, biến dạng tư thế, sai hình thể và chức phận, thiếu hình minh họa cho diễn biến, lặp
khung dù câu chuyện đã đổi. Phân biệt vai chủ động ngoài khung, góc cận, hồi tưởng với thiếu người trong
toàn cảnh. Không suy diễn sự kiện. Bỏ qua khác biệt nhỏ. Chỉ ra frame bằng đúng id, nguyên nhân,
bằng chứng nhìn thấy và cách sửa tối thiểu bằng tiếng Việt. Nếu đạt trả issues rỗng."""


def verify_coverage(run, plan):
    """One ordered partition per approved line; no missing, reordered or repeated words."""
    scenes = plan["scenes"]
    actual = [line for scene in scenes for line in scene["lines"]]
    original = [line for scene in run.scenes(run.approved()) for line in scene["lines"]]
    pos = 0
    for line in original:
        end, texts = 0, []
        while pos < len(actual) and actual[pos]["id"] == line["id"]:
            part = actual[pos]
            if part["start"] != end or not end < part["end"] <= 1:
                raise StoryError("Chồng hoặc hở lời đọc ở " + line["id"])
            texts.extend(part["text"].split())
            end = part["end"]
            pos += 1
        if end != 1 or texts != line["text"].split():
            raise StoryError("Storyboard thiếu hoặc sai lời đọc ở " + line["id"])
    if pos != len(actual) or not all(scene["lines"] for scene in scenes):
        raise StoryError("Storyboard thừa lời đọc hoặc có khung không gắn lời.")
    return {"lines": len(original), "frames": len(scenes), "scenes": len({s["source_scene_id"] for s in scenes})}


def report(run, plan):
    file = run.path / "studio" / "sequence-review.json"
    if plan and plan.get("direction") and file.exists():
        saved = read_json(file)
        if saved.get("revision") == run.image_plan_hash(plan):
            return saved
    return {}


def inspect(run, provider, options, job, slots, timeout):
    plan = run.plan()
    if not plan.get("direction"):
        return ""
    coverage = verify_coverage(run, plan)
    if run.pending_images(plan):
        raise StoryError("Cần duyệt đủ hình để kiểm định chuỗi.")
    revision = run.image_plan_hash(plan)
    ordered = []
    for s in plan["scenes"]:
        shot = run.job(plan, s["scene_id"])
        ordered.append(dict(id=shot["id"], file=shot["file"], location=s["location"], time=s["timeline"],
                            cast=[(a["name"], a["outfit"], a["props"]) for a in s["cast"]],
                            offscreen=s["offscreen"], action=s["shot"], transition=s["transition"],
                            narration=" ".join(line["text"] for line in s["lines"])))

    def check(start):
        rows = ordered[max(0, start-1):start+5]
        key = digest(json_text([GUIDE, REVIEW, rows, options]))
        cache = run.path / "studio" / "cache" / ("sequence-" + key + ".json")
        if cache.is_file():
            result = read_json(cache)
        else:
            tag = rows[0]["id"] + " → " + rows[-1]["id"]
            with slots.stage(job, tag, "reviewing"):
                job.log("Kiểm tra liên kết · " + tag)
                turn = job.codex_turn(provider, GUIDE + "\n" + json_text(rows), options, schema=REVIEW,
                                      images=[run.store.asset(row["file"]) for row in rows],
                                      label="Mạch hình · " + tag, timeout=timeout)
                result = json.loads(turn["text"])
            validate(result, REVIEW, "Mạch hình")
            if any(i["frame"] not in {s["id"] for s in rows} for i in result["issues"]):
                raise StoryError("Báo cáo liên kết chỉ sai mã ảnh, kiểm tra lại " + tag)
            write_json(cache, result)
        return result["issues"]

    with ThreadPoolExecutor(max_workers=5) as pool:
        issues = [row for batch in pool.map(check, range(0, len(ordered), 5)) for row in batch]
    with run.store.image_lock(run.story_id):
        if revision != run.image_plan_hash(run.plan()):
            raise StoryError("Ảnh đã đổi trong lúc kiểm định chuỗi.")
        write_json(run.path / "studio" / "sequence-review.json", dict(revision=revision, issues=issues, **coverage))
    if issues:
        return "Cần sửa mạch hình trước khi dựng. " + " ".join(
            i["frame"] + " · " + i["evidence"] + " " + i["fix"] for i in issues[:3])
    job.log(f"Đã kiểm tra đủ {len(ordered)} khung, kể cả các điểm chuyển cảnh.")
    return ""
