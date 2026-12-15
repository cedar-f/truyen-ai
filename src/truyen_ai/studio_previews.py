"""Saved batch previews. Only complete chapter artifacts can advance the flow."""
from .store import StoryError, digest, json_text, read_json, retry_sharing_violation, write_json

PREVIEW_STEPS = ("read", "write", "review", "art")


def preview_path(run, action):
    return run.path / "studio" / "previews" / (action + ".json")


def load_preview(run, action, source_revision, script_revision):
    path = preview_path(run, action)
    try:
        state = read_json(path)
    except FileNotFoundError:
        return None
    if state["sourceRevision"] != source_revision or state["scriptRevision"] != ("" if action == "read" else script_revision):
        return None
    return state


def batch_previews(run, source_revision, script_revision):
    result = {}
    for action in PREVIEW_STEPS:
        state = load_preview(run, action, source_revision, script_revision)
        if state:
            visible = {key: state[key] for key in ("sections", "total", "job")}
            result[action] = {**visible, "revision": digest(json_text(state))}
    return result


def continuity_signature(part):
    scenes = [{**scene, "lines": [{key: value for key, value in line.items() if key not in {"pause_ms", "emotion"}}
                                 for line in scene["lines"]]} for scene in part["scenes"]]
    return digest(json_text(scenes))


class BatchPreview:
    def __init__(self, run, action, script_revision, job):
        self.path = preview_path(run, action)
        self.job, self.action = job, action
        source = digest(run.source())
        existing = load_preview(run, action, source, script_revision)
        self.state = {
            "sourceRevision": source, "scriptRevision": "" if action == "read" else script_revision,
            "job": job.id, "sections": [], "total": 0,
            "edits": (existing or {}).get("edits", {}) if action == "write" else {},
        }

    def append(self, part, total):
        self.state["sections"].append(part)
        if self.action == "read":
            self.state["sections"].sort(key=lambda section: int(section["segment_id"][1:]))
        self.state["total"] = total
        write_json(self.path, self.state)
        self.job.progress(self.action, part["segment_id"], len(self.state["sections"]), total, saved=True)
        self.job.checkpoint(between_sections=self.action == "write")

    def complete(self):
        retry_sharing_violation(lambda: self.path.unlink(missing_ok=True))
        self.job.result_saved()


def edit_writing_preview(run, value, revision, script_revision):
    state = load_preview(run, "write", digest(run.source()), script_revision)
    if not state or digest(json_text(state)) != revision:
        raise StoryError("Bản xem kịch bản đã đổi. Nạp lại trước khi lưu.")
    run.validate_script(value, partial=True)
    terms = run.script_terms()
    for section in value["sections"]:
        terms.apply(section["scenes"])
    sections = value["sections"]
    prior = state["sections"]
    if len(sections) != len(prior):
        raise StoryError("Giữ các đoạn hiện có khi lưu bản xem trước.")
    changed = [i for i, part in enumerate(sections) if part != prior[i]]
    if not changed:
        return False
    for i in changed:
        tag = sections[i]["segment_id"]
        original = state["edits"].get(tag, {}).get("original") or continuity_signature(prior[i])
        state["edits"][tag] = {"scenes": sections[i]["scenes"], "original": original,
                               "continuityChanged": continuity_signature(sections[i]) != original}
    # Later sections will be replayed from the cache if their input still matches.
    state["sections"] = sections[:changed[0] + 1]
    write_json(preview_path(run, "write"), state)
    return True
