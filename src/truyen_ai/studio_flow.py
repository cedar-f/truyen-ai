"""Flow definitions stored per story and verified before they can run."""
from __future__ import annotations

import re
from copy import deepcopy
from pathlib import Path

from .model_suggestions import QA_MODEL, QA_EFFORT
from .store import StoryError, digest, json_text, read_json, write_json

ACTIONS = {
    "project": ("Hồ sơ bộ truyện", "Quản lý ảnh mẫu, bối cảnh dùng lại, phong cách và giọng của bộ.", "project"),
    "chapter": ("Chạy Flow 2", "Điều phối kịch bản và bàn giao nội dung theo khoảng chương.", "project"),
    "handoff": ("Bàn giao chương", "Dữ kiện được công bố sau khi duyệt nội dung. Bản dựng được lưu riêng theo chương.", "project"),
    "read": ("Đọc hiểu", "Chia đoạn và xác định sự kiện, người nói và chi tiết cần đối chiếu.", "ai"),
    "write": ("Biên kịch", "Viết lời kể, thoại và lời bình theo từng cảnh.", "ai"),
    "review": ("Kiểm định", "So kịch bản với nguồn và hồ sơ nối mạch.", "ai"),
    "approve-script": ("Duyệt kịch bản", "Bạn xem ghi chú và chốt lời trước khi dựng hình.", "gate"),
    "art": ("Chuẩn bị tạo hình", "Lấy ảnh mẫu theo vai và chuẩn bị prompt cho từng cảnh.", "image"),
    "create-characters": ("Tạo mẫu nhân vật", "Tạo ảnh cho các nhận diện còn thiếu.", "image"),
    "create-sets": ("Tạo bối cảnh", "Tạo nền và góc nhìn cần dùng trong storyboard.", "image"),
    "create-shots": ("Tạo khung truyện", "Dựng từng khung có đủ tham chiếu đã duyệt.", "image"),
    "approve-characters": ("Duyệt mẫu nhân vật", "Tạo, kiểm ảnh và chốt nhận diện cho các khung truyện.", "gate"),
    "approve-sets": ("Dựng bối cảnh", "Tạo, kiểm ảnh và chốt nền cùng biến thể của cụm cảnh.", "gate"),
    "gemini": ("Duyệt khung truyện", "Tạo hoặc nhập từng khung, kiểm tra nối cảnh và duyệt ảnh.", "gate"),
    "voice": ("Giọng đọc", "Chọn giọng, nghe thử và tạo hoặc nhập âm thanh cho từng lượt lời.", "audio"),
    "render": ("Dựng video", "Ráp ảnh, giọng và phụ đề để xem thử.", "video"),
    "approve-video": ("Duyệt bản dựng", "Xem MP4 và chốt bản bàn giao cho chương sau.", "gate"),
    "ai": ("Bước Codex", "Mô tả công việc và kết quả bạn muốn nhận từ Codex.", "ai"),
    "manual": ("Duyệt thủ công", "Ghi rõ việc cần xem trước khi cho flow đi tiếp.", "gate"),
}
FLOW_ACTIONS = {
    "1": ("project", "chapter", "handoff", "ai", "manual"),
    "2": ("read", "write", "review", "approve-script", "art", "approve-characters", "approve-sets", "gemini",
          "voice", "render", "approve-video", "ai", "manual"),
}
AI_ACTIONS = {"read", "write", "review", "art", "ai"}
IMAGE_GATES = {"reference": "approve-characters", "background": "approve-sets", "shot": "gemini"}
IMAGE_CREATES = {"reference": "create-characters", "background": "create-sets", "shot": "create-shots"}
IMAGE_ACTIONS = set(IMAGE_GATES.values()) | set(IMAGE_CREATES.values())
FLOW_ACTIONS["2"] += tuple(IMAGE_CREATES.values())
GATES = {"approve-script", *IMAGE_GATES.values(), "approve-video", "manual"}
CONTENT_ACTIONS = {"read", "write", "review", "approve-script"}
MEDIA_DEPENDENCIES = {
    "approve-sets": ["art"],
    "gemini": ["approve-characters", "approve-sets"],
    "voice": ["approve-script"],
    "render": ["gemini", "voice"],
}
LEGACY_IMAGE_GATE = (
    "Gemini và duyệt ảnh", "Tạo hoặc nhập ảnh đúng mã. Duyệt mẫu trước khi duyệt cảnh có nhân vật đó.",
)
KEY = re.compile(r"[a-z0-9][a-z0-9-]{0,59}")
CHOICES = {
    "provider": {"codex", "gemini"},
    "artMode": {"local", "codex", "director", "offline"},
    "actionDensity": {"normal", "compact", "intense"},
    "researchMode": {"saved", "web"},
    "readWorkers": {"1", "2"},
    "voiceMode": {"local", "manual"},
    "sceneLabels": {"hide", "show"},
    "resolution": {"720p", "1080p"},
    "comicLayout": {"comic", "plain"},
    "motionEffects": {"auto", "off"},
}


def text(value, limit: int, label: str) -> str:
    if not isinstance(value, str) or len(value) > limit:
        raise StoryError(f"{label} phải là văn bản tối đa {limit} ký tự.")
    return value.strip()


def settings(value: dict) -> dict:
    if not isinstance(value, dict):
        raise StoryError("Cấu hình bước cần là một đối tượng.")
    result = {field: text(value.get(field, ""), 100, field) for field in (
        "model", "effort", "geminiModel", "auditModel", "auditEffort",
    )}
    if result["geminiModel"] and not re.fullmatch(r"gemini-[a-zA-Z0-9._-]+", result["geminiModel"]):
        raise StoryError("Chọn model Gemini trong danh sách Antigravity.")
    for field, choices in CHOICES.items():
        selected = value.get(field, "")
        if selected and selected not in choices:
            raise StoryError(f"Giá trị {field} chưa được hỗ trợ.")
        result[field] = selected or ""
    return {key: entry for key, entry in result.items() if entry}


def step_inputs(node: dict) -> dict:
    action = node["action"]
    inputs = {"action": action}
    if action in AI_ACTIONS or action == "manual":
        inputs["guidance"] = "\n".join(filter(None, (node["description"], node["prompt"])))
    options = {"art": ("artMode", "local"), "voice": ("voiceMode", "local"), "render": ("sceneLabels", "hide")}
    if action in options:
        key, fallback = options[action]
        inputs[key] = node["settings"].get(key, fallback)
    if action == "read" and node["settings"].get("provider") == "gemini":
        inputs["provider"] = "gemini"
    if action == "art" and node["settings"].get("researchMode"):
        inputs["researchMode"] = node["settings"]["researchMode"]
    if action == "art" and node["settings"].get("actionDensity"):
        inputs["actionDensity"] = node["settings"]["actionDensity"]
    if action == "render" and node["settings"].get("resolution") == "1080p":
        inputs["resolution"] = "1080p"
    if action == "render" and node["settings"].get("comicLayout") == "plain":
        inputs["comicLayout"] = "plain"
    if action == "render" and node["settings"].get("motionEffects") == "off":
        inputs["motionEffects"] = "off"
    return inputs


def writer_key(writer: dict) -> str:
    return digest(json_text(step_inputs(writer)))


def review_defaults(action: str, choices: dict) -> dict:
    """Use the review preset only if a step has no explicit reviewer."""
    if action in IMAGE_ACTIONS:
        model, effort = "auditModel", "auditEffort"
    elif action in {"review", "approve-script"}:
        model, effort = "model", "effort"
    else:
        return choices
    result = dict(choices)
    result.setdefault(model, QA_MODEL)
    if result[model] == QA_MODEL:
        result.setdefault(effort, QA_EFFORT)
    return result


def default_flow(scope: str) -> dict:
    actions = tuple(action for action in FLOW_ACTIONS[scope] if action not in {"ai", "manual", *IMAGE_CREATES.values()})
    return {"nodes": [
        {
            "id": key, "action": key, "title": ACTIONS[key][0], "description": ACTIONS[key][1],
            "prompt": "", "after": list(MEDIA_DEPENDENCIES[key]) if key in MEDIA_DEPENDENCIES
            else [actions[index - 1]] if index else [], "settings": review_defaults(key, {}),
        }
        for index, key in enumerate(actions)
    ]}


def content_nodes(document: dict, *, require_standard=True) -> set[str]:
    nodes = {node["id"]: node for node in document["nodes"]}
    if require_standard and not CONTENT_ACTIONS <= {node["action"] for node in nodes.values()}:
        raise StoryError("Flow 2 cần đủ bước đọc, viết, kiểm định và duyệt kịch bản để chạy theo cụm.")
    pending = [node["id"] for node in nodes.values() if node["action"] in CONTENT_ACTIONS]
    included = set()
    while pending:
        tag = pending.pop()
        if tag in included:
            continue
        node = nodes[tag]
        if node["action"] not in CONTENT_ACTIONS | {"ai", "manual"}:
            raise StoryError("Nội dung đang phụ thuộc vào bước sản xuất. Chỉnh lại phụ thuộc trong Flow 2.")
        included.add(tag)
        pending.extend(node["after"])
    return included


def cluster_phase_nodes(document: dict, phase: str) -> set[str]:
    content = content_nodes(document)
    if phase == "content":
        return content
    nodes = {node["id"]: node for node in document["nodes"] if node["id"] not in content}
    if phase == "production":
        return set(nodes)

    export, preparation = set(), set()
    for node in ordered(document["nodes"]):
        if node["id"] in nodes and (node["action"] in {"voice", "render", "approve-video"}
                                    or export.intersection(node["after"])):
            export.add(node["id"])
    pending = [node["id"] for node in nodes.values() if node["action"] == "art"]
    while pending:
        tag = pending.pop()
        if tag in nodes and tag not in preparation:
            preparation.add(tag)
            pending.extend(nodes[tag]["after"])
    return {
        "visual-prep": preparation - export,
        "images": set(nodes) - preparation - export,
        "export": export,
    }[phase]


def ordered(nodes: list[dict]) -> list[dict]:
    pending, result, seen = list(nodes), [], set()
    while pending:
        candidate = next((node for node in pending if set(node["after"]) <= seen), None)
        if candidate is None:
            raise StoryError("Các bước đang phụ thuộc vòng tròn hoặc trỏ tới một bước chưa có.")
        pending.remove(candidate)
        result.append(candidate)
        seen.add(candidate["id"])
    return result


def checked(scope: str, document: dict) -> dict:
    allowed = FLOW_ACTIONS.get(scope)
    nodes = document.get("nodes") if isinstance(document, dict) else None
    if not allowed or not isinstance(nodes, list) or not 1 <= len(nodes) <= 41:
        raise StoryError("Mỗi flow cần từ 1 đến 41 bước.")
    clean, ids, builtins = [], set(), set()
    for node in nodes:
        if not isinstance(node, dict):
            raise StoryError("Bước phải là một đối tượng.")
        tag, action = node.get("id"), node.get("action")
        if not isinstance(tag, str) or not KEY.fullmatch(tag) or tag in ids or action not in allowed:
            raise StoryError("Mã bước phải duy nhất và loại bước phải phù hợp với flow.")
        if action not in {"ai", "manual"} and action in builtins:
            raise StoryError(f"Chỉ dùng một bước {ACTIONS[action][0]} trong mỗi flow.")
        ids.add(tag)
        builtins.add(action)
        title = text(node.get("title", ""), 120, "Tên bước")
        deps = node.get("after", [])
        if not title or not isinstance(deps, list) or any(not isinstance(dep, str) for dep in deps):
            raise StoryError("Cần tên bước và danh sách bước phụ thuộc.")
        clean.append({
            "id": tag, "action": action, "title": title,
            "description": text(node.get("description", ""), 3000, "Mô tả"),
            "prompt": text(node.get("prompt", ""), 18000, "Prompt"),
            "after": list(dict.fromkeys(deps)),
            "settings": settings(node.get("settings", {})),
        })
        config = clean[-1]["settings"]
        if action == "read" and config.get("model", "").startswith("gemini-"):
            config.setdefault("geminiModel", config.pop("model"))
            config.setdefault("provider", "gemini")
            config.pop("effort", None)
        note = text(node.get("note", ""), 1000, "Ghi chú hiển thị")
        if note:
            clean[-1]["note"] = note
    ordered(clean)
    return {"nodes": clean}


def version(document: dict) -> str:
    return digest(json_text(document))[:16]


def prepend_image_gate(document: dict, action: str) -> dict | None:
    nodes = document["nodes"]
    if any(node["action"] == action for node in nodes):
        return
    gate = next((node for node in nodes if node["action"] == IMAGE_GATES["shot"]), None)
    if gate is None:
        return
    ids = {node["id"] for node in nodes}
    tag = action
    number = 2
    while tag in ids:
        tag = f"{action}-{number}"
        number += 1
    title, description, _ = ACTIONS[action]
    nodes.insert(nodes.index(gate), {
        "id": tag, "action": action, "title": title, "description": description,
        "prompt": "", "after": gate["after"], "settings": dict(gate["settings"]),
    })
    gate["after"] = [tag]
    return gate


def split_media_dependencies(document: dict) -> None:
    nodes = {node["action"]: node for node in document["nodes"] if node["action"] not in {"ai", "manual"}}
    for old_links, changed in (
        ({"approve-characters": "art", "approve-sets": "approve-characters", "gemini": "approve-sets"},
         ("approve-sets", "gemini")),
        ({"voice": "gemini", "render": "voice"}, ("voice", "render")),
    ):
        required = set(old_links) | set(old_links.values()) | {
            dep for action in changed for dep in MEDIA_DEPENDENCIES[action]
        }
        if required <= nodes.keys() and all(nodes[action]["after"] == [nodes[dep]["id"]]
                                             for action, dep in old_links.items()):
            for action in changed:
                nodes[action]["after"] = [nodes[dep]["id"] for dep in MEDIA_DEPENDENCIES[action]]
            try:
                ordered(document["nodes"])
            except StoryError:
                # An edited flow can have dependencies that make the older ordering intentional.
                for action in changed:
                    nodes[action]["after"] = [nodes[old_links[action]]["id"]]


def split_image_steps(document: dict) -> None:
    nodes = document["nodes"]
    by_action = {node["action"]: node for node in nodes}
    ids = {node["id"] for node in nodes}
    inserted = set()
    for kind, gate_action in IMAGE_GATES.items():
        gate = by_action.get(gate_action)
        action = IMAGE_CREATES[kind]
        if gate is None or action in by_action:
            continue
        tag = action
        number = 2
        while tag in ids:
            tag = f"{action}-{number}"
            number += 1
        ids.add(tag)
        inserted.add(kind)
        title, description, _ = ACTIONS[action]
        nodes.insert(nodes.index(gate), {
            "id": tag, "action": action, "title": title, "description": description,
            "prompt": gate["prompt"], "after": gate["after"], "settings": {},
        })
        gate["after"] = [tag]
        if gate["title"] == ACTIONS[gate_action][0] and gate_action == "approve-sets":
            gate["title"] = "Duyệt bối cảnh"
        if gate["description"] == ACTIONS[gate_action][1]:
            gate["description"] = {
                "reference": "Kiểm nhận diện, ngoại trang, tỷ lệ và đạo cụ trước khi dùng mẫu.",
                "background": "Kiểm vật mốc, ánh sáng và góc nhìn trước khi dùng nền.",
                "shot": "Kiểm hình, bố cục và tính liên tục với các khung cùng cảnh.",
            }[kind]
    # Put the two independently runnable creation steps before their review steps.
    sample, setting = (next((node for node in nodes if node["action"] == IMAGE_CREATES[kind]), None)
                       for kind in ("reference", "background"))
    review = by_action.get(IMAGE_GATES["reference"])
    if {"reference", "background"} <= inserted and sample["after"] == setting["after"]:
        nodes.remove(setting)
        nodes.insert(nodes.index(review), setting)


def prepare_image_flow(document: dict) -> None:
    split_image_steps(document)
    for node in document["nodes"]:
        node["settings"] = review_defaults(node["action"], node["settings"])


def load_flow(folder: Path, scope: str) -> dict:
    if scope not in FLOW_ACTIONS:
        raise StoryError("Chọn Flow 1 hoặc Flow 2.")
    path = folder / "studio" / f"flow-{scope}.json"
    if path.is_file():
        saved = read_json(path)
        document = checked(scope, saved)
        if scope == "2":
            saved_format = saved.get("format")
            if saved_format not in (2, 3, 4, 5):
                gate = prepend_image_gate(document, IMAGE_GATES["reference"])
                if gate:
                    for index, field in enumerate(("title", "description")):
                        if gate[field] == LEGACY_IMAGE_GATE[index]:
                            gate[field] = ACTIONS[gate["action"]][index]
            if saved_format not in (3, 4, 5):
                prepend_image_gate(document, IMAGE_GATES["background"])
            if saved_format not in (4, 5):
                split_media_dependencies(document)
    else:
        document = default_flow(scope)
    if scope == "2":
        prepare_image_flow(document)
    return {**document, "version": version(document)}


def save_flow(folder: Path, scope: str, value: dict) -> dict:
    document = checked(scope, value)
    if scope == "2":
        prepare_image_flow(document)
    revision = version(document)
    if value.get("version") != load_flow(folder, scope)["version"]:
        raise StoryError("Flow đã thay đổi trong cửa sổ khác. Nạp lại trước khi lưu.")
    saved = {**deepcopy(document), "version": revision}
    path = folder / "studio"
    stored = {**saved, "format": 5}
    write_json(path / "versions" / f"flow-{scope}-{revision}.json", stored)
    write_json(path / f"flow-{scope}.json", stored)
    return saved
