"""Resolve approved visual references from a shot's cast and visible props."""
from __future__ import annotations

import re
import unicodedata

from .design_library import BOARDS, PROP_BOARDS, prop_board_id


def director_locked(item):
    """A viewer's decision belongs only to this version of this frame."""
    return bool(item.get("kind") == "shot" and item.get("file") and item.get("director_lock") == item["file"])


# These are storyboard categories, matching the two independently uploaded boards.
# Keep accents here. For example, "vòng" and "vọng" have very different meanings.
_TOKENS = {
    "weapon": re.compile(r"\b(?:kim cô bổng|bổng|gậy|kiếm|đao|thương dài|giáo dài|cung tên|vũ khí|"
                         r"trượng|đinh ba|chùy|rìu|song đao|cây cung|thanh đao)\b"),
    "equipment": re.compile(r"\b(?:kim cô(?! bổng)|vòng (?:cổ|tay|đầu|bạc|vàng|đồng|ngọc|kim cô)|"
                            r"chuỗi hạt|tràng hạt|dây chuyền|khuyên tai|hoa tai|nhẫn|trâm|vương miện|"
                            r"mũ|mặt nạ|bùa|ngọc bội|quạt|hồ lô|ấn tín|túi|phụ kiện|đạo cụ)\b"),
}
_ABSENT = re.compile(
    r"\b(?:(?<!ngộ )không (?:có|mang|cầm|đeo|vẽ|còn|xuất hiện|thấy)|chưa (?:có|mang|đeo)|"
    r"chỉ (?:được )?(?:nhắc|nói|kể)|ngoài (?:khung|hình)|đã mất|để mất|tay (?:để )?trống|"
    r"vắng mặt|không hiện diện)\b|^không$|^mất "
)
_TRANSIENT = re.compile(r"\b(?:tháo|rời (?:khỏi|đầu|trán)|vừa rơi|đã bỏ|đã trao|vừa trao|vừa mất)\b")


def _clauses(text):
    lowered = unicodedata.normalize("NFC", text).casefold()
    return [" ".join(part.split()) for part in re.split(r"[,.;!?\n]|\bvà\b", lowered) if part.strip()]


def inherited_props(previous):
    """An action involving a prop is not itself the next frame's wardrobe."""
    return "" if _TRANSIENT.search(previous.casefold()) or _ABSENT.search(previous.casefold()) else previous


def _classify(text, *, explicit=False):
    visible, absent = set(), set()
    for clause in _clauses(text):
        roles = {key for key, tokens in _TOKENS.items() if tokens.search(clause)}
        if _ABSENT.search(clause):
            absent.update(roles)
        elif roles:
            visible.update(roles)
        elif explicit:
            # The script's cast.props is authoritative even for a new fantasy object.
            visible.add("equipment")
    return visible, absent - visible


def _different_accessory(profile, evidence):
    """Avoid using a known circlet board for an unrelated hat in another scene."""
    def terms(text):
        return {term.group().removeprefix("vòng ") for phrase in _clauses(text)
                if not _ABSENT.search(phrase) for term in _TOKENS["equipment"].finditer(phrase)
                if term.group() not in {"đạo cụ", "phụ kiện"}}

    known, visible = terms(profile.get("equipment", "")), terms(evidence)
    return bool(known and visible and known.isdisjoint(visible))


def detected_boards(scene, profiles, *, require_image=True):
    """Never scan dialogue, narration, adjacent frames or profile lore for presence."""
    cast = {person["character_id"]: person for person in scene["cast"]}
    matches = {}
    shown, hidden = _classify(scene["shot"])
    for key, person in cast.items():
        profile = profiles.get(key, {})
        look = scene.get("occasion", {}).get("looks", {}).get(person.get("form"), {})
        owned = set(profile.get("boards", {})).intersection(PROP_BOARDS) if require_image else set(PROP_BOARDS)
        visible, omitted = _classify(person.get("props", ""), explicit=True)
        visible.update(_classify(person.get("outfit", ""))[0])
        if "equipment" in owned:
            own = person.get("props", "") + ". " + person.get("outfit", "")
            # An explicitly selected accessory sheet still takes priority in board_references.
            # A suggestion alone must not cause a new attachment.
            accent = "" if scene.get("character_art", {}).get(person.get("form"), {}).get("parts") else look.get("accent", "")
            if (accent and look.get("source") in ("author", "approved", "script")
                    and _TOKENS["equipment"].search(accent.casefold())
                    and not _different_accessory(profile, accent)):
                if look["status"] == "visible":
                    visible.add("equipment")
                    own += ". " + accent
                elif look["status"] in ("absent", "offscreen"):
                    owned.discard("equipment")
            if _different_accessory(profile, own if "equipment" in visible else scene["shot"]):
                owned.discard("equipment")
        # A hidden detail must not suppress a second visible detail on the same board.
        art = scene.get("character_art", {}).get(person.get("form"), {})
        for board in PROP_BOARDS:
            parts = [p for p in art.get("parts", []) if _TOKENS[board].search(p["name"].casefold())]
            if not parts:
                continue
            active = [p for p in parts if p["state"] in ("required", "default")
                      and p["origin"] in ("script", "author", "approved", "book")]
            if active and (board != "equipment" or any(not _different_accessory(profile, p["name"]) for p in active)):
                if not require_image or profile.get("boards", {}).get(board):
                    owned.add(board)
                    visible.add(board)
                    omitted.discard(board)
            elif not any(p["state"] == "contextual" for p in parts):
                owned.discard(board)
        matches[key] = (owned - hidden - omitted, visible)
    result = []
    for board in PROP_BOARDS:
        candidates = [key for key, (owned, _) in matches.items() if board in owned]
        attached = [key for key in candidates if board in matches[key][1]]
        if not any(board in visible for _, visible in matches.values()) and board in shown:
            # A shot-only clue must have an unambiguous owner. Otherwise the
            # editor can pick the right board explicitly in the storyboard.
            if len(candidates) == 1:
                attached = candidates
            else:
                owners = [key for key in candidates if any(
                    re.search(r"(?<!\w)" + re.escape(cast[key]["name"].casefold()) + r"(?!\w)", phrase)
                    and _TOKENS[board].search(phrase) for phrase in _clauses(scene["shot"]))]
                if len(owners) == 1:
                    attached = owners
        result.extend(prop_board_id(key, board) for key in attached)
    return result


def board_references(scene, profiles):
    if not scene.get("design_active"):
        return []
    selected = scene.get("equipment_boards")
    if selected is None:
        selected = detected_boards(scene, profiles)
    include_scale = len(scene["cast"]) > 1 or scene.get("panel_role") == "wide"
    refs = []
    for key in dict.fromkeys(person["character_id"] for person in scene["cast"]):
        profile = profiles.get(key, {})
        boards = profile.get("boards", {})
        for board in (*PROP_BOARDS, "scale"):
            if board == "scale":
                if not include_scale or not boards.get(board):
                    continue
                include_scale = False
            elif prop_board_id(key, board) not in selected:
                continue
            refs.append({"name": profile["name"] + " · " + BOARDS[board], "character_id": key,
                         "file": boards.get(board, ""), "version": profile["version"], "role": board})
    return refs


def unique_references(references):
    """Number actual attachments once, including sheets shared across roles."""
    refs, seen = [], {}
    for ref in references:
        file = ref["file"]
        if file and file in seen:
            seen[file]["name"] += " · " + ref["name"]
        else:
            refs.append(dict(ref))
            seen[file] = refs[-1]
    return refs


def design_cues(scene, profiles):
    """Only bring the relevant design facts into a shot, never future plot notes."""
    cues = []
    selected = scene.get("equipment_boards")
    if selected is None:
        selected = detected_boards(scene, profiles, require_image=False)
    for person in scene["cast"]:
        key = person["character_id"]
        profile = profiles.get(key)
        if not profile:
            continue
        if person.get("sample"):
            # The period-specific sheet controls anatomy, costume and scale in this frame.
            continue
        facts = [profile[field] for field in ("silhouette", "scale") if profile.get(field)]
        applicable = {role for role in PROP_BOARDS if prop_board_id(key, role) in selected}
        for fact in re.split(r"(?<=[.!?])\s+", profile.get("equipment", "")):
            mentioned, excluded = _classify(fact)
            if mentioned and mentioned <= applicable and not excluded:
                facts.append(fact)
        if facts:
            cues.append(profile["name"] + " · " + " ".join(facts))
    return cues
