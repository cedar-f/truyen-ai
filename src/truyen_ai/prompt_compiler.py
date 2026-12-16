"""Pure, per-shot projection of the storyboard. No calls, files or shared state."""
from __future__ import annotations

from dataclasses import dataclass, field

from . import combat, environment, scene_design, character_art, spatial
from .visual_prompts import filter_positive

FORMAT = 4
PHASES = {
    "build": ("Lấy đà", "Giữ sức căng ở điểm tựa và hướng chuẩn bị.",
              "Không diễn trước lúc bứt tốc hay kết quả chưa có trong mô tả.", ("energy",)),
    "rush": ("Tăng tốc", "Thấy hướng dịch chuyển, quán tính và khoảng cách đang đổi.",
             "Không diễn trước điểm tác động hoặc hậu quả chưa có trong mô tả.", ("body", "energy", "motion")),
    "peak": ("Điểm nhấn", "Làm rõ tâm điểm và phản ứng đồng thời của nhân vật, không gian.",
             "Không ghép thêm tư thế lấy đà hay kết cục về sau.",
             ("body", "energy", "motion", "impact", "surroundings")),
    "echo": ("Dư chấn", "Cho thấy vị trí mới và dấu tích đã hình thành.",
             "Không lặp lại đỉnh tác động hay tái hiện lúc phát chiêu.", ("surroundings", "residue")),
    "pause": ("Nhịp lắng", "Ưu tiên biểu cảm và trạng thái đang có.",
              "Không tự thêm hành động từ nhịp trước.", ("residue",)),
}

BOARD = """Trong action, ghi đủ biểu cảm, hành động, dấu hiệu năng lực và phản ứng môi trường thực sự
nhìn thấy ở đúng ảnh này. Chỉ dẫn cả đoạn (intent, turn, movement) không được chuyển nguyên sang ảnh.
phase gợi ý tiết tấu, không được sửa sự kiện để khớp nhãn. Không mô tả tương lai trong change hay
blocking. Không dùng avoid phủ định điều đang hiện diện.\n"""
CHECK = """Đối chiếu phần gợi ý in_frame với action, camera, blocking, change, avoid, vai, mẫu, lời gốc
và thời điểm. Sửa frame nếu mất chi tiết bắt buộc hoặc trộn nhiều thời điểm. Nếu gợi ý in_frame
mâu thuẫn với nội dung cần vẽ, ghi id khung đó vào omit_hints để bỏ riêng gợi ý tự động, giữ đầy đủ
chi tiết đúng trong action. Chỉ ghi id trong nhóm đang xét. Trả [] khi mọi gợi ý đều phù hợp.\n"""


def _text(value):
    return value.strip() if isinstance(value, str) else ""


def _mapping(value):
    return value if isinstance(value, dict) else {}


def distinct(lines):
    """Compare whole rows only. Never edit substrings, attachment names or negations."""
    seen = set()
    for row in lines:
        key = " ".join(row.split()).casefold()
        if key and key not in seen:
            yield row
            seen.add(key)


@dataclass
class Frame:
    description: str
    manual: bool
    cut: bool
    phase: str = ""
    guidance: list[str] = field(default_factory=list)
    exclusions: list[str] = field(default_factory=list)
    layers: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def summary(self, job):
        return dict(phase=self.phase, layers=self.layers, notes=self.notes, warnings=self.warnings,
                    manual=self.manual, prior=bool(job.get("file") and job.get("prompt_format") != FORMAT))

    def negative(self, source):
        return "\n".join(distinct([*source.splitlines(), *self.exclusions]))

    def check(self, scene, job, source, positive, negative, keep, extra, attachments, language, *, style, design):
        """Compare independently against source fields, not the compiler's own summary."""
        expected = filter_positive("Chỉ dẫn hình ảnh\n" + source, language).strip()
        if source and expected not in positive:
            return "chỉ dẫn"
        required = [("bối cảnh", scene.get("location")), ("phong cách", style),
                    ("mốc và không gian", keep), ("chỉ dẫn chương", extra)]
        if not self.manual:
            required.append(("mô tả khung", scene.get("shot")))
            if space := spatial.at_moment(scene.get("environment",{})).get("space"):
                required.append(("mặt bằng", spatial.describe(space)))
                if space.get("avoid") and space["avoid"] not in negative:
                    return "loại trừ sai không gian"
        for actor in scene["cast"]:
            # An outfit bound to a different character is not a match.
            values = [filter_positive(actor.get(k, ""), language).strip() for k in ("name", "outfit", "props")]
            if not any(all(value in row for value in values) for row in positive.splitlines()):
                return "nhân vật và ngoại trang"
        required.extend(("hồ sơ tạo hình", cue) for cue in design)
        required.extend(("World Bible", cue) for cue in scene.get("world_cues", []))
        if not self.manual:
            if any(cue not in negative for cue in character_art.cues(scene, job, negative=True)):
                return "loại trừ sai vai hoặc trạng thái"
            required.extend(("tạo hình theo hoàn cảnh", cue) for cue in scene_design.cues(scene, job))
        for label, value in required:
            if value and (expected := filter_positive(value, language).strip()) and expected not in positive:
                return label
        if attachments and attachments not in positive:
            return "thứ tự mẫu"
        if any(row not in negative for row in distinct(job.get("negative", "").splitlines())):
            return "điều cần tránh"
        return ""


def _effects(frame, scene, cue, phase, allowed):
    # Cues describe an entire beat, sometimes split over many drawings. turn, advantage,
    # outcome, role movement and a skill's full effect can disclose a later instant.
    visible = {a["form"] for a in scene["cast"] if a.get("form")}
    roles = _mapping(cue.get("roles"))
    skills = cue.get("skills", [])
    if not isinstance(skills, list):
        frame.warnings.append("Thiếu danh sách năng lực hợp lệ. Giữ mô tả khung.")
        return
    active = phase in ("build", "rush", "peak")
    names = []
    for skill in skills:
        skill = _mapping(skill)
        form = _text(skill.get("form"))
        if (not form or form not in visible or form not in roles or not _text(skill.get("name"))
                or skill.get("status") not in ("script", "author", "approved")):
            # Shared VFX is not tagged by owner. It is unsafe to project it onto a
            # different role, even if another skill in the list belongs to that role.
            frame.warnings.append("Có năng lực ngoài hình hoặc chưa xác nhận. Bỏ lớp hiệu ứng dùng chung.")
            return
        owner = next(a["name"] for a in scene["cast"] if a.get("form") == form)
        if active:
            effect = _text(skill.get("effect")) if phase == "peak" else ""
            names.append(" · ".join(filter(None, (owner, skill["name"], effect))))
    if active:
        level = cue.get("level")
        if type(level) is int and 1 <= level <= len(combat.LEVELS):
            frame.guidance.append(f"Quy mô tối đa {level}/5 · {combat.LEVELS[level-1]}.")
        scale = {"subtle": "Tiết chế, ưu tiên biểu cảm.", "epic": "Tách lớp gần, trung và xa.",
                 "extreme": "Nhấn tương phản và chiều sâu trong cỡ cảnh đã chọn."}
        intensity = {"subtle": "Nét mực nhẹ, ít hạt.", "high": "Nhấn ánh phản và độ sâu không khí."}
        frame.guidance.extend(filter(None, (scale.get(_text(cue.get("spectacle"))),
                                             intensity.get(_text(cue.get("effects"))))))
        for actor in scene["cast"]:
            role = _mapping(roles.get(actor.get("form")))
            if role:
                keys = ("palette", "signature", "state", "limits") if phase == "peak" else ("palette", "state", "limits")
                values = list(distinct(_text(role.get(k)) for k in keys))
                if values:
                    frame.guidance.append(actor["name"] + " · " + " · ".join(values))
        frame.guidance.extend("Năng lực trong khung · " + row for row in distinct(names))
    vfx = _mapping(cue.get("vfx"))
    if not vfx:
        frame.warnings.append("Thiếu dữ liệu hiệu ứng. Dùng hành động đã phân cảnh.")
    for key in allowed:
        if value := _text(vfx.get(key)):
            frame.guidance.append(combat.LAYERS[key] + " · " + value)
            frame.layers.append(combat.LAYERS[key])
    frame.exclusions.append("Không thêm năng lực, trộn hiệu ứng giữa các vai hoặc che khuất mặt và điểm tựa.")


def compile_frame(scene, job, authored, *, local_template=False, time_cut=False):
    """Prefer an explicit edit, then the current drawing, then compatible beat cues."""
    manual = bool(job.get("custom_prompt") or scene.get("shot_override") or authored != job["prompt"])
    cut = bool(time_cut or scene.get("environment_reset") or scene.get("continuous") is False)
    description = scene["shot"] if local_template else authored
    frame = Frame(description, manual, cut)
    if cut:
        frame.notes.append("Tách khỏi khung trước. Dùng trạng thái bối cảnh hiện tại.")
    if manual:
        frame.notes.append("Giữ chỉ dẫn đã chỉnh. Bỏ gợi ý diễn xuất và hiệu ứng tự động.")
        return frame
    if scene.get("environment",{}).get("space"):
        frame.layers.append("Mặt bằng và góc máy")
    if scene.get("character_art"):
        frame.layers.append("Tạo hình theo vai và thời kỳ")
        frame.exclusions.extend(character_art.cues(scene, job, negative=True))
        for look in scene["character_art"].values():
            frame.warnings.extend(look["conflicts"])
    if scene.get("event"):
        from .event_direction import brief, SCALES
        frame.layers.append("Quy mô · " + SCALES[scene["event"]["scale"]-1])
        frame.guidance.append(brief(scene))
        if not scene.get("omit_hints") and scene["event"].get("avoid"):
            frame.exclusions.append(scene["event"]["avoid"])
    if scene.get("omit_hints"):
        frame.notes.append("Kiểm định storyboard đã loại gợi ý nhịp không phù hợp. Giữ mô tả đã chốt.")
        return frame
    if local_template:
        frame.notes.append("Đã gỡ phần mẫu trùng bố cục và phục trang.")
    motion = _mapping(scene.get("motion"))
    phase = _text(motion.get("phase"))
    if not phase and not scene.get("combat") and not scene.get("motion"):
        return frame
    if phase not in PHASES:
        frame.warnings.append("Chưa rõ nhịp của khung. Chỉ dùng storyboard và các mẫu đã chọn.")
        return frame
    cue = _mapping(scene.get("combat"))
    kind = _text(motion.get("kind"))
    if cue and cue.get("kind") != kind:
        frame.warnings.append("Loại hành động không khớp storyboard. Bỏ hiệu ứng chưa chắc chắn.")
        cue = {}
    if kind == "aftermath" and phase not in ("echo", "pause"):
        phase = "echo"
        frame.warnings.append("Cảnh hậu quả được giới hạn ở dư chấn.")
    elif kind not in environment.ACTIVE and kind != "aftermath" and phase != "pause":
        frame.warnings.append("Nhịp động không khớp loại cảnh. Dùng khoảnh khắc đã phân cảnh.")
        return frame
    frame.phase, positive, negative, allowed = PHASES[phase]
    frame.guidance.append("Theo mô tả chính nếu nhịp gợi ý khác hành động đã chốt.")
    frame.guidance.append(frame.phase + " · " + positive)
    frame.exclusions.append(negative)
    if motion.get("intent") or scene.get("performance"):
        frame.notes.append("Ưu tiên tư thế và góc máy của khung. Đã bỏ mô tả chuyển động của cả đoạn.")
    if not cut and (residue := _text(motion.get("residue"))):
        frame.guidance.append("Dấu tích từ nhịp trước nếu còn trong tầm nhìn · " + residue)
    if cue:
        _effects(frame, scene, cue, phase, allowed)
    elif kind in environment.ACTIVE:
        # v7.1 performance is a character-wide sequence, not this instant.
        for actor in scene["cast"]:
            role = _mapping(_mapping(scene.get("performance")).get(actor.get("form")))
            if limit := _text(role.get("limits")):
                frame.guidance.append(actor["name"] + " · " + limit)
            if phase == "peak" and (effect := _text(role.get("effects"))):
                frame.guidance.append(actor["name"] + " · " + effect)
        frame.guidance.append("Thể hiện lực qua trọng tâm và vật liệu tại chỗ. Mọi hiệu ứng phải có nguồn.")
    return frame


def board_guidance(units, frames, forms):
    """Let the existing storyboard reviewer see what will survive stage filtering."""
    by_id = {row["id"]: row for row in frames}
    result = {}
    for unit in units:
        tag = unit["beat"]
        if not (row := by_id.get(tag)):
            continue
        cast = [dict(form=a["form"], name=forms[a["form"]]["identity"])
                for a in row["visible"] if a["form"] in forms]
        scene = dict(unit, motion=unit, cast=cast, shot=row["action"])
        frame = compile_frame(scene, dict(prompt=row["action"]), row["action"])
        result[tag] = frame.guidance + frame.exclusions + frame.warnings
    return result
