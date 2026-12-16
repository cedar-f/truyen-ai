"""Evidence and bounded field edits for automatic script approval."""
from copy import deepcopy
import re
from unicodedata import normalize

from .contracts import CAST, SCENE, STORED_LINE, TEXT, array, issue_impact, needs_script_repair, obj, validate
from .store import StoryError

RULES = {
    "SOURCE_FACT_MISMATCH": 10,
    "WRONG_SPEAKER_OR_TARGET": 10,
    "PROFILE_PRONOUN_VIOLATION": 10,
    "TIMELINE_LAYER_ERROR": 10,
    "UNGROUNDED_COMMENTARY": 7,
    "TTS_UNREADABLE_OR_TOO_LONG": 5,
    "MISSING_BEAT_OR_EMOTION_TAG": 4,
    "STYLE_PREFERENCE": 3,
}
SOURCES = ["RAW_SOURCE", "READING_NOTES", "SERIES_PROFILE", "HANDOVER", "SCRIPT_LINE", "WORLD_BIBLE", "BOOK_EXCERPT"]
FINDINGS = array(obj(scene={"type": "integer", "minimum": 0}, field=TEXT,
                     rule_id={"type": "string", "enum": list(RULES)},
                     evidence_source={"type": "string", "enum": SOURCES}, evidence_quote=TEXT,
                     message=TEXT, fix_hint=TEXT))
AUDIT = obj(issues=FINDINGS, events=array(TEXT), open_threads=array(TEXT), revealed=array(TEXT))
VERIFY = obj(issues=FINDINGS, resolved=array(TEXT))
VERIFY_HANDOFF = obj(**AUDIT["properties"], resolved=array(TEXT))
VALUE = {"type": ["string", "integer", "null"]}
PATCH = obj(patches=array(obj(issue_id=TEXT, edits=array(obj(field=TEXT, before=VALUE, after=VALUE)), decision=TEXT)))
VERSION = 1
MAX_ROUNDS = 3
MAX_EDITS = 2
ADDRESS = re.compile(r"(lines|cast)\.([1-9][0-9]{0,5})\.([a-z_]+)")
FACT_RULES = {"SOURCE_FACT_MISMATCH", "WRONG_SPEAKER_OR_TARGET", "PROFILE_PRONOUN_VIOLATION", "UNGROUNDED_COMMENTARY"}


def text_key(value):
    return " ".join(normalize("NFC", value).casefold().split()) if isinstance(value, str) else value


def field_target(scene, field):
    if field in SCENE["properties"] and field not in {"lines", "cast"}:
        return scene, field, SCENE
    match = ADDRESS.fullmatch(field)
    if match:
        group, ordinal, key = match.groups()
        schema = STORED_LINE if group == "lines" else CAST
        index = int(ordinal) - 1
        if index < len(scene[group]) and key in schema["properties"]:
            return scene[group][index], key, schema
    return None


def _strings(value):
    if isinstance(value, str):
        yield text_key(value)
    elif isinstance(value, list):
        for entry in value:
            yield from _strings(entry)
    elif isinstance(value, dict):
        for entry in value.values():
            yield from _strings(entry)


def findings(rows, payload):
    """Match quoted evidence against the actual scoped input and attach stable issue IDs."""
    canon = [row["detail"] for row in payload.get("world_bible",{}).get("facts",[])
             if (row.get("layer"),row.get("status")) in {("author","locked"),("approved","explicit")}]
    sources = [payload["source"], *payload.get("prior_visual", {}).get("sources", {}).values()]
    evidence = dict(zip(SOURCES, (sources, payload["reading_notes"], payload["address_matrix_vi"],
                                  payload["continuity"], payload["scenes"], canon,
                                  [r["text"] for r in payload.get("source_comparison", [])]), strict=True))
    result = {}
    for row in rows:
        scene, field, rule = row["scene"], row["field"].strip(), row["rule_id"]
        if scene > len(payload["scenes"]) or not row["message"].strip():
            raise StoryError(f"Kiểm định trả vị trí hoặc nhận xét chưa hợp lệ tại {payload['segment_id']}.")
        located = bool(scene and field_target(payload["scenes"][scene - 1], field))
        impact = RULES[rule]
        quote = text_key(row["evidence_quote"].strip())
        source = row["evidence_source"]
        scope = evidence[source]
        if source == "SCRIPT_LINE":
            match = ADDRESS.fullmatch(field)
            scope = (payload["scenes"][scene - 1][match[1]][int(match[2]) - 1] if match and located
                     else payload["scenes"][scene - 1] if scene else scope)
        verified = ((source != "SCRIPT_LINE" or rule not in FACT_RULES) and len(quote) >= 4
                    and any(quote in text for text in _strings(scope)))
        key = f"{payload['segment_id']}:{scene}:{field if located else 'scene'}:{rule}"
        item = {**row, "id": key, "field": field if located else "", "impact": impact,
                "severity": "error" if impact == 10 else "warning", "evidence_verified": verified}
        if impact == 3 or (impact != 10 and not verified):
            item.update(impact=3, advisory=True)
        elif not verified or not located:
            item["manual_reason"] = ("Chưa đối chiếu được trích dẫn của lỗi nặng." if not verified else
                                     "Cần xem cả cảnh hoặc thêm dữ liệu để sửa chính xác.")
        if source == "BOOK_EXCERPT" and impact == 10 and verified:
            item["manual_reason"] = "Nguồn truyện và EPUB khác ý. Xác nhận chủ ý chuyển thể trước khi sửa."
        saved = result.get(key)
        if saved is None or (saved.get("advisory", False), bool(saved.get("manual_reason"))) > (
            item.get("advisory", False), bool(item.get("manual_reason"))
        ):
            result[key] = item
    return list(result.values())


def blockers(report, limit):
    return [issue for part in report["sections"] for issue in part["issues"] if needs_script_repair(issue, limit)]


def score(issues, limit):
    impacts = [issue_impact(row) for row in issues if needs_script_repair(row, limit)]
    return impacts.count(10) + impacts.count(None), len(impacts), sum(10 if value is None else value for value in impacts)


def verification(previous, response, payload, patched, *, hard_only):
    """Only a checked and changed finding may disappear from the previous report."""
    resolved = set(response["resolved"]) & patched
    previous_by_id = {row["id"]: row for row in previous}
    touched = {(row["scene"], row["field"]) for row in previous if row["id"] in patched}
    kept = {row["id"]: row for row in previous if row["id"] not in resolved}
    for row in findings(response["issues"], payload):
        key = row["id"]
        if key in previous_by_id or row["severity"] == "error" or (not hard_only and (row["scene"], row["field"]) in touched):
            # Changing the category or quoting weak evidence cannot silently clear a previous blocker.
            old = previous_by_id.get(key)
            kept[key] = old if old and row.get("advisory") and not old.get("advisory") else row
    return list(kept.values())


def _unit(segment, scene, field):
    match = ADDRESS.fullmatch(field)
    slot = ".".join(match.groups()[:2]) if match else field
    return (segment, scene, slot)


def _allowed(field):
    if field.startswith("lines.") and field.rsplit(".", 1)[1] in {"text", "tts_text_vi"}:
        prefix = field.rsplit(".", 1)[0]
        return {prefix + ".text", prefix + ".tts_text_vi"}
    if field in {"timeline", "narrative_mode"}:
        return {"timeline", "narrative_mode"}
    return {field}


def _changes(scene, issue, edits, old_values, terms):
    allowed = _allowed(issue["field"])
    changes, checked = {}, set()
    for edit in edits:
        field = edit["field"]
        if field not in allowed or field in checked:
            raise StoryError("Bản vá có ô trùng hoặc ngoài vị trí cần sửa.")
        target, key, schema = field_target(scene, field)
        before, after = edit["before"], edit["after"]
        if key in {"title", "shot", "location", "outfit", "props", "text", "tts_text_vi"} and isinstance(after, str):
            after = terms(after)
        if before != target.get(key):
            raise StoryError("Giá trị gốc của ô vừa thay đổi.")
        checked.add(field)
        if text_key(after) == text_key(before):
            continue
        if text_key(after) in old_values.get(field, ()):
            raise StoryError("Bản vá lặp lại giá trị đã bỏ ở vòng trước.")
        validate(after, schema["properties"][key], field)
        changes[field] = (before, after)
    if issue["field"] not in changes:
        raise StoryError("Bản vá chưa sửa đúng vị trí đã báo.")
    if issue["field"].endswith(".text"):
        prefix = issue["field"].rsplit(".", 1)[0]
        line, _, _ = field_target(scene, issue["field"])
        if line.get("tts_text_vi") and prefix + ".tts_text_vi" not in checked:
            raise StoryError("Cần cập nhật lời đọc riêng cùng phụ đề để hai bản giữ đúng nghĩa.")
    return changes


def apply_patches(run, part, issues, response, ledger):
    """Apply independently valid surgical edits and preserve every unaffected field."""
    segment = part["segment_id"]
    allowed = {row["id"]: row for row in issues if row["field"] and not row.get("manual_reason")}
    candidate = deepcopy(part)
    terms = run.script_terms()
    successes, rejected, seen, used = [], [], set(), set()
    for patch in response["patches"]:
        key = patch["issue_id"]
        issue = allowed.get(key)
        if issue is None or key in seen:
            rejected.append("Bỏ bản vá có mã nhận xét trùng hoặc ngoài phạm vi.")
            continue
        seen.add(key)
        number = issue["scene"]
        scene = candidate["scenes"][number - 1]
        unit = _unit(segment, number, issue["field"])
        history = [entry for entry in ledger if tuple(entry["unit"]) == unit]
        if len({entry["round"] for entry in history}) >= MAX_EDITS:
            rejected.append(f"{key} đã chạm giới hạn sửa tự động.")
            continue
        old_values = {}
        for entry in history:
            for field, (before, _) in entry["changes"].items():
                old_values.setdefault(field, []).append(text_key(before))
        try:
            changes = _changes(scene, issue, patch["edits"], old_values, terms)
            if any((number, field) in used for field in changes):
                raise StoryError("Một bản vá khác đã sửa ô này trong cùng vòng.")
            edited = deepcopy(scene)
            for field, (_, after) in changes.items():
                target, name, _ = field_target(edited, field)
                target[name] = after
            run.validate_scenes([edited], f"{segment} · Cảnh {number}")
        except StoryError as exc:
            rejected.append(f"{key} · {exc}")
            continue
        candidate["scenes"][number - 1] = edited
        used.update((number, field) for field in changes)
        successes.append({"issue_id": key, "unit": list(unit), "changes": changes, "decision": patch["decision"]})
    return candidate, successes, rejected
