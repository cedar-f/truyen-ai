"""Generate bounded scene edits from a current script review."""

import json
import re
from copy import deepcopy

from .contracts import CAST, LINE, NUMBER, SCENE, TEXT, array, needs_script_repair, obj, validate
from .prompt_library import prompt as render_prompt
from .store import StoryError, json_text

REPAIR_SCHEMA = obj(fixes=array(obj(
    scene=NUMBER, reason=TEXT, revised={"anyOf": [SCENE, {"type": "null"}]},
    locations=array(obj(issue=NUMBER, field=TEXT)),
)))
REPAIR_PROMPT = render_prompt("script-repair") + "\n\n"


def repair_targets(script, report, *, errors_only=False, impact_limit=None) -> list[dict]:
    issues = {part["segment_id"]: part["issues"] for part in report.get("sections", [])}
    targets = []
    for part in script["sections"]:
        segment = part["segment_id"]
        findings = [{**issue, "number": number} for number, issue in enumerate(issues.get(segment, []), 1)
                    if (not errors_only or issue["severity"] == "error")
                    and (impact_limit is None or needs_script_repair(issue, impact_limit))]
        for scene in range(1, len(part["scenes"]) + 1):
            relevant = [issue for issue in findings if issue["scene"] in (0, scene)]
            if relevant:
                targets.append({"id": f"{segment}:{scene}", "section": segment, "scene": scene, "issues": relevant})
    return targets


def revised_script(script, targets, fixes) -> dict:
    if not isinstance(fixes, list) or not fixes:
        raise StoryError("Chọn cảnh đã sửa để áp dụng.")
    allowed = {target["id"]: target for target in targets}
    result = deepcopy(script)
    sections = {part["segment_id"]: part["scenes"] for part in result["sections"]}
    used = set()
    for fix in fixes:
        if not isinstance(fix, dict) or not isinstance(fix.get("id"), str):
            raise StoryError("Bản sửa cần chỉ rõ cảnh cần áp dụng.")
        tag = fix["id"]
        if tag not in allowed or tag in used or not isinstance(fix.get("revised"), dict):
            raise StoryError("Chọn mỗi cảnh cần sửa đúng một lần.")
        target = allowed[tag]
        sections[target["section"]][target["scene"] - 1] = fix["revised"]
        used.add(tag)
    return result


def repair_comparisons(before, after, tags) -> list[dict]:
    old = {part["segment_id"]: part["scenes"] for part in before["sections"]}
    new = {part["segment_id"]: part["scenes"] for part in after["sections"]}
    comparisons = []
    for tag in tags:
        segment, _, number = tag.partition(":")
        index = int(number) - 1
        original, revised = old[segment][index], new[segment][index]
        if original != revised:
            comparisons.append({"id": tag, "section": segment, "scene": index + 1,
                                "before": original, "after": revised})
    return comparisons


def valid_location(scene, field):
    if field in SCENE["properties"].keys() - {"lines", "cast"}:
        return True
    match = re.fullmatch(r"(lines|cast)\.([1-9][0-9]{0,5})\.([a-z_]+)", field)
    if not match:
        return False
    group, number, key = match.groups()
    fields = LINE if group == "lines" else CAST
    return int(number) <= len(scene[group]) and key in fields["properties"]


def suggest_repairs(job, provider, options, timeout, segment, payload, scenes, targets) -> tuple[dict, dict, dict]:
    turn = job.codex_turn(
        provider, REPAIR_PROMPT + json_text(payload), options, timeout=timeout, schema=REPAIR_SCHEMA,
        label=f"Đề xuất sửa kịch bản · {segment}",
    )
    try:
        result = json.loads(turn["text"])
    except json.JSONDecodeError as exc:
        raise StoryError(f"Codex trả bản sửa chưa hợp lệ tại {segment}.") from exc
    validate(result, REPAIR_SCHEMA, f"Bản sửa {segment}")
    allowed = {target["scene"]: target for target in targets}
    proposals, notes, locations, used = {}, {}, {}, set()
    for fix in result["fixes"]:
        number = fix["scene"]
        if number not in allowed or number in used:
            raise StoryError(f"Bản sửa {segment} có cảnh trùng hoặc ngoài danh sách cần sửa.")
        used.add(number)
        target = allowed[number]
        tag = target["id"]
        issue_numbers = {issue["number"] for issue in target["issues"]}
        locations[tag] = [
            location for location in fix["locations"]
            if location["issue"] in issue_numbers and valid_location(scenes[number - 1], location["field"])
        ]
        revised, reason = fix["revised"], fix["reason"].strip()
        basis = payload.get("draft_scene") or scenes[number - 1]
        if revised is not None and revised != basis:
            proposals[tag] = {"reason": reason, "revised": revised}
        else:
            notes[tag] = reason or "AI đề xuất giữ nội dung đang xem."
    for number in allowed.keys() - used:
        notes[allowed[number]["id"]] = "AI chưa đưa ra bản sửa cho cảnh này. Bạn có thể sửa trực tiếp bên dưới."
    return proposals, notes, locations
