"""Read the existing chapter artifacts and compute runnable flow steps."""
from copy import copy
from functools import cache
from pathlib import Path
from urllib.parse import quote

from . import scene_art
from .media import load_audio, match_audio, render_output_id, render_scene_labels
from .store import StoryError, digest, json_text, read_json
from .studio_flow import AI_ACTIONS, IMAGE_ACTIONS, IMAGE_CREATES, IMAGE_GATES, default_flow, ordered, step_inputs, writer_key
from .video_trash import hidden_videos
from .voices import LOCAL_ORIGINS, chosen_voice, settings as voice_settings
from .workflow import ChapterRun
from .visual_locks import director_locked


def load(path: Path, default=None):
    try:
        return read_json(path)
    except FileNotFoundError:
        return default


def media_url(relative: str) -> str:
    return "/media/" + quote(relative, safe="/") if relative else ""


def studio_dir(run) -> Path:
    return run.path / "studio"


class ChapterView(ChapterRun):
    """One read-only plan per HTTP response. Never share these caches with a job or another request."""
    def __init__(self, store, story_id, number):
        local = copy(store)
        local.asset = cache(store.asset)
        super().__init__(local, story_id, number)
        self._statuses = {}
        self._requests = {}
        self._prompts = {}
        self._basis = {}

    def job_status(self, plan, job):
        key = job["id"]
        if key not in self._statuses:
            self._statuses[key] = super().job_status(plan, job)
        return self._statuses[key]

    def image_prompt(self, plan, job):
        key = job["id"]
        if key not in self._prompts:
            self._prompts[key] = super().image_prompt(plan, job)
        return self._prompts[key]

    def shot_basis(self, plan, job):
        key = job["id"]
        if key not in self._basis:
            self._basis[key] = super().shot_basis(plan, job)
        return self._basis[key]

    def image_request(self, plan, job, *, with_previous=True, for_review=False):
        # Preserve the original audit input of a migrated still even when future draws use a new layout.
        key = (job["id"], with_previous, for_review and job["kind"] in {"reference","shot"})
        if key not in self._requests:
            self._requests[key] = super().image_request(plan, job, with_previous=with_previous, for_review=for_review)
        return self._requests[key]


class ChapterState:
    def __init__(self, run):
        self.run = run
        self.folder = studio_dir(run)
        self.records = load(self.folder / "steps.json", {})
        self.step_runs = load(self.folder / "step-runs.json", {})
        self.script = load(run.path / "script.json")
        self.script_hash = digest(json_text(self.script)) if self.script else ""
        self.review = load(run.path / "review.json", {})
        self.approval = load(run.path / "approved.json", {})
        self.review_ok = bool(self.script_hash and self.review.get("script_hash") == self.script_hash
                              and [part.get("segment_id") for part in self.review.get("sections", [])]
                              == [part["segment_id"] for part in self.script["sections"]])
        self.review_revision = digest(json_text(self.review)) if self.review_ok else ""
        self.review_issues = [issue for part in self.review["sections"] for issue in part["issues"]] if self.review_ok else []
        matches = self.script_hash and self.approval.get("script_hash") == self.script_hash
        self.manual_approval = bool(matches and self.approval.get("approval_method") == "manual")
        self.script_ok = self.manual_approval or bool(
            matches and self.review_ok and self.approval.get("review") == self.review.get("sections")
        )
        saved_plan = load(run.path / "image-jobs.json")
        self.plan = saved_plan if (
            self.script_ok and saved_plan and saved_plan["script_hash"] == self.script_hash
            and run.style_matches(saved_plan) and run.plan_style(saved_plan) == run.story["style"]
        ) else None
        self.images = self.image_jobs()
        self.references_ok = bool(self.plan) and not run.missing_references(self.plan)
        self.backgrounds_ok = bool(self.plan) and all(
            job["status"] == "Đã duyệt" for job in self.images if job["kind"] == "background"
        )
        shots = [job for job in self.images if job["kind"] == "shot"]
        self.shots_ok = bool(shots) and all(job["status"] == "Đã duyệt" for job in shots)
        self.images_ok = self.references_ok and self.backgrounds_ok and self.shots_ok
        self.audio = load_audio(run)
        self.lines = self.audio_rows()
        self.voices = voice_settings(run.store, run.story_id)
        self.audio_ok = bool(self.lines) and all(line["audio"] for line in self.lines)
        self.local_audio_ok = self.audio_ok and all(self.voice_matches(line) for line in self.lines)
        self.published = load(run.path / "published.json")
        self.draft = load(self.folder / "candidate.json")
        self.video_trash = hidden_videos(run.store, run.story_id)
        self.draft_ok = self.valid_video(self.draft) and (
            f"{run.number}:{Path(self.draft['video']).parent.name}" not in self.video_trash
        )
        self.published_ok = self.valid_video(self.published)
        if self.draft_ok and self.published_ok:
            self.published_ok = self.draft == self.published
        self.candidate_revision = digest(json_text(self.draft)) if self.draft_ok else ""
        self.reading = load(run.path / "reading.json")

    def valid_video(self, current: dict | None) -> bool:
        return bool(
            self.images_ok and self.audio_ok and current
            and current["plan_hash"] == self.run.image_plan_hash(self.plan)
            and current["audio_hash"] == digest(json_text(self.audio))
            and self.run.store.asset(current["video"]).is_file()
            and current["handoff"] == self.run.handoff(self.plan, self.approval)
        )

    def render_matches_settings(self, config: dict) -> bool:
        current = self.draft if self.draft_ok else self.published if self.published_ok else None
        if not current:
            return False
        from .reader import project
        labels, _ = render_scene_labels(project(self.plan), hide_scene_labels=config.get("sceneLabels") != "show")
        output_id = render_output_id(current["plan_hash"], current["audio_hash"], labels,
                                     config.get("resolution", "720p"), config.get("comicLayout", "comic"),
                                     config.get("motionEffects", "auto"))
        return Path(current["video"]).parent.name == output_id

    def image_jobs(self) -> list[dict]:
        if not self.plan:
            return []
        rows = []
        extra_jobs = self.plan.get("extra_reference_jobs", {})
        for job in self.run.image_jobs(self.plan):
            request = self.run.image_request(self.plan, job)
            repair = job.get("image_repair")
            rows.append({
                **job, "prompt": self.run.image_prompt(self.plan, job),
                "extraReference": job["id"] in extra_jobs, "status": self.run.job_status(self.plan, job),
                "image": media_url(job["file"]),
                "directorLocked": director_locked(job),
                "framePolicy":request.get("framePolicy"),
                "detailedPrompt": request["prompt"], "imageRevision": request["revision"],
                **({"compiler": request["compiler"]} if "compiler" in request else {}),
                "keep": request["keep"], "change": request["change"],
                "referenceImages": [{**ref, "image": media_url(ref["file"])}
                                    for ref in request["references"] if ref["file"] and self.run.store.asset(ref["file"]).is_file()],
                **({"repairBefore": media_url(repair["before"])}
                   if repair and self.run.store.asset(repair["before"]).is_file() else {}),
                **({"image_repair": {key: value for key, value in repair.items() if key != "guard"},
                    "repairRejected": media_url(repair.get("rejected", ""))} if repair else {}),
            })
        return rows

    def scene_groups(self) -> list[dict]:
        if not self.plan:
            return []
        groups = self.plan.get("scene_groups", {})
        openings = {g["shots"][0]:g for g in groups.values() if g.get("shots")}
        return [{**group, "revision": scene_art.group_revision(self.plan, group)}
                for scene in self.plan["scenes"] if (group := openings.get(scene["scene_id"]))]

    def audio_rows(self) -> list[dict]:
        if not self.script_ok:
            return []
        rows = []
        lines = (line for scene in self.run.scenes(self.approval) for line in scene["lines"])
        for line in lines:
            clip = match_audio(self.run, self.audio, line)
            rows.append({
                **line, "audio": media_url(self.run.store.relative(clip)) if clip else "",
                "origin": self.audio.get(line["id"], {}).get("origin", ""),
            })
        return rows

    def voice_matches(self, line: dict) -> bool:
        origin = line["origin"]
        voice = chosen_voice(self.voices, line["speaker"])
        return not origin.startswith(LOCAL_ORIGINS) or origin.split(":", 1)[1] == voice

    def versions(self, *, trashed=False) -> list[dict]:
        files = sorted(self.run.path.glob("renders/*/chuong.mp4"), key=lambda item: item.stat().st_mtime, reverse=True)
        first = next((job["image"] for job in self.images if job["kind"] == "shot" and job["image"]), "")
        if not first:
            existing_plan = load(self.run.path / "image-jobs.json", {})
            first = next((media_url(job["file"]) for job in existing_plan.get("jobs", [])
                          if job["kind"] == "shot" and job["file"]), "")
        approved_file = (self.published or {}).get("video")
        candidate_file = self.draft["video"] if self.draft_ok and not self.published_ok else None
        rows = []
        for file in files:
            deleted_at = self.video_trash.get(f"{self.run.number}:{file.parent.name}")
            if bool(deleted_at) != trashed:
                continue
            relative = self.run.store.relative(file)
            subtitle = file.with_suffix(".srt")
            rows.append({
                "id": file.parent.name, "video": media_url(relative),
                "subtitles": media_url(self.run.store.relative(subtitle)) if subtitle.is_file() else "",
                "poster": first, "date": file.stat().st_mtime,
                "state": "preview" if relative == candidate_file else "published" if relative == approved_file else "history",
                **({"deletedAt": deleted_at} if trashed else {}),
            })
        return rows

    def _condition(self, node: dict, chapter_done: bool) -> tuple[bool, str, str]:
        action, config = node["action"], node["settings"]
        if action == "render":
            return self.render_matches_settings(config), "", ""
        for kind, create in IMAGE_CREATES.items():
            if action == create:
                missing = set(self.run.missing_references(self.plan)) if self.plan and kind == "reference" else set()
                ready = self.plan and all(row["status"] in {"Chờ duyệt", "Đã duyệt"} for row in self.images
                                          if row["kind"] == kind and (kind != "reference" or row["id"] in missing))
                return bool(ready), "", ""
        voice_ready = self.audio_ok if config.get("voiceMode") == "manual" else self.local_audio_ok
        checks = {
            "project": (True, "", ""),
            "chapter": (chapter_done, "", ""),
            "handoff": (self.script_ok, "Duyệt kịch bản để bàn giao nội dung.", ""),
            "read": (bool(self.reading or self.script), "", ""),
            "write": (bool(self.script), "", ""),
            "review": (self.review_ok, "", ""),
            "approve-script": (self.script_ok, "Chờ bạn duyệt kịch bản.", "waiting"),
            "art": (bool(self.plan), "", ""),
            "approve-characters": (self.references_ok, "Chốt các mẫu nhân vật đang chờ duyệt.", "waiting"),
            "approve-sets": (self.backgrounds_ok, "Tạo hoặc nhập ảnh chuẩn cho các bối cảnh mới rồi duyệt.", "waiting"),
            "gemini": (self.images_ok, "Tạo hoặc nhập ảnh rồi duyệt từng khung truyện.", "waiting"),
            "voice": (voice_ready, "Chờ nhập các lượt lời." if config.get("voiceMode") == "manual" else "",
                      "waiting" if config.get("voiceMode") == "manual" else ""),
            "approve-video": (self.published_ok, "Chờ bạn duyệt video và bàn giao.", "waiting"),
            "manual": (True, "Chờ bạn xác nhận bước này.", "waiting"),
            "ai": (True, "", ""),
        }
        return checks[action]

    def nodes(self, scope: str, flow: dict, defaults: dict, *, chapter_done: bool = False,
              manual_review: bool = False) -> list[dict]:
        rows = self._nodes(scope, flow, defaults, chapter_done, manual_review=manual_review)
        if scope == "2" and not self.reading:
            reading_done = any(row["action"] == "read" and row["status"] == "done" for row in rows)
            needs_writing = any(row["action"] == "write" and row["status"] != "done" for row in rows)
            if reading_done and needs_writing:
                return self._nodes(scope, flow, defaults, chapter_done, reuse_legacy_reading=False,
                                   manual_review=manual_review)
        return rows

    def _nodes(self, scope, flow, defaults, chapter_done, *, reuse_legacy_reading=True, manual_review=False):
        standard = {n["id"]: n for n in default_flow(scope)["nodes"]}
        rows, legacy_revisions = {}, {}
        for node in ordered(flow["nodes"]):
            tag, action = node["id"], node["action"]
            record = self.records.get(f"{scope}:{tag}", {})
            dependencies = [rows[dep] for dep in node["after"]]
            inputs = step_inputs(node)
            # The plan checks images separately; inserting new review gates leaves old output revisions usable.
            input_ids = set()
            pending = list(node["after"])
            if action in IMAGE_GATES.values():
                while pending:
                    dep = rows[pending.pop()]
                    inherited = dep["action"] in IMAGE_CREATES.values() or (
                        action == IMAGE_GATES["shot"] and dep["action"] in IMAGE_GATES.values()
                    )
                    if inherited:
                        pending.extend(dep["after"])
                    else:
                        input_ids.add(dep["id"])
            else:
                input_ids.update(pending)
            mark = digest(json_text({
                "inputs": inputs, "after": sorted((ref, rows[ref]["revision"]) for ref in input_ids),
            }))[:16]
            legacy_node = {key: value for key, value in node.items() if key != "note"}
            legacy_mark = digest(json_text({
                "node": legacy_node, "after": [legacy_revisions[dep] for dep in node["after"]],
                "defaults": defaults if action in AI_ACTIONS and
                (action != "art" or node["settings"].get("artMode") == "codex") else {},
            }))[:16]
            record_matches = record.get("mark") == mark or (
                record.get("format") != 2 and record.get("mark") == legacy_mark
            )
            ready, message, hold = self._condition(node, chapter_done)
            if action == "read" and not reuse_legacy_reading:
                ready = False
            tracked = action in AI_ACTIONS | {"manual"}
            template = standard.get(tag)
            same_as_default = (template is not None and inputs == step_inputs(template)
                               and set(node["after"]) == set(template["after"]))
            ancestor_ran = any(row["changed"] for row in dependencies)
            edit = self.records.get("manual-script", {})
            legacy_edit = (
                action == "write" and ready and edit.get("script") == self.script_hash
                and edit.get("writer") == digest(json_text([legacy_node, defaults]))
            )
            edited_script = legacy_edit or (
                action == "write" and ready and edit.get("script") == self.script_hash
                and edit.get("writer") == writer_key(node)
            )
            if tracked and not edited_script:
                if record or action in {"manual", "ai"}:
                    ready = ready and record_matches
                else:
                    ready = ready and same_as_default and not ancestor_ran
            skipped = bool(action == "review" and self.script and not ready and (self.manual_approval or manual_review))
            dependency = next((row for row in dependencies if row["status"] != "done"), None)
            if dependency:
                status = "blocked"
                message = "Cần hoàn tất " + dependency["title"] + "."
            elif ready or skipped:
                status = "done"
            else:
                prerequisite = self.prerequisite(action, manual_review=manual_review)
                status = "blocked" if prerequisite else hold or "ready"
                message = prerequisite or message
            skipped = skipped and status == "done"
            seen_record = record_matches and not (edited_script or skipped)
            output = self.script_hash if edited_script else record.get("job") if seen_record else None
            old_output = self.script_hash if legacy_edit else record.get("job") if record.get("mark") == legacy_mark else None
            legacy_revisions[tag] = digest(json_text([legacy_mark, old_output]))[:16]
            last_run = self.step_runs.get(f"{scope}:{tag}") or ({
                "state": "done", "ended": record.get("time"), "models": [record["model"]] if record.get("model") else [],
                "usage": record.get("usage", {}), "job": record.get("job"),
            } if record else None)
            if skipped and self.manual_approval:
                last_run = {"state": "skipped", "ended": self.approval["approved_at"],
                            "message": "Đã bỏ qua kiểm định AI khi duyệt thủ công."}
            rows[tag] = {
                **node, "status": status, "skipped": skipped, "message": message if status != "done" else "",
                "mark": mark, "changed": edited_script or bool(record) or ancestor_ran,
                "revision": digest(json_text([mark, output]))[:16],
                "record": record if seen_record else {},
                "lastRun": last_run,
            }
        return list(rows.values())

    def prerequisite(self, action: str, *, manual_review: bool = False) -> str:
        if action in IMAGE_ACTIONS and not self.plan:
            return "Chuẩn bị công việc tạo hình trước."
        requirements = {
            "write": (bool(self.reading), "Chạy Đọc hiểu trước khi viết."),
            "review": (bool(self.script), "Cần có kịch bản để kiểm định."),
            "approve-script": (self.review_ok or self.manual_approval or (manual_review and bool(self.script)),
                               "Cần kiểm định lại kịch bản."),
            "art": (self.script_ok, "Cần duyệt kịch bản trước khi chuẩn bị hình."),
            "voice": (self.script_ok, "Cần duyệt kịch bản trước khi tạo giọng."),
            "render": (self.images_ok and self.audio_ok, "Cần duyệt ảnh và bổ sung tiếng trước khi dựng video."),
            "approve-video": (self.draft_ok or self.published_ok, "Cần dựng video với ảnh và tiếng hiện tại."),
            "handoff": (self.script_ok, "Cần duyệt kịch bản ở Flow 2 để bàn giao nội dung."),
        }
        valid, message = requirements.get(action, (True, ""))
        return "" if valid else message

    def assert_prerequisites(self, action: str) -> None:
        if message := self.prerequisite(action):
            raise StoryError(message)
