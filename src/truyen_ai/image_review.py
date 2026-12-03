"""Check export dimensions and use attached images to review visual continuity."""
import json
import math

from PIL import Image, ImageOps

from .contracts import TEXT, array, obj, validate
from .design_library import BOARDS
from .prompt_library import prompt as render_prompt
from .store import StoryError, digest, json_text, read_json, write_json

REVIEW_CODES = ("background", "identity", "staging", "acting", "clarity", "other")
REVIEW_ISSUES = array(obj(code={"type": "string", "enum": list(REVIEW_CODES)}, message=TEXT))
REVIEW_SCHEMA = obj(issues=REVIEW_ISSUES, prompt=TEXT)
REFERENCE_REVIEW_SCHEMA = obj(issues=REVIEW_ISSUES, notes=array(TEXT), prompt=TEXT)
REFERENCE_CHECKS = render_prompt("image-audit-reference")


class ImageReviewChanged(StoryError):
    """The saved image or one of its references changed during review."""


def review_input(run, plan, item):
    request = run.image_request(plan, item)
    source = run.store.asset(item["file"])
    references = [ref for ref in request["references"] if ref["file"] and ref["file"] != item["file"]]
    inputs = [item["file"], item.get("image_basis"), request["prompt"], references]
    if item["kind"] == "reference":
        inputs.extend((REFERENCE_CHECKS, REFERENCE_REVIEW_SCHEMA))
    revision = digest(json_text(inputs))
    return request, source, references, revision


def review_file(run, item):
    return run.path / "studio" / "image-reviews" / (item["id"] + ".json")


def summary(run, plan, item, target):
    path = review_file(run, item)
    if not (item.get("group") and item.get("size") or path.is_file()) or not item["file"]:
        return None
    source = run.store.asset(item["file"])
    if not source.is_file():
        return None
    size = item.get("size")
    if not size:
        with Image.open(source) as original:
            size = ImageOps.exif_transpose(original).size
    width, height = size
    scale = min(target[0] / width, target[1] / height)
    coverage = min(width / height / (target[0] / target[1]), (target[0] / target[1]) / (width / height))
    current = run.job_status(plan, item) in {"Chờ duyệt", "Đã duyệt"}
    report = {}
    if current and path.is_file():
        saved = read_json(path)
        if saved["revision"] == review_input(run, plan, item)[-1]:
            report = saved
    issues = []
    fixes = []
    output_size = f"{target[0]} × {target[1]}"
    if item["kind"] != "reference" and scale > 1.001:
        issues.append({"code": "size", "message": f"Ảnh {width} × {height} cần phóng {scale:.2f}× khi dựng {output_size}."})
        fixes.append(f"Tạo ảnh gốc độ phân giải ít nhất {output_size}. Giữ nét mặt, viền và chi tiết quan trọng rõ.")
    if item["kind"] != "reference" and coverage < .78:
        issues.append({"code": "aspect", "message": "Tỷ lệ ảnh sẽ để lại viền lớn trong video ngang."})
        fixes.append("Bố cục lại ảnh theo khung ngang 16:9. Giữ các dấu mốc và đưa chủ thể vào vùng an toàn.")
    issues.extend(report.get("issues", []))
    if report.get("prompt"):
        fixes.append(report["prompt"])
    return {
        "size": [width, height], "target": list(target), "issues": issues, "notes": report.get("notes", []),
        "prompt": "\n\n".join(fixes),
        "checked": bool(report) and not report.get("error"), "error": report.get("error", ""),
        "canUpscale": current and bool(issues) and all(issue["code"] == "size" for issue in issues),
    }


def inspect(run, plan, item, provider, job, options, timeout, target):
    request, source, references, revision = review_input(run, plan, item)
    paths = [source, *(run.store.asset(ref["file"]) for ref in references)]
    roles = {"background": "Bối cảnh đã duyệt", "character": "Mẫu nhân vật", "previous": "Khung trước cùng cụm",
             "event": "Khung hồi tưởng gốc", **BOARDS,
             "base": "Ảnh gốc của biến thể bối cảnh"}
    attachments = [f"Ảnh 1 (cần kiểm tra): {source.name}"]
    attachments.extend(f"Ảnh {i}: {roles[ref['role']]} · {ref['name']} · {path.name}"
                       for i, (ref, path) in enumerate(zip(references, paths[1:]), 2))
    checks = REFERENCE_CHECKS if item["kind"] == "reference" else render_prompt(f"image-audit-{item['kind']}")
    prompt = render_prompt("image-audit", checks=checks, width=target[0], height=target[1],
                           attachments="\n".join(attachments), image=request["prompt"])
    job.log(f"Kiểm tra liên kết và độ rõ · {item['id']}")
    schema = REFERENCE_REVIEW_SCHEMA if item["kind"] == "reference" else REVIEW_SCHEMA
    try:
        turn = job.codex_turn(provider, prompt, options, label=f"Kiểm tra {item['id']}",
                              schema=schema, images=paths, timeout=timeout)
        result = json.loads(turn["text"])
        validate(result, schema, "Kiểm tra ảnh")
        issues = [{"code": row["code"], "message": row["message"].strip()[:400]}
                  for row in result["issues"][:6] if row["message"].strip()]
        correction = result["prompt"].strip()[:8500]
        if issues and not correction:
            correction = "Giữ bối cảnh đã duyệt, nhận diện và vị trí nhân vật theo mô tả. Chỉnh các điểm sau.\n" + "\n".join(
                row["message"] for row in issues
            )
        report = {"issues": issues, "prompt": correction if issues else ""}
        if "notes" in result:
            report["notes"] = [note.strip()[:400] for note in result["notes"][:6] if note.strip()]
    except (StoryError, ValueError, OSError) as exc:
        job.log(f"Chưa kiểm tra được {item['id']} · {exc}")
        report = {"error": str(exc)}
    with run.store.lock(run.story_id, timeout=3):
        job.checkpoint()
        fresh_plan = run.plan()
        fresh = run.job(fresh_plan, item["id"])
        if not fresh["file"] or review_input(run, fresh_plan, fresh)[-1] != revision:
            raise ImageReviewChanged("Ảnh hoặc bối cảnh vừa thay đổi. Kiểm tra lại bản hiện tại.")
        write_json(review_file(run, item), {**report, "revision": revision,
                                           "file": item["file"], "image_basis": item.get("image_basis")})
    return report


def upscale(source, destination, target):
    with Image.open(source) as original:
        image = ImageOps.exif_transpose(original).convert("RGB")
        scale = min(target[0] / image.width, target[1] / image.height)
        if scale <= 1:
            raise StoryError("Ảnh đã đủ kích thước cho khung xuất.")
        size = math.ceil(image.width * scale), math.ceil(image.height * scale)
        image.resize(size, Image.Resampling.LANCZOS).save(destination, "PNG")
