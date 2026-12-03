"""Store bilingual directions and compile Qwen prompts from actual attachment order."""
from __future__ import annotations

import json
import re
from pathlib import Path

from .contracts import COMPILE_VISUALS, TEXT, VISUAL_EN, obj, validate
from .prompt_library import chapter_prompt, prompt
from .store import StoryError, digest, json_text, read_json, write_json

VERSION = "bilingual-v1"
VI_MARKS = re.compile(r"[ăâđêôơưĂÂĐÊÔƠƯàáãèéìíòóõùúýÀÁÃÈÉÌÍÒÓÕÙÚÝ\u1ea0-\u1ef9]")
EXEC_FIELDS = ("camera", "pose_action", "expression", "lighting_mood")
ROLE_RULES = {
    "layout": "Use the camera framing, silhouettes, positions, and gesture. Exclude sketch lines.",
    "background": "Retain the approved floor plan, landmark positions, materials, and light direction.",
    "base": "Keep the approved architecture and landmarks while taking the requested angle.",
    "character": "Use only facial identity, proportions, hair, and the appropriate costume. Exclude sheet layout and poses.",
    "event": "Preserve the location, people, and condition of the recorded event. Change only the requested view or acting.",
    "previous": "Maintain spatial and visual continuity. Use the new pose and expression for this beat.",
    "equipment": "Use the approved weapon or prop design. Include it only if the beat calls for it.",
    "scale": "Use the relative proportions and scale. Exclude the comparison sheet layout.",
    "repair": "This is the source to repair. Keep the approved lighting, perspective, and surrounding details.",
}


def series_path(folder):
    return folder / "studio" / "series-language.json"


def language_profile(folder):
    path = series_path(folder)
    return read_json(path) if path.is_file() else {}


def save_language_profile(folder, value):
    if not isinstance(value, dict):
        raise StoryError("Hồ sơ ngôn ngữ cần là một đối tượng.")
    style = value.get("canonical_style_en", "")
    if not isinstance(style, str) or len(style) > 2000 or VI_MARKS.search(style):
        raise StoryError("Nhập phong cách thực thi bằng tiếng Anh, tối đa 2000 ký tự.")
    result = {"canonical_style_en": style.strip()}
    for field in ("glossary_vi_en", "address_matrix_vi", "pronunciation_vi"):
        rows = value.get(field, {})
        if not isinstance(rows, dict) or len(rows) > 120 or any(
            not isinstance(entry, str) or not name.strip() or len(name) > 160 or len(entry) > 500
            or field == "glossary_vi_en" and VI_MARKS.search(entry)
            for name, entry in rows.items()
        ):
            raise StoryError("Từ điển cần tối đa 120 cặp hợp lệ. Cột thực thi của thuật ngữ dùng tiếng Anh.")
        result[field] = {name.strip(): entry.strip() for name, entry in rows.items() if entry.strip()}
    write_json(series_path(folder), result)
    return result


class ExecutionLanguageError(StoryError):
    """Generated visual instructions need to be compiled again from the Vietnamese brief."""


def validate_english(value):
    validate(value, VISUAL_EN, "Chỉ dẫn ảnh EN")
    if not any(value[field].strip() for field in EXEC_FIELDS):
        raise ExecutionLanguageError("Chỉ dẫn thực thi ảnh tiếng Anh đang trống.")
    invalid = [field for field in EXEC_FIELDS if VI_MARKS.search(value[field])]
    if invalid:
        raise ExecutionLanguageError("Các trường " + ", ".join(invalid) +
                                     " cần dùng tiếng Anh. Tên riêng dùng cách viết không dấu hoặc theo từ điển, "
                                     "chữ thực sự xuất hiện trong ảnh giữ nguyên ở ô riêng.")
    return value


def brief(run, plan, item, guidance):
    group = plan.get("scene_groups", {}).get(item.get("group"), {})
    return {
        "id": item["id"], "kind": item["kind"], "ui_vi": run.image_prompt(plan, item),
        "staging_vi": group.get("staging", ""), "chapter_vi": chapter_prompt(run.path, "image-" + item["kind"]),
        "step_guidance": guidance,
    }


def key_for(value, profile):
    return digest(json_text([VERSION, value, profile.get("glossary_vi_en", {}), profile.get("canonical_style_en", "")]))


def remember_native(run, plan, item, value, profile):
    authored = brief(run, plan, item, "")
    if authored["ui_vi"] == item["prompt"] and not authored["chapter_vi"]:
        try:
            validate_english(value)
        except ExecutionLanguageError:
            # A generated English field is optional at this point. Keep the reviewed source brief
            # and let preflight compile this item before it reaches the worker.
            return
        item["prompt_exec"] = {"source": key_for(authored, profile),
                               "exec_en": value, "mode": "synced"}


def pending_prompt(run, plan, item, guidance, profile):
    value = brief(run, plan, item, guidance)
    stored = item.get("prompt_exec", {})
    if stored.get("mode") == "override" or stored.get("source") == key_for(value, profile):
        return None
    return value


def compile_pending(run, provider, job, options, items, guidance, timeout):
    """Save valid English instructions and retry only fields still needing translation."""
    profile = language_profile(run.store.story_dir(run.story_id))
    plan = run.plan()
    queue = [value for item in items
             if (value := pending_prompt(run, plan, item, guidance.get(item["kind"], ""), profile))]
    if not queue:
        return
    settings = json_text({
        "canonical_style_en": profile.get("canonical_style_en", ""), "glossary_vi_en": profile.get("glossary_vi_en", {}),
    })
    corrections = {}
    for attempt in range(2):
        job.checkpoint()
        job.log(f"Đồng bộ {len(queue)} chỉ dẫn ảnh tiếng Anh." if not attempt else
                f"Thử lại phần tiếng Anh chưa đạt · {', '.join(corrections)}.")
        request = prompt("visual-compile-en", language=prompt("visual-execution-language"), profile=settings,
                         corrections=json_text(corrections), inputs=json_text(queue))
        result = json.loads(job.codex_turn(provider, request, options, label="Đồng bộ prompt ảnh", schema=COMPILE_VISUALS,
                                           timeout=timeout)["text"])
        validate(result, COMPILE_VISUALS, "Đồng bộ prompt ảnh")
        replies = {row["id"]: row["exec_en"] for row in result["items"]}
        if len(result["items"]) != len(queue) or replies.keys() != {row["id"] for row in queue}:
            raise StoryError("Bản EN chưa khớp các mã ảnh được gửi. Kiểm tra trước khi thuê máy.")
        compiled, corrections = {}, {}
        for tag, value in replies.items():
            try:
                compiled[tag] = validate_english(value)
            except ExecutionLanguageError as exc:
                corrections[tag] = str(exc)
        job.checkpoint()
        if compiled:
            with run.store.lock(run.story_id, timeout=3):
                plan = run.plan()
                for value in queue:
                    tag = value["id"]
                    if tag not in compiled:
                        continue
                    current = run.job(plan, tag)
                    if pending_prompt(run, plan, current, value["step_guidance"], profile) != value:
                        raise StoryError("Chỉ dẫn ảnh vừa thay đổi. Nạp lại trước khi thuê máy.")
                    current["prompt_exec"] = {"source": key_for(value, profile), "exec_en": compiled[tag], "mode": "synced"}
                write_json(run.path / "image-jobs.json", plan)
            job.result_saved()
        if not corrections:
            return
        queue = [value for value in queue if value["id"] in corrections]
    tag, reason = next(iter(corrections.items()))
    raise StoryError(f"Còn {len(corrections)} chỉ dẫn ảnh tiếng Anh chưa đạt sau hai lượt đồng bộ. {tag} · {reason}")


def qwen_prompt(direction, roles, style, *, repair="", triggers=()):
    if repair and VI_MARKS.search(repair):
        raise StoryError("Chỉ dẫn sửa ảnh cần được đồng bộ sang tiếng Anh trước khi gửi.")
    if VI_MARKS.search(style):
        raise StoryError("Khối phong cách dùng cho Qwen cần bằng tiếng Anh.")
    if direction:
        validate_english(direction)
    role_lock = [f"Picture {index}: {ROLE_RULES[role]}" for index, role in enumerate(roles, 1)]
    parts = role_lock
    if triggers:
        parts.append("Active LoRA keywords: " + ", ".join(triggers))
    if repair:
        parts.append(f"Edit Picture 1. {repair} Keep its existing perspective and every approved surrounding detail.")
    elif direction:
        parts.extend(f"{name}: {direction[key]}" for key, name in (
            ("pose_action", "Subject and action"), ("expression", "Expression"), ("camera", "Camera and landmarks"),
            ("lighting_mood", "Lighting and atmosphere"),
        ) if direction[key])
    if style:
        parts.append(style)
    parts.append("No speech bubbles, captions, or watermark.")
    if direction and direction["in_image_text"]:
        parts.append("Exact diegetic inscription only: " + json.dumps(direction["in_image_text"], ensure_ascii=False))
    else:
        parts.append("No visible text.")
    return "\n".join(parts)


def compile_repair(run, provider, job, options, text_vi, timeout):
    schema = obj(edit_instruction_en=TEXT)
    profile = language_profile(run.store.story_dir(run.story_id))
    request = prompt("visual-compile-repair", glossary=json_text(profile.get("glossary_vi_en", {})), repair=text_vi)
    value = json.loads(job.codex_turn(provider, request, options, label="Đồng bộ prompt sửa ảnh", schema=schema,
                                      timeout=timeout)["text"])
    validate(value, schema, "Chỉ dẫn sửa ảnh")
    translated = value["edit_instruction_en"].strip()
    if not translated or VI_MARKS.search(translated):
        raise StoryError("Bản dịch chỉ dẫn sửa ảnh cần là tiếng Anh trước khi thuê GPU.")
    return translated
