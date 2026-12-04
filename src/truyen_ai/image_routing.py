"""Select a Qwen model and bind attachment roles to the actual three input ports."""
from dataclasses import dataclass

FRAME_MODES = {"auto", "lock", "reframe"}
CONTROL_HINTS = {"NONE", "DEPTH", "OPENPOSE"}


@dataclass(frozen=True)
class Route:
    mode: str
    paths: list
    roles: list[str]
    deferred: str = ""


def select(paths, names, *, current=None, mask=False, direction=None, routing=None, repair_character=""):
    routing = routing or {}
    if not paths:
        return Route("NEW_2512", [], [])
    groups = {}
    for path in paths:
        role = "repair" if path == current else names.get(path, {}).get("role", "repair")
        groups.setdefault(role, []).append(path)
    backdrop = [*groups.get("event", []), *groups.get("background", []), *groups.get("base", [])]
    layout = groups.get("layout", [])
    characters = groups.get("character", [])
    reframe = routing.get("framing") == "reframe"
    complex_frame = bool(routing.get("layoutRequired") or routing.get("controlnetHint", "NONE") != "NONE"
                         or (direction or {}).get("render_tier") == "A")
    postponed = ""
    if current is not None:
        target = [path for path in characters if names[path].get("character_id") == repair_character]
        preferred = [current, *target, *characters, *backdrop, *layout]
    else:
        preferred = [*layout, *backdrop, *characters] if reframe else [*backdrop, *layout, *characters]
        if backdrop and layout and len(characters) >= 2:
            if complex_frame:
                postponed = names[characters[1]].get("character_id", "")
            else:
                preferred = [*backdrop, *characters, *layout]
    chosen = list(dict.fromkeys([*preferred, *paths]))[:3]
    roles = [
        "repair" if path == current else
        "target-character" if repair_character and names.get(path, {}).get("character_id") == repair_character else
        "background-angle" if reframe and path in backdrop else names.get(path, {}).get("role", "repair")
        for path in chosen
    ]
    if postponed and any(names.get(path, {}).get("character_id") == postponed for path in chosen):
        postponed = ""
    return Route("MASK_INPAINT" if mask else "EDIT_2511", chosen, roles, postponed)
