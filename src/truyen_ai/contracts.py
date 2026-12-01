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
STORED_LINE = {**LINE, "required": ["speaker", "listener", "text"]}
STORED_SCENE = {
    **SCENE,
    "properties": {**SCENE["properties"], "lines": array(STORED_LINE)},
    "required": [key for key in SCENE["required"] if key != "narrative_mode"],
}

CONTRACTS = {
    "read": obj(
        events=array(obj(actor=TEXT, action=TEXT, target=TEXT, when=TEXT)),
        speakers=array(obj(speaker=TEXT, listener=TEXT, intent=TEXT)),
        uncertainties=array(TEXT),
    ),
    "write": obj(scenes=array(SCENE)),
    "review": obj(
        issues=array(obj(scene=NUMBER, severity={"type": "string", "enum": ["error", "warning"]}, message=TEXT)),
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


def validate(value, schema, label: str) -> None:
    error = next(iter(Draft202012Validator(schema).iter_errors(value)), None)
    if error:
        path = ".".join(str(part) for part in error.absolute_path)
        raise StoryError(f"{label} sai schema tại {path or 'gốc'}: {error.message}")
