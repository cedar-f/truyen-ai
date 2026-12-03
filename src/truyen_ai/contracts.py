"""JSON contracts shared by the CLI call and local validation."""
from __future__ import annotations

from jsonschema import Draft202012Validator

from .store import StoryError


def obj(**fields):
    return {"type": "object", "properties": fields, "required": list(fields), "additionalProperties": False}


def array(items):
    return {"type": "array", "items": items}


TEXT = {"type": "string"}
NUMBER = {"type": "integer"}
VISUAL_EN = obj(camera=TEXT, pose_action=TEXT, expression=TEXT, lighting_mood=TEXT, in_image_text=TEXT,
                render_tier={"type": "string", "enum": ["A", "B", "C"]})
COMPILE_VISUALS = obj(items=array(obj(id=TEXT, exec_en=VISUAL_EN)))
SCRIPT_IMPACT_LIMIT = 4
LINE_KINDS = {"ke": "Lời kể", "thoai": "Thoại", "binh": "Lời bình"}
NARRATIVE_MODES = {"hien-tai": "Hiện tại", "hoi-tuong": "Hồi tưởng", "suy-nghi": "Suy nghĩ"}
EMOTIONS = {
    "tu-nhien": ("Tự nhiên", 1.0),
    "tram-lang": ("Trầm lắng", 1.14),
    "cang-thang": ("Căng thẳng", 0.94),
    "kien-dinh": ("Kiên định", 1.04),
}
CAST = obj(name=TEXT, outfit=TEXT, props=TEXT)
LINE = obj(
    speaker=TEXT, listener=TEXT, text=TEXT,
    kind={"type": "string", "enum": list(LINE_KINDS)},
    emotion={"type": "string", "enum": list(EMOTIONS)},
    pause_ms=NUMBER,
)
SCENE = obj(
    title=TEXT, timeline=TEXT, location=TEXT, shot=TEXT, cast=array(CAST), lines=array(LINE),
    narrative_mode={"type": "string", "enum": list(NARRATIVE_MODES)},
)
STORED_LINE = {**LINE, "properties": {**LINE["properties"], "tts_text_vi": TEXT},
               "required": ["speaker", "listener", "text"]}
STORED_SCENE = {
    **SCENE,
    "properties": {**SCENE["properties"], "lines": array(STORED_LINE)},
    "required": [key for key in SCENE["required"] if key != "narrative_mode"],
}

READING = obj(
    events=array(obj(actor=TEXT, action=TEXT, target=TEXT, when=TEXT)),
    speakers=array(obj(speaker=TEXT, listener=TEXT, intent=TEXT)),
    uncertainties=array(TEXT),
)

CONTRACTS = {
    "read": READING,
    "read-batch": obj(sections=array(obj(segment_id=TEXT, facts=READING))),
    "write": obj(scenes=array(SCENE)),
    "review": obj(
        issues=array(obj(scene=NUMBER, severity={"type": "string", "enum": ["error", "warning"]}, message=TEXT,
                         impact={"type": "integer", "minimum": 0, "maximum": 10})),
        events=array(TEXT),
        open_threads=array(TEXT),
        revealed=array(TEXT),
    ),
    "art": obj(
        shots=array(obj(scene_id=TEXT, prompt=TEXT)),
        references=array(obj(character_id=TEXT, prompt=TEXT)),
    ),
    "scene-art": obj(
        openings=array(obj(shot=TEXT, variant=TEXT, layout=TEXT, staging=TEXT)),
    ),
}
CONTRACTS["read-batch-dual"] = obj(
    sections=array(obj(segment_id=TEXT, facts=obj(**READING["properties"], evidence_quotes=array(TEXT)))),
    eof_canary=TEXT,
)
CONTRACTS["write-dual"] = obj(scenes=array({
    **SCENE, "properties": {**SCENE["properties"], "lines": array(obj(**LINE["properties"], tts_text_vi=TEXT))},
}))
CONTRACTS["art-dual"] = obj(
    shots=array(obj(scene_id=TEXT, prompt=TEXT, exec_en=VISUAL_EN)),
    references=array(obj(character_id=TEXT, prompt=TEXT, exec_en=VISUAL_EN)),
)
CONTRACTS["scene-art-dual"] = obj(openings=array(obj(shot=TEXT, variant=TEXT, layout=TEXT, staging=TEXT, layout_en=TEXT)))


def issue_impact(issue: dict) -> int | None:
    if issue["severity"] == "error":
        return 10
    score = issue.get("impact")
    return min(score, 9) if type(score) is int and 0 <= score <= 10 else None


def needs_script_repair(issue: dict, limit: int = SCRIPT_IMPACT_LIMIT) -> bool:
    score = issue_impact(issue)
    return issue["severity"] == "error" or not issue.get("advisory") and (score is None or score >= limit)


def validate(value, schema, label: str) -> None:
    error = next(iter(Draft202012Validator(schema).iter_errors(value)), None)
    if error:
        path = ".".join(str(part) for part in error.absolute_path)
        raise StoryError(f"{label} sai schema tại {path or 'gốc'}: {error.message}")
