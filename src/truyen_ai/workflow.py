"""Chapter stages, agent handoffs and manual image jobs."""
from __future__ import annotations

import re
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from PIL import Image, UnidentifiedImageError

from . import action_direction, design_library, director, environment, prompt_compiler, scene_art, scene_design, style_reference, visual_locks, world_bible, location_bible, character_art, spatial
from . import editorial
from .agents import Codex
from .contracts import EMOTIONS, NARRATIVE_MODES, STORED_SCENE, array, issue_impact, needs_script_repair, validate
from .prompt_library import chapter_prompt, image_prompt_file, prompt as render_prompt
from .script_history import preserve_previous_review, record_review
from .store import Store, StoryError, character_key, digest, json_text, read_json, slug, write_bytes, write_json
from .visual_prompts import ScriptTerms, filter_positive, language_profile, series_negative

IMAGE_WAIT_STATES = {"Chờ khung trước", "Chờ mẫu", "Chờ bối cảnh", "Chờ chọn hồi tưởng", "Chờ vật mốc"}


def split_source(source: str, limit: int) -> list[str]:
    if limit < 120:
        raise StoryError("Mỗi đoạn cần giới hạn ít nhất 120 ký tự.")
    paragraphs = [part.strip() for part in re.split(r"\n[ \t]*\n+", source) if part.strip()]
    parts = []
    for paragraph in paragraphs:
        if len(paragraph) <= limit:
            parts.append(paragraph)
            continue
        sentences = re.split(r"(?<=[.!?…])\s+", paragraph)
        for sentence in sentences:
            while len(sentence) > limit:
                end = sentence.rfind(" ", 0, limit + 1)
                end = end if end > 0 else limit
                parts.append(sentence[:end])
                sentence = sentence[end:].lstrip()
            if sentence:
                parts.append(sentence)
    chunks = []
    current = ""
    for part in parts:
        combined = f"{current}\n\n{part}" if current else part
        if len(combined) > limit:
            chunks.append(current)
            current = part
        else:
            current = combined
    if current:
        chunks.append(current)
    if not chunks:
        raise StoryError("Văn bản chương rỗng.")
    return chunks


def adjacent_context(text: str, *, start: bool, budget: int = 240) -> str:
    sentences = re.split(r"(?<=[.!?…])\s+", text)
    ordered = sentences if start else list(reversed(sentences))
    selected = []
    for sentence in ordered:
        if len(" ".join([*selected, sentence])) > budget:
            break
        selected.append(sentence)
    if selected:
        return " ".join(selected if start else reversed(selected))
    if start:
        excerpt = text[:budget].rsplit(" ", 1)[0]
        return excerpt + "…"
    return "…" + text[-budget:].split(" ", 1)[-1]


def focused_continuity(reports, excerpt):
    words = set(design_library.search_text(excerpt).split())
    result = []
    for index, report in enumerate(reports):
        summary = {"chapter": report["chapter"]}
        for key in ("events", "open_threads", "revealed"):
            entries = report[key]
            ranked = sorted(entries, key=lambda row: len(words.intersection(
                word for word in design_library.search_text(row["text"]).split() if len(word) >= 3)), reverse=True)
            summary[key] = ranked[:3 if index == 0 else 2]
        result.append(summary)
    return result


def prompts_from_script(request: dict) -> dict:
    style = request["style"]
    shots = []
    for scene in request["scenes"]:
        mode = NARRATIVE_MODES.get(scene.get("narrative_mode"), "")
        details = [
            f"{person['name']}. " + " ".join(
                part for part in (person["outfit"], person["props"]) if part
            )
            for person in scene["cast"]
        ]
        details = "\n".join(filter(None, [
            style,
            f"Lớp kể {mode}." if mode else "",
            f"Bối cảnh {scene['location']}. {scene['shot']}",
            f"Nhịp góc máy gợi ý. {cue}" if (cue := scene_art.effective_camera_cue(scene)) else "",
            f"Biểu cảm theo diễn xuất trong thoại: {scene['acting']}." if scene.get("acting") else "",
            "Giữ nhận diện từ ảnh mẫu được đính kèm của từng nhân vật." if details else "",
            *details,
        ]))
        prompt = render_prompt("visual-shot-local", details=details, panel=scene_art.PANEL_COMPOSITION)
        shots.append({"scene_id": scene["scene_id"], "prompt": prompt})
    references = [
        {
            "character_id": person["character_id"],
            "prompt": render_prompt("visual-reference-local", name=person["name"], style=style),
        }
        for person in request["new_characters"]
    ]
    return {"shots": shots, "references": references}


class ChapterRun:
    def __init__(self, store: Store, story_id: str, number: int, *, runner=None, log=print):
        self.store, self.story_id, self.number = store, story_id, number
        self.story = store.story(story_id)
        self.chapter = store.chapter(story_id, number)
        self.path = store.chapter_dir(story_id, number)
        self.runner = runner or Codex(store.project, self.path / "jobs", log=log)

    def segment_payload(self, segments: list[str], index: int, *, handoff_sources=None) -> dict:
        excerpt = segments[index]
        continuity = self.store.continuity(self.story_id, self.number, excerpt, content_only=True)
        memory = world_bible.context(self, excerpt)
        from .world_source import parallel_passages
        parallels = parallel_passages(self, excerpt)
        if handoff_sources is not None:
            for record in continuity["sources"]:
                if record["revision"] not in handoff_sources:
                    self.store.archive_handoff(record)
                    handoff_sources[record["revision"]] = {
                        key: record[key] for key in ("chapter", "script_hash", "revision")
                    }
        return {
            "story": self.story["title"],
            "chapter": self.chapter["title"],
            "segment_id": f"d{index + 1:03d}",
            "source": excerpt,
            **({"source_comparison": parallels} if parallels else {}),
            "previous_context": adjacent_context(segments[index - 1], start=False) if index else "",
            "next_context": adjacent_context(segments[index + 1], start=True) if index + 1 < len(segments) else "",
            "continuity": focused_continuity(continuity["reports"], excerpt),
            "relevant_states": continuity["relevant_states"],
            **({"world_bible": memory} if memory else {}),
        }

    def source(self) -> str:
        return (self.path / "source.txt").read_text(encoding="utf-8-sig")

    def update_source(self, contents: str, expected_revision: str) -> bool:
        value = contents.replace("\r\n", "\n").replace("\r", "\n").strip().removeprefix("\ufeff").strip()
        if not value:
            raise StoryError("Văn bản chương cần có nội dung.")
        value += "\n"
        with self.store.lock(self.story_id):
            previous = self.source()
            revision = digest(previous)
            if expected_revision != revision:
                raise StoryError("Văn bản đã thay đổi trong cửa sổ khác. Tải lại trước khi lưu.")
            if value == previous:
                return False
            root = self.path / "versions"
            root.mkdir(exist_ok=True)
            archive = Path(tempfile.mkdtemp(prefix=f"source-{revision[:12]}-", dir=root))
            for name in ("source.txt", "segments.json", "image-jobs.json"):
                original = self.path / name
                if original.is_file():
                    write_bytes(archive / name, original.read_bytes())

            preserve_previous_review(self.path)
            # Keep the approved handoff and media for prior exports. Only reset the active draft.
            moved = []
            try:
                for name in (
                    "reading.json", "script.json", "review.json", "approved.json", "narrative-handoff.json", "audio.json",
                    "studio/steps.json", "studio/step-runs.json", "studio/candidate.json", "studio/flow-status.json",
                    "studio/previews/read.json", "studio/previews/write.json", "studio/previews/review.json", "studio/previews/art.json",
                ):
                    original = self.path / name
                    if original.is_file():
                        target = archive / name
                        target.parent.mkdir(parents=True, exist_ok=True)
                        original.replace(target)
                        moved.append((original, target))
                write_bytes(self.path / "source.txt", value.encode("utf-8"))
            except OSError:
                for original, target in reversed(moved):
                    target.replace(original)
                raise
            world_bible.invalidate(self)
            return True

    def segments(self) -> list[str]:
        file = self.path / "segments.json"
        if not file.exists():
            raise StoryError("Hãy chạy bước dựng kịch bản trước.")
        data = read_json(file)
        if digest(self.source()) != data["source_hash"]:
            raise StoryError("Văn bản nguồn đã đổi. Chạy lại Đọc hiểu hoặc Dựng kịch bản.")
        return data["segments"]

    def _chunk_source(self, limit: int, scene_limit: int) -> list[str]:
        if not 1 <= scene_limit <= 8:
            raise StoryError("Số cảnh mỗi đoạn phải nằm trong khoảng 1–8.")
        path = self.path / "segments.json"
        source = self.source()
        revision = digest(source)
        if path.is_file():
            previous = read_json(path)
            if previous["source_hash"] == revision:
                return previous["segments"]
            if (self.path / "script.json").exists() or (self.path / "approved.json").exists():
                raise StoryError("Văn bản nguồn đã đổi. Dùng Sửa văn bản chương trong Studio để tạo bản mới.")
            limit, scene_limit = previous["limit"], previous["scene_limit"]
        segments = split_source(source, limit)
        write_json(path, {"source_hash": revision, "segments": segments, "limit": limit, "scene_limit": scene_limit})
        return segments

    def _write_sections(self, segments: list[str], facts_by_segment: list | None = None, *,
                        on_section=None, edits=None, checkpoint=None, handoff_sources=None, outline=None) -> dict:
        terms = self.script_terms()
        default_limit = read_json(self.path / "segments.json")["scene_limit"]
        sections = []
        previous_scene = {}
        canonical = [ref["name"] for ref in self.store.references(self.story_id).values()]
        for index, _ in enumerate(segments):
            if checkpoint:
                checkpoint(between_sections=True)
            tag = f"d{index + 1:03d}"
            manual = (edits or {}).get(tag)
            guide = editorial.direction(outline, index) if outline else {}
            scene_limit = min(12, max(default_limit, len(guide["current"]["beats"]) + 2)) if guide else default_limit
            if manual is None:
                if guide:
                    guide.update(editorial.prior_visual(sections, segments[:index]))
                base = self.segment_payload(segments, index, handoff_sources=handoff_sources)
                if guide:
                    editorial.align_evidence(self, base, guide["decisions"])
                facts = self.runner.run("read", tag, base) if facts_by_segment is None else facts_by_segment[index]
                def check(value):
                    scenes = value["scenes"]
                    if not 1 <= len(scenes) <= scene_limit:
                        raise StoryError(f"{tag} có {len(scenes)} cảnh, cần từ 1 đến {scene_limit}.")
                    self.validate_scenes(scenes, tag)

                context = design_library.search_text(" ".join((base["source"], base["previous_context"],
                                                              base["next_context"], json_text(facts))))
                relevant_names = [name for name in canonical if f" {design_library.search_text(name)} " in f" {context} "]
                relevant_names.extend(person["name"] for person in previous_scene.get("cast", []))
                script = self.runner.run("write", tag, {
                    **base, "facts": facts, "previous_scene": previous_scene,
                    **({"chapter_direction": guide} if guide else {}),
                    "visual_direction": ("Trong shot, phân biệt hội thoại, nội tâm, khám phá, truy đuổi, "
                                         "giao tranh, cao trào và hậu quả. Khi có hành động, ghi chuyển biến "
                                         "nhìn thấy được, khu vực, thời điểm và dấu tích còn lại. Giữ tên "
                                         "địa danh nhất quán. Tránh khóa một góc máy cho cả chuỗi. "
                                         "Không đưa chỉ dẫn mỹ thuật vào lời đọc hay thêm tình tiết."),
                    "scene_limit": scene_limit, "existing_names": list(dict.fromkeys(relevant_names)),
                }, check=check)
                check(script)
                scenes = script["scenes"]
                if guide:
                    editorial.names(scenes, outline)
                    self.validate_scenes(scenes, tag)
            else:
                scenes = manual["scenes"]
            terms.apply(scenes)
            part = {"segment_id": tag, "scenes": scenes}
            sections.append(part)
            previous_scene = {
                key: scenes[-1][key] for key in ("title", "timeline", "location", "cast", "narrative_mode")
                if key in scenes[-1]
            }
            if guide:
                previous_scene["last_lines"] = [{"speaker": line["speaker"], "text": line["text"][:240]}
                                                for line in scenes[-1]["lines"][-2:]]
                previous_scene["last_shot"] = scenes[-1]["shot"][:350]
            if manual and manual["continuityChanged"]:
                previous_scene["edited_scenes"] = [
                    {"title": scene["title"], "shot": scene["shot"][:400],
                     "lines": [{"speaker": line["speaker"], "text": line["text"][:180]} for line in scene["lines"][-2:]]}
                    for scene in scenes[-8:]
                ]
            canonical = list(dict.fromkeys(canonical + [c["name"] for s in scenes for c in s["cast"]]))
            if on_section:
                on_section(part, len(segments))
        return {"sections": sections}

    def draft(self, limit: int = 1600, scene_limit: int = 4) -> dict:
        with self.store.lock(self.story_id):
            segments = self._chunk_source(limit, scene_limit)
            path = self.path / "script.json"
            if not path.exists():
                sources = {}
                script = self._write_sections(segments, handoff_sources=sources)
                self.save_script(script, locked=True, handoff_sources=list(sources.values()))
            return self._review()

    def read_source(self, limit: int = 1600, scene_limit: int = 4, *, on_section=None, workers=1, grouped=False) -> dict:
        with self.store.lock(self.story_id):
            segments = self._chunk_source(limit, scene_limit)
            sources = {}
            payloads = [self.segment_payload(segments, index, handoff_sources=sources) for index in range(len(segments))]

            def read(base):
                tag = base["segment_id"]
                return {"segment_id": tag, "facts": self.runner.run("read", tag, base)}

            sections = []

            def save(part):
                sections.append(part)
                if on_section:
                    on_section(part, len(segments))

            if grouped:
                for start in range(0, len(payloads), 8):
                    group = payloads[start:start + 8]
                    ids = [base["segment_id"] for base in group]

                    def check(value):
                        if [part["segment_id"] for part in value["sections"]] != ids:
                            raise StoryError("Gemini chưa trả đủ mã đoạn theo thứ tự nguồn.")

                    result = self.runner.run("read-batch", ids[0] + "-" + ids[-1], {"segments": group}, check=check)
                    for part in result["sections"]:
                        save(part)
            elif workers == 1 or len(payloads) < 2:
                for base in payloads:
                    save(read(base))
            else:
                with ThreadPoolExecutor(max_workers=min(workers, 2)) as executor:
                    futures = [executor.submit(read, base) for base in payloads]
                    try:
                        for pending in as_completed(futures):
                            save(pending.result())
                    finally:
                        for pending in futures:
                            pending.cancel()
            sections.sort(key=lambda part: int(part["segment_id"][1:]))
            record = {"segments_hash": digest(json_text(segments)), "sections": sections,
                      "handoff_sources": list(sources.values())}
            write_json(self.path / "reading.json", record)
            return record

    def write_script(self, *, on_section=None, edits=None, checkpoint=None, editor=None) -> dict:
        with self.store.lock(self.story_id):
            segments = self.segments()
            reading_path = self.path / "reading.json"
            if not reading_path.is_file():
                raise StoryError("Chạy Đọc hiểu trước khi viết kịch bản.")
            reading = read_json(reading_path)
            if (reading["segments_hash"] != digest(json_text(segments))
                    or len(reading["sections"]) != len(segments)):
                raise StoryError("Chạy lại Đọc hiểu để cập nhật phân đoạn.")
            inherited = reading.get("handoff_sources", [])
            if edits and (self.path / "script.json").is_file():
                inherited = [*inherited, *self.script_handoff_sources(digest(json_text(self.script())))]
            sources = {item["revision"]: item for item in inherited}
            outline = editorial.plan(self, editor, reading, segments) if editor else None
            value = self._write_sections(segments, [section["facts"] for section in reading["sections"]],
                                         on_section=on_section, edits=edits, checkpoint=checkpoint,
                                         handoff_sources=sources, outline=outline)
            if checkpoint:
                checkpoint(between_sections=True)
            if editor:
                value, notes = editorial.polish(self, editor, outline, segments, value, edits or {})
                if checkpoint:
                    checkpoint(between_sections=True)
                editorial.record(self, value, notes)
            self.save_script(value, locked=True, handoff_sources=list(sources.values()))
            return value

    def script_handoff_sources(self, revision: str) -> list[dict]:
        path = self.path / "versions" / "script-handoffs" / (revision + ".json")
        return read_json(path) if revision and path.is_file() else []

    def script_terms(self):
        return ScriptTerms(language_profile(self.store.story_dir(self.story_id)))

    def save_script(self, value: dict, *, locked: bool = False, expected_revision: str | None = None,
                    handoff_sources=None) -> bool:
        if not locked:
            with self.store.lock(self.story_id):
                return self.save_script(value, locked=True, expected_revision=expected_revision,
                                        handoff_sources=handoff_sources)
        path = self.path / "script.json"
        previous = read_json(path) if path.is_file() else None
        checksum = digest(json_text(previous)) if previous is not None else ""
        if expected_revision is not None and expected_revision != checksum:
            raise StoryError("Kịch bản đã thay đổi. Nạp lại bản hiện tại trước khi lưu.")
        self.validate_script(value)
        terms = self.script_terms()
        for section in value["sections"]:
            terms.apply(section["scenes"])
        if handoff_sources is None:
            handoff_sources = self.script_handoff_sources(checksum)
        sources_path = self.path / "versions" / "script-handoffs" / (digest(json_text(value)) + ".json")
        if handoff_sources or sources_path.is_file():
            write_json(sources_path, handoff_sources)
        if previous == value:
            return False
        if previous is not None:
            write_json(self.path / "versions" / f"script-{checksum[:12]}.json", previous)
        write_json(path, value)
        return True

    def script(self) -> dict:
        path = self.path / "script.json"
        if not path.is_file():
            raise StoryError("Chưa có bản kịch bản.")
        record = read_json(path)
        self.validate_script(record)
        return record

    def validate_script(self, record: dict, *, partial=False) -> None:
        if not isinstance(record, dict) or not isinstance(record.get("sections"), list):
            raise StoryError("script.json cần mảng sections.")
        expected = [f"d{i + 1:03d}" for i in range(len(self.segments()))]
        if partial:
            expected = expected[:len(record["sections"])]
        if (any(not isinstance(row, dict) for row in record["sections"])
                or [row.get("segment_id") for row in record["sections"]] != expected):
            raise StoryError("Mã đoạn trong script.json cần khớp và giữ thứ tự của segments.json.")
        for row in record["sections"]:
            self.validate_scenes(row.get("scenes"), row["segment_id"])

    @staticmethod
    def validate_scenes(scenes, segment_id):
        validate(scenes, array(STORED_SCENE), segment_id)
        if not scenes:
            raise StoryError(f"{segment_id} cần ít nhất một cảnh.")
        for index, scene in enumerate(scenes, 1):
            label = f"{segment_id} · Cảnh {index}"
            if not all(scene[key].strip() for key in ("title", "timeline", "shot")):
                raise StoryError(f"{label} cần tiêu đề, mốc và mô tả hình.")
            names = [character_key(c["name"]) for c in scene["cast"] if c["name"].strip()]
            if len(set(names)) != len(scene["cast"]):
                raise StoryError(f"{label} có tên nhân vật rỗng hoặc trùng.")
            if not scene["lines"] or any(not line["speaker"].strip() or not line["text"].strip() for line in scene["lines"]):
                raise StoryError(f"{label} cần lời đọc có người nói.")
            if any(not 0 <= line.get("pause_ms", 200) <= 3000 for line in scene["lines"]):
                raise StoryError(f"{label} cần khoảng nghỉ từ 0 đến 3000 ms.")

    def review(self, *, on_section=None) -> dict:
        with self.store.lock(self.story_id):
            return self._review(on_section=on_section)

    def _review(self, *, on_section=None) -> dict:
        script = self.script()
        sections = []
        segments = self.segments()
        sources = {}
        notes = editorial.read(self, digest(json_text(script)))
        for i in range(len(script["sections"])):
            part = self._review_section(segments, script["sections"], i, handoff_sources=sources, notes=notes)
            part["issues"].extend(editorial.holds(notes, part["segment_id"]))
            sections.append(part)
            if on_section:
                on_section(part, len(segments))
        report = {"script_hash": digest(json_text(script)), "sections": sections,
                  "handoff_sources": list(sources.values())}
        preserve_previous_review(self.path)
        write_json(self.path / "review.json", report)
        record_review(self.path, report)
        return report

    def review_payload(self, segments, sections, index, *, handoff_sources=None) -> dict:
        section = sections[index]
        neighbors = {"previous_scene": None, "next_scene": None}
        for key, offset in (("previous_scene", -1), ("next_scene", 1)):
            neighbor_index = index + offset
            if 0 <= neighbor_index < len(sections):
                neighbor = sections[neighbor_index]
                scene = neighbor["scenes"][0 if offset > 0 else -1]
                lines = scene["lines"][:2] if offset > 0 else scene["lines"][-2:]
                neighbors[key] = {
                    "segment_id": neighbor["segment_id"], "title": scene["title"],
                    "timeline": scene["timeline"], "narrative_mode": scene.get("narrative_mode", ""),
                    "location": scene["location"], "shot": scene["shot"][:1500],
                    "lines": [{"speaker": line["speaker"], "text": line["text"][:300]} for line in lines],
                }
        return {**self.segment_payload(segments, index, handoff_sources=handoff_sources),
                "scenes": section["scenes"], **neighbors}

    def _review_section(self, segments, sections, index, *, handoff_sources=None, notes=None) -> dict:
        section = sections[index]
        tag = section["segment_id"]
        payload = self.review_payload(segments, sections, index, handoff_sources=handoff_sources)
        if notes:
            payload["editorial"] = editorial.section_notes(notes, tag)
            editorial.align_evidence(self, payload, payload["editorial"]["decisions"])
            payload.update(editorial.prior_visual(sections[:index], segments[:index], section))
        result = self.runner.run("review", tag, payload)
        if any(not 0 <= issue["scene"] <= len(section["scenes"]) for issue in result["issues"]):
            raise StoryError(f"Kiểm định trả sai số cảnh tại {tag}.")
        return {"segment_id": tag, **result,
                "issues": [{**issue, "impact": issue_impact(issue)} for issue in result["issues"]]}

    def approve(self, accept_errors: bool = False, *, expected_review_revision: str = "", require_clean=False,
                impact_limit: int | None = None) -> dict:
        with self.store.lock(self.story_id):
            script = self.script()
            report_path = self.path / "review.json"
            if not report_path.exists():
                raise StoryError("Hãy kiểm định kịch bản trước khi duyệt.")
            report = read_json(report_path)
            if report["script_hash"] != digest(json_text(script)):
                raise StoryError("Kịch bản vừa thay đổi. Hãy kiểm định lại.")
            if expected_review_revision and expected_review_revision != digest(json_text(report)):
                raise StoryError("Báo cáo kiểm định vừa thay đổi. Mở lại báo cáo trước khi duyệt.")
            issues = [issue for part in report["sections"] for issue in part["issues"]]
            if require_clean and issues:
                raise StoryError("Cần xem các nhận xét kiểm định trước khi duyệt kịch bản.")
            if impact_limit is not None and any(needs_script_repair(issue, impact_limit) for issue in issues):
                raise StoryError(f"Cần xử lý nhận xét chưa có điểm hoặc có ảnh hưởng từ {impact_limit}/10.")
            errors = [issue for issue in issues if issue["severity"] == "error"]
            if errors and not accept_errors:
                raise StoryError(f"Còn {len(errors)} lỗi trong review.json. Sửa và kiểm định lại hoặc xác nhận đã đọc lỗi.")
            approved = {"script_hash": report["script_hash"], "script": script, "review": report["sections"]}
            if require_clean or impact_limit is not None:
                approved.update(approval_method="automatic", approved_at=time.time())
            if impact_limit is not None:
                approved["approval_impact_limit"] = impact_limit
            self._save_approved(approved)
            return approved

    def approve_manually(self, expected_revision: str) -> dict:
        with self.store.lock(self.story_id):
            script = self.script()
            revision = digest(json_text(script))
            if not expected_revision or revision != expected_revision:
                raise StoryError("Kịch bản vừa thay đổi. Mở lại bản hiện tại trước khi duyệt.")
            try:
                report = read_json(self.path / "review.json")
            except FileNotFoundError:
                report = {}
            approved = {
                "script_hash": revision, "script": script, "review": [],
                "approval_method": "manual", "approved_at": time.time(),
            }
            if report.get("script_hash") == revision:
                approved["review"] = report["sections"]
            else:
                approved["handoff_events"] = self._reading_events()
            self._save_approved(approved)
            return approved

    def _save_approved(self, approved):
        plan = {"states": [], "references": {}}
        previous = self.store.continuity(self.story_id, self.number, content_only=True)
        states = {(row["character_id"], row["timeline"]): row for row in previous["all_states"]}
        for scene in self.scenes(approved):
            timeline = slug(scene["timeline"]) or "hien-tai"
            for person in scene["cast"]:
                name = person["name"].strip()
                key = character_key(name)
                before = states.get((key, timeline), {})
                states[(key, timeline)] = {
                    "character_id": key, "name": name, "timeline": timeline,
                    "location": scene["location"].strip() or before.get("location", ""),
                    "outfit": person["outfit"].strip() or before.get("outfit", ""),
                    "props": person["props"].strip() or visual_locks.inherited_props(before.get("props", "")),
                }
                plan["references"][key] = {"name": name}
        plan["states"] = list(states.values())
        if notes := editorial.read(self, approved["script_hash"]):
            approved["editorial"] = {key: notes[key] for key in ("reported", "holds")}
        approved["narrative_handoff"] = self.handoff(plan, approved)
        approved.setdefault("approval_method", "reviewed")
        approved.setdefault("approved_at", time.time())
        if prior := self.store.narrative_handoff(self.story_id, self.number, current=False):
            self.store.archive_handoff(prior)
        record = self.store.handoff_record(self.story_id, self.number, approved, approved["narrative_handoff"])
        self.store.archive_handoff(record)
        write_json(self.path / "narrative-handoff.json", record)
        write_json(self.path / "approved.json", approved)
        world_bible.invalidate(self)

    def _reading_events(self) -> list[dict]:
        try:
            reading = read_json(self.path / "reading.json")
        except FileNotFoundError:
            return []
        if reading["segments_hash"] != digest(json_text(self.segments())):
            return []
        events = []
        for part in reading["sections"]:
            for fact in part["facts"]["events"]:
                words = (fact[key].strip() for key in ("actor", "action", "target", "when"))
                description = " ".join(filter(None, words))
                if description:
                    events.append({"segment_id": part["segment_id"], "text": description})
        return events

    def approved(self) -> dict:
        path = self.path / "approved.json"
        if not path.exists():
            raise StoryError("Cần duyệt kịch bản trước khi chuẩn bị ảnh hoặc tiếng.")
        return read_json(path)

    @staticmethod
    def scenes(approved: dict) -> list[dict]:
        result = []
        for section in approved["script"]["sections"]:
            for scene in section["scenes"]:
                tag = f"s{len(result) + 1:03d}"
                lines = [dict(line, id=f"{tag}-l{i + 1:02d}") for i, line in enumerate(scene["lines"])]
                result.append({**scene, "scene_id": tag, "segment_id": section["segment_id"], "lines": lines})
        return result

    def prepare(self, local_prompts: bool = False, *, instructions: str = "", regenerate: bool = False,
                on_section=None, checkpoint=None, profiles=None, direction=None) -> dict:
        with self.store.lock(self.story_id):
            approved = self.approved()
            plan_path = self.path / "image-jobs.json"
            previous_plan = read_json(plan_path) if plan_path.exists() else None
            same_script = previous_plan and previous_plan["script_hash"] == approved["script_hash"]
            same_style = (previous_plan and self.plan_style(previous_plan) == self.story["style"]
                          and self.style_matches(previous_plan))
            if same_script and not regenerate and same_style:
                return previous_plan
            if same_script and same_style and any(visual_locks.director_locked(item) for item in previous_plan["jobs"]):
                raise StoryError("Mở khóa các khung trước khi thay toàn bộ storyboard hoặc chọn đoạn khác.")

            extra_jobs = previous_plan.get("extra_reference_jobs", {}) if same_style else {}
            scenes = self.scenes(approved)
            if direction:
                if approved["script_hash"] != direction["script_hash"]:
                    raise StoryError("Kịch bản đã đổi trong khi lập storyboard.")
                scenes = director.expand(scenes, direction)
            if same_script:
                overrides = {scene["scene_id"]: scene["shot_override"] for scene in previous_plan["scenes"]
                             if scene.get("shot_override")}
                for scene in scenes:
                    if override := overrides.get(scene["scene_id"]):
                        scene.update(shot=override, shot_override=override)
            if profiles is None:
                profiles = design_library.profiles(self)
            design_library.bind_scene_briefs(self, scenes, previous_plan if same_script else {})
            previous = self.store.continuity(self.story_id, self.number)
            states = {(row["character_id"], row["timeline"]): row for row in previous["all_states"]}
            known = self.approved_references()
            references, jobs = {}, []
            aliases = design_library.character_aliases(profiles or {})
            locations = {state["timeline"]: state["location"] for state in states.values() if state.get("location")}
            for scene in scenes:
                timeline = slug(scene["timeline"]) or "hien-tai"
                scene["location"] = scene["location"].strip() or locations.get(timeline, "Địa điểm chưa xác định")
                locations[timeline] = scene["location"]
                for cast in scene["cast"]:
                    name = cast["name"].strip()
                    raw = character_key(name)
                    key = aliases.get(raw, raw)
                    reference_name = profiles[key]["name"] if key != raw else name
                    before = states.get((key, timeline), {})
                    state = {
                        "character_id": key, "name": name, "timeline": timeline, "location": scene["location"],
                        "outfit": cast["outfit"].strip() or before.get("outfit", ""),
                        "props": cast["props"].strip() if direction else (
                            cast["props"].strip() or visual_locks.inherited_props(before.get("props", ""))),
                    }
                    cast.update(state)
                    states[(key, timeline)] = state
                    sample = known.get(key)
                    if sample and self.store.asset(sample["file"]).is_file():
                        references[key] = sample
                    else:
                        references[key] = {"character_id": key, "name": reference_name, "version": 0, "file": "", "origin": ""}

            library = scene_art.background_library(self)
            old_groups = (previous_plan or {}).get("scene_groups", {})
            if same_script and same_style and not direction and any(group.get("edited") for group in old_groups.values()):
                groups = old_groups
            else:
                groups = scene_art.scene_groups(
                    scenes, runner=None if local_prompts else self.runner, library=library,
                    style=self.story["style"], instructions=instructions,
                )
            if direction:
                director.configure_groups(groups, scenes)
            plan = {
                "script_hash": approved["script_hash"], "scenes": scenes, "references": references,
                "jobs": jobs, "states": list(states.values()),
                "prompt_source": "script" if local_prompts else "codex", "style": self.story["style"],
                "scene_groups": groups,
                "background_jobs": dict((previous_plan or {}).get("background_jobs", {})) if same_script and same_style else {},
            }
            if fingerprint := style_reference.style_hash(self):
                plan["style_hash"] = fingerprint
            if profiles:
                plan["character_designs"] = {key: profiles[key] for key in references if key in profiles}
            for scene in scenes:
                scene.setdefault("design_active", True)
            by_shot = {}
            for group in groups.values():
                scene_art.bind_background(self, plan, group, library)
                for tag in group["shots"]:
                    by_shot[tag] = group["id"]
            if not direction:
                scene_art.vary_narration_camera(scenes, {tag: groups[key]["background"] for tag, key in by_shot.items()})
            # One small turn at a time even when the chapter has many frames.
            prepared_refs = set()
            for start in range(0, len(scenes), 2):
                if checkpoint:
                    checkpoint()
                first_job = len(jobs)
                batch = scenes[start:start + 2]
                keys = {c["character_id"] for s in batch for c in s["cast"]}
                new_keys = sorted(k for k in keys if not references[k]["file"] and k not in prepared_refs)
                model_keys = [key for key in new_keys if f"ref-{key}" not in extra_jobs]
                request = {
                    "style": "\n".join(filter(None, (self.story["style"], instructions))),
                    "scenes": [
                        {**{key: scene[key] for key in ("scene_id", "timeline", "location", "shot", "cast", "narrative_mode", "camera_cue")
                            if key in scene},
                         "acting": self.acting(scene),
                         "staging": groups[by_shot[scene["scene_id"]]]["staging"][:1000]}
                        for scene in batch
                    ],
                    "characters": [references[key] for key in sorted(keys)],
                    "new_characters": [references[key] for key in model_keys],
                }
                def check_art(result):
                    shot_ids = sorted(row["scene_id"] for row in result["shots"])
                    ref_ids = sorted(row["character_id"] for row in result["references"])
                    prompts = result["shots"] + result["references"]
                    if (shot_ids != sorted(scene["scene_id"] for scene in batch)
                            or ref_ids != model_keys or any(not row["prompt"].strip() for row in prompts)):
                        raise StoryError(f"Agent hình trả sai công việc ở {batch[0]['scene_id']}.")

                art = prompts_from_script(request) if local_prompts else self.runner.run(
                    "art", batch[0]["scene_id"], request, check=check_art)
                check_art(art)
                shot_prompts = {entry["scene_id"]: entry["prompt"].strip() for entry in art["shots"]}
                ref_prompts = {entry["character_id"]: entry["prompt"].strip() for entry in art["references"]}
                for key in new_keys:
                    tag = f"ref-{key}"
                    if tag in extra_jobs:
                        jobs.append(dict(extra_jobs[tag]))
                    else:
                        job = self.new_job(tag, "reference", references[key]["name"], ref_prompts[key], [], key)
                        jobs.append(job)
                prepared_refs.update(new_keys)
                for scene in batch:
                    tag = scene["scene_id"]
                    needed = list(dict.fromkeys(c["character_id"] for c in scene["cast"]))
                    job = self.new_job(tag, "shot", scene["title"], shot_prompts[tag], needed)
                    job["group"] = by_shot[tag]
                    jobs.append(job)
                if on_section:
                    on_section({
                        "segment_id": batch[0]["scene_id"],
                        "prompts": [{key: job[key] for key in ("id", "title", "prompt")} for job in jobs[first_job:]],
                    }, (len(scenes) + 1) // 2)

            if direction:
                director.variants(self, plan, direction, previous_plan if same_script and same_style else {})
                spatial.bind_views(self,plan,direction.get("views",{}),library)
            if previous_plan:
                old_jobs = {job["id"]: job for job in previous_plan["jobs"]}
                for job in jobs:
                    old = old_jobs.get(job["id"])
                    if same_style and old and old["references"] == job["references"] and all(
                        previous_plan["references"].get(key, {}).get("file") == references[key]["file"]
                        for key in job["references"]
                    ):
                        if same_script and same_style and old.get("custom_prompt"):
                            job.update(prompt=old["prompt"], custom_prompt=True)
                        approval = old["approved"] and same_style and old["prompt"] == job["prompt"]
                        if approval or same_script:
                            job.update(file=old["file"], origin=old["origin"], approved=approval)
                            job.update({key: old[key] for key in ("image_basis", "base_file", "size", "needs_regeneration", "image_repair", "prompt_format", "body_qa")
                                        if key in old})
                    if same_script and old and old.get("layout_file"):
                        job["layout_file"] = old["layout_file"]
            extra_jobs = {tag: job for tag, job in extra_jobs.items() if job["character_id"] not in references}
            if extra_jobs:
                plan["extra_reference_jobs"] = extra_jobs
            write_json(plan_path, plan)
            return plan

    @staticmethod
    def acting(scene):
        cast = {person["name"] for person in scene["cast"]}
        cues = [
            f"{line['speaker']} ({EMOTIONS[line['emotion']][0].lower()})"
            for line in scene["lines"]
            if line.get("kind") == "thoai" and line.get("emotion") in EMOTIONS
            and line["speaker"] in cast
        ]
        return ", ".join(dict.fromkeys(cues))[:480]

    def edit_scene_group(self, tag: str, revision: str, variant: str, staging: str, split_at: str = "") -> str:
        if not staging:
            raise StoryError("Nhập cách bố trí hoặc nhịp mở cảnh.")
        with self.store.lock(self.story_id):
            plan = self.plan()
            groups = plan.get("scene_groups", {})
            group = groups.get(tag)
            if not group or scene_art.group_revision(plan, group) != revision:
                raise StoryError("Cụm cảnh vừa thay đổi. Nạp lại trước khi lưu.")
            if split_at:
                if split_at not in group["shots"][1:]:
                    raise StoryError("Chọn khung sau khung mở cảnh để tách.")
                index = group["shots"].index(split_at)
                remaining = group["shots"][index:]
                group.update(shots=group["shots"][:index], edited=True)
                tag = "canh-" + split_at
                opening = next(scene for scene in plan["scenes"] if scene["scene_id"] == split_at)
                group = {**group, "id": tag, "shots": remaining, "staging": scene_art.opening_staging(opening)}
                if group.get("environment"):
                    group["previous"] = plan["scenes"][plan["scenes"].index(opening)-1]["scene_id"]
                groups[tag] = group
                for item in plan["jobs"]:
                    if item["id"] in remaining:
                        item["group"] = tag
            else:
                if group["variant"] == variant and group["staging"] == staging:
                    return tag
                group.update(variant=variant, staging=staging, edited=True)
            scene_art.bind_background(self, plan, group, scene_art.background_library(self))
            write_json(self.path / "image-jobs.json", plan)
        return tag

    def add_reference_job(self, name: str, prompt: str) -> str:
        name, prompt = name.strip(), prompt.strip()
        if not name or not prompt:
            raise StoryError("Nhập tên và chỉ dẫn tạo hình nhân vật.")
        key = character_key(name)
        tag = f"ref-{key}"
        with self.store.lock(self.story_id):
            plan = self.plan()
            extra_jobs = plan.setdefault("extra_reference_jobs", {})
            if key in plan["references"] or tag in extra_jobs:
                raise StoryError(f"Nhân vật {name} đã có mẫu trong chương.")
            job = self.new_job(tag, "reference", name, prompt, [], key)
            existing = self.approved_references().get(key)
            if existing and self.store.asset(existing["file"]).is_file():
                job.update(file=existing["file"], origin=existing["origin"], approved=True)
            extra_jobs[tag] = job
            write_json(self.path / "image-jobs.json", plan)
        return tag

    @staticmethod
    def image_plan_hash(plan: dict) -> str:
        # Extra character samples do not affect the frames or handoff for this chapter.
        fields = {key: value for key, value in plan.items() if key != "extra_reference_jobs"}
        fields["jobs"] = [{key: value for key, value in job.get("approved_sample", job).items()
                           if key not in {"prompt_exec", "director_lock", "sealed_by"}}
                          for job in plan["jobs"]]
        if "background_jobs" in fields:
            fields["background_jobs"] = {tag: {key: value for key, value in fields["background_jobs"][tag].items()
                                                if key != "prompt_exec"} for tag in ChapterRun.active_background_ids(plan)}
        return digest(json_text(fields))

    @staticmethod
    def new_job(tag, kind, title, prompt, references, character_id="") -> dict:
        return {
            "id": tag, "kind": kind, "title": title, "prompt": prompt, "references": references,
            "character_id": character_id, "file": "", "origin": "", "approved": False,
        }

    def plan_style(self, plan: dict) -> str:
        baseline = self.story.get("style_baseline")
        return plan.get("style", self.story["style"] if baseline is None else baseline)

    def style_matches(self, plan: dict) -> bool:
        return not plan.get("cast_outdated") and plan.get("style_hash", "") == style_reference.style_hash(self)

    def approved_references(self) -> dict:
        return design_library.approved_references(self)

    def plan(self) -> dict:
        path = self.path / "image-jobs.json"
        if not path.exists():
            raise StoryError("Hãy chuẩn bị công việc hình ảnh trước.")
        plan = read_json(path)
        if plan["script_hash"] != self.approved()["script_hash"]:
            raise StoryError("Kịch bản vừa được duyệt lại. Hãy chuẩn bị hình cho bản mới.")
        if plan.get("cast_outdated"):
            raise StoryError("Tên gọi nhân vật đã đổi. Hãy chuẩn bị lại công việc hình.")
        if self.plan_style(plan) != self.story["style"] or not self.style_matches(plan):
            raise StoryError("Phong cách hình ảnh đã thay đổi. Hãy chuẩn bị lại công việc hình.")
        return plan

    @staticmethod
    def active_background_ids(plan: dict) -> list[str]:
        return list(dict.fromkeys(t for g in plan.get("scene_groups", {}).values() for t in spatial.background_ids(g)))

    @staticmethod
    def shot_basis(plan: dict, job: dict) -> str:
        group = plan["scene_groups"][job["group"]]
        background = plan["background_jobs"][group["background"]]
        files = [plan["references"][key]["file"] for key in job["references"]]
        inputs = [
            group["id"], group["staging"], background["id"], background["file"], background["version"],
            background["prompt"], files, job["prompt"],
        ]
        if view_id := group.get("view_map",{}).get(job["id"]):
            view = plan["background_jobs"][view_id]
            inputs.extend([view_id,view["file"],view["version"],view["prompt"]])
        if plan.get("style_hash"):
            inputs.append(plan["style_hash"])
        scene = next((item for item in plan["scenes"] if item["scene_id"] == job["id"]), {})
        if scene.get("source_scene_id"):
            earlier = environment.predecessor(group, job["id"])
            if scene.get("environment"):
                inputs.extend([scene["environment"], scene.get("motion"), scene.get("performance")])
            if scene.get("combat"):
                inputs.append(scene["combat"])
            if scene.get("event"):
                inputs.append(scene["event"])
            inputs.extend([scene.get("negative"), next((j["file"] for j in plan["jobs"] if j["id"] == earlier), "")])
        if scene.get("world_cues"):
            inputs.append(scene["world_cues"])
        if occasion := scene_design.cues(scene, job):
            inputs.append(occasion)
        if excluded := character_art.cues(scene, job, negative=True):
            inputs.append(excluded)
        profiles = plan.get("character_designs", {})
        if scene.get("design_active") and (cues := visual_locks.design_cues(scene, profiles)):
            inputs.append(cues)
        boards = visual_locks.board_references(scene, profiles)
        if boards:
            inputs.append([(ref["character_id"], ref["role"], ref["file"]) for ref in boards])
        recall = design_library.selected_recall(scene)
        if recall:
            inputs.append((recall["revision"], scene["recall"]["mode"]))
        if scene.get("landmarks"):
            by_id = {item["id"]: item for item in background.get("landmarks", [])}
            inputs.append([by_id.get(key) for key in scene["landmarks"]])
        if job.get("layout_file"):
            inputs.append(job["layout_file"])
        if job.get("continuity_anchor"):
            inputs.append(job["continuity_anchor"])
        return digest(json_text(inputs))

    def recheck_neighbor(self, before, tag):
        """A changed previous image requires QA first, not an unconditional redraw."""
        old = self.job(before, tag)
        if not old["approved"] or old.get("needs_regeneration") or not old["file"]:
            return
        previous_tag = environment.predecessor(before["scene_groups"][old["group"]], tag)
        if not previous_tag:
            return
        with self.store.image_lock(self.story_id):
            plan = self.plan()
            item = self.job(plan, tag)
            previous = self.job(plan, previous_tag)
            if item != old or self.job_status(plan, previous) != "Đã duyệt":
                return
            basis = self.shot_basis(plan, item)
            if not item.get("image_basis") or item["image_basis"] == basis:
                return
            # A retry/restart can start between replacing the predecessor and checking this cut.
            # Only rebind when swapping back a known file proves all other inputs stayed identical.
            file = previous["file"]
            choices = [previous.get("replace_character_of"), self.job(before,previous_tag)["file"], previous.get("image_repair",{}).get("original"),
                       *[entry.get("file") for entry in previous.get("directorHistory",[])]]
            pending = self.path / "studio" / "cuts" / (digest(tag)+".json")
            if pending.exists():
                saved = read_json(pending)
                if saved.get("basis")==item["image_basis"]:
                    choices.append(saved["file"])
            if (revision := plan.get("world_migration",{}).get("revision")) and re.fullmatch("[0-9a-f]{64}",revision):
                snapshot = self.path / "versions" / ("pre-v7-"+revision[:16]) / "image-jobs.json"
                if snapshot.is_file():
                    choices.extend(j["file"] for j in read_json(snapshot)["jobs"] if j["id"]==previous_tag)
            for candidate in dict.fromkeys(choices):
                if not candidate or candidate==file:
                    continue
                previous["file"] = candidate
                unchanged = item["image_basis"] == self.shot_basis(plan,item)
                previous["file"] = file
                if unchanged:
                    # A changed predecessor alone must not reopen a viewer-locked image.
                    item.update(approved=visual_locks.director_locked(item), image_basis=basis)
                    write_json(self.path / "image-jobs.json", plan)
                    return

    def previous_shot(self, plan: dict, job: dict) -> dict | None:
        if not job.get("group"):
            return None
        if previous := environment.predecessor(plan["scene_groups"][job["group"]], job["id"]):
            earlier = self.job(plan, previous)
            if self.job_status(plan, earlier) in {"Chờ duyệt", "Đã duyệt"}:
                if earlier["approved"]:
                    return earlier
                report_file = self.path / "studio" / "image-reviews" / (earlier["id"] + ".json")
                report = read_json(report_file) if report_file.is_file() else {}
                verified = (report.get("file") == earlier["file"] and not report.get("error")
                            and not report.get("issues") and report.get("image_basis") == earlier.get("image_basis"))
                if verified:
                    return earlier
        return None

    @staticmethod
    def background_ref(background, role="background") -> dict:
        name = " · ".join(filter(None, (background["location"], background["variant"])))
        return {"name": name, "file": background["file"], "version": background["version"], "role": role}

    def background_base(self, plan, job):
        base = job.get("base") or plan.get("background_jobs", {}).get(job.get("base_id"))
        if base and base.get("approved", True) and base["file"] and self.store.asset(base["file"]).is_file():
            return base
        return None

    def reference_paths(self, plan: dict, job: dict) -> list[Path]:
        return [self.store.asset(ref["file"]) for ref in self.image_request(plan, job)["references"] if ref["file"]]

    def missing_references(self, plan: dict) -> list[str]:
        stale = {j["character_id"] for j in plan["jobs"] if j.get("variant_of")
                 and j.get("base_file") != plan["references"][j["variant_of"]]["file"]}
        return [f"ref-{key}" for key, ref in plan["references"].items()
                if key in stale or not ref["file"] or not self.store.asset(ref["file"]).is_file()]

    def inherit_ready_visuals(self) -> int:
        path = self.path / "image-jobs.json"
        if not path.is_file():
            return 0
        with self.store.image_lock(self.story_id):
            plan = self.plan()
            library = self.approved_references()
            backgrounds = scene_art.background_library(self)
            changed = 0
            for item in self.image_jobs(plan):
                kind = item["kind"]
                if item["file"] or item.get("custom_prompt") or item.get("needs_regeneration"):
                    continue
                if kind == "reference":
                    key = item["character_id"]
                    sample = library.get(key)
                    if (key in plan["references"] and not plan["references"][key]["file"] and sample
                            and not chapter_prompt(self.path, "image-reference") and self.store.asset(sample["file"]).is_file()):
                        plan["references"][key] = sample
                        item.update(file=sample["file"], origin=sample["origin"], approved=True)
                        changed += 1
                elif kind == "background":
                    saved = backgrounds.get(item["id"])
                    if item.get("view"):
                        # Only bind_views can prove that the approved master is unchanged.
                        continue
                    if (saved and saved["style"] == self.plan_style(plan) and saved.get("chapter", 0) <= self.number
                            and not chapter_prompt(self.path, "image-background") and self.store.asset(saved["file"]).is_file()):
                        item.update(**{key: saved[key] for key in ("file", "prompt", "origin", "version")}, approved=True)
                        if "landmarks" in saved:
                            item["landmarks"] = saved["landmarks"]
                        changed += 1
            if changed:
                write_json(path, plan)
            return changed

    def pending_images(self, plan: dict) -> list[str]:
        return self.missing_references(plan) + [
            job["id"] for job in self.image_jobs(plan)
            if job["kind"] != "reference" and self.job_status(plan, job) != "Đã duyệt"
        ]

    def job_status(self, plan: dict, job: dict) -> str:
        if plan.get("continuity") and job.get("approved") and visual_locks.director_locked(job):
            return "Đã duyệt" if self.store.asset(job["file"]).is_file() else "Chờ ảnh"
        if plan.get("continuity") and job.get("group"):
            from .continuity import links
            if any(not e["file"] or not self.store.asset(e["file"]).is_file() for e in links(plan,job["id"])):
                return "Chờ khung trước"
        models = [plan["references"][key]["file"] for key in job["references"]]
        if any(not file or not self.store.asset(file).is_file() for file in models):
            return "Chờ mẫu"
        if job.get("group") and plan.get("direction"):
            if any(j.get("variant_of") and j["character_id"] in job["references"]
                   and j.get("base_file") != plan["references"][j["variant_of"]]["file"] for j in plan["jobs"]):
                return "Chờ mẫu"
        if job.get("variant_of") and job["file"] and job.get("base_file") != models[0]:
            return "Cần tạo lại"
        if plan.get("direction") and job.get("group"):
            if previous := environment.predecessor(plan["scene_groups"][job["group"]], job["id"]):
                earlier = self.job(plan, previous)
                if (not earlier["approved"] or not earlier["file"] or not self.store.asset(earlier["file"]).is_file()
                        or earlier.get("needs_regeneration") or earlier.get("image_basis") != self.shot_basis(plan, earlier)):
                    return "Chờ khung trước"
        if style := style_reference.load_style(self):
            if not self.store.asset(style["file"]).is_file():
                return "Chờ mẫu"
        base_id = job.get("base_id")
        if job.get("view"):
            base = self.background_base(plan,job)
            if not base:
                return "Chờ bối cảnh"
            if job["file"] and job.get("view_source")!=base["file"]:
                return "Cần tạo lại"
        if (base_id and base_id in self.active_background_ids(plan)
                and (not job["file"] or job.get("needs_regeneration")) and self.background_base(plan, job) is None):
            return "Chờ bối cảnh"
        if job.get("group"):
            scene = next((item for item in plan["scenes"] if item["scene_id"] == job["id"]), {})
            boards = visual_locks.board_references(scene, plan.get("character_designs", {}))
            if any(not ref["file"] or not self.store.asset(ref["file"]).is_file() for ref in boards):
                return "Chờ mẫu"
            memory = scene.get("recall", {})
            if memory.get("needsReview") and not memory.get("mode"):
                return "Chờ chọn hồi tưởng"
            group = plan["scene_groups"][job["group"]]
            background = plan["background_jobs"][group["background"]]
            if view_id := group.get("view_map",{}).get(job["id"]):
                if self.job_status(plan,plan["background_jobs"][view_id])!="Đã duyệt":
                    return "Chờ bối cảnh"
            if set(scene.get("landmarks", [])) - {item["id"] for item in background.get("landmarks", [])}:
                return "Chờ vật mốc"
            if not background["approved"] or not background["file"] or not self.store.asset(background["file"]).is_file():
                return "Chờ bối cảnh"
        if job["file"] and self.store.asset(job["file"]).is_file():
            guidance = chapter_prompt(self.path, f"image-{job['kind']}")
            if (job.get("needs_regeneration") or self.image_prompt(plan, job) != job["prompt"] or
                    job.get("chapter_guidance", "") != guidance or
                    job.get("group") and job.get("image_basis") != self.shot_basis(plan, job)):
                return "Cần tạo lại"
            return "Đã duyệt" if job["approved"] else "Chờ duyệt"
        return "Chờ ảnh"

    @staticmethod
    def image_jobs(plan: dict) -> list[dict]:
        return [
            *(plan["background_jobs"][tag] for tag in ChapterRun.active_background_ids(plan)),
            *plan["jobs"], *plan.get("extra_reference_jobs", {}).values(),
        ]

    def image_batch_items(self, plan: dict, kind: str, revisions, status: str, *, excluded=()) -> list[dict]:
        if kind not in {"reference", "background", "shot"}:
            raise StoryError("Chọn mẫu nhân vật, bối cảnh hoặc khung truyện.")
        eligible = {"Chờ ảnh", "Cần tạo lại"} if status == "Chờ ảnh" else {status}
        items = [item for item in self.image_jobs(plan)
                 if item["kind"] == kind and item["id"] not in excluded and self.job_status(plan, item) in eligible]
        expected = {item["id"]: self.image_request(plan, item)["revision"] for item in items}
        if revisions != expected:
            raise StoryError("Danh sách ảnh vừa thay đổi. Hãy xem lại trước khi xử lý tất cả.")
        if not items:
            raise StoryError("Không có ảnh cần tạo." if status == "Chờ ảnh" else "Không có ảnh đang chờ duyệt.")
        return items

    @staticmethod
    def job(plan: dict, job_id: str) -> dict:
        job = next((job for job in plan["jobs"] if job["id"] == job_id), None)
        job = job or plan.get("extra_reference_jobs", {}).get(job_id)
        if job is None and job_id in ChapterRun.active_background_ids(plan):
            job = plan["background_jobs"][job_id]
        if job is None:
            raise StoryError(f"Không tìm thấy công việc {job_id}.")
        return job

    def image_prompt(self, plan, job):
        path = image_prompt_file(self.path, plan["script_hash"], job["id"])
        try:
            return path.read_text(encoding="utf-8-sig").strip() or job["prompt"]
        except FileNotFoundError:
            return job["prompt"]

    def export_prompt_files(self):
        with self.store.lock(self.story_id):
            plan = self.plan()
            paths = []
            for job in self.image_jobs(plan):
                path = image_prompt_file(self.path, plan["script_hash"], job["id"])
                if not path.exists():
                    write_bytes(path, (job["prompt"] + "\n").encode("utf-8"))
                paths.append(path)
            return paths

    def image_request(self, plan: dict, job: dict, *, with_previous=True, for_review=False) -> dict:
        compile_shot = job["kind"] == "shot" and (not for_review or job.get("prompt_format") in (3, prompt_compiler.FORMAT))
        return self._image_request(plan, job, with_previous, for_review, compile_shot)

    def _image_request(self, plan, job, with_previous, for_review, compile_shot):
        authored = self.image_prompt(plan, job)
        # The local storyboard used to embed the opening action in every set and
        # to repeat a second camera instruction inside the editable shot text.
        kind = job["kind"]
        scene = next((row for row in plan["scenes"] if row["scene_id"] == job["id"]), None) if kind == "shot" else None
        if scene and scene.get("environment") and not for_review and scene.get("retained_space") and not (
                job.get("custom_prompt") or scene.get("shot_override") or authored!=job["prompt"]):
            scene = dict(scene,environment=dict(scene["environment"],**scene["retained_space"]))
        if scene and not for_review and scene.get("retained_art"):
            scene = dict(scene, character_art=scene["retained_art"])
        if kind == "background":
            authored = scene_art.clean_background_prompt(authored)
        edited = compile_shot and scene and (job.get("custom_prompt") or scene.get("shot_override")
                                             or authored != job["prompt"])
        if scene and not edited and (old_cue := scene.get("camera_cue")) and not scene_art.effective_camera_cue(scene):
            authored = authored.replace("Nhịp góc máy gợi ý. " + old_cue, "").replace("\n\n", "\n").strip()
        references = [{**plan["references"][key], "role": "character"} for key in job["references"]]
        style = self.plan_style(plan)
        # A previously reviewed image must keep its original input fingerprint. Only
        # future draws and images saved with this compiler use the new projection.
        frame = None
        if scene and compile_shot:
            local = False
            if (scene.get("source_scene_id") and not edited
                    and authored != scene["shot"] and scene["shot"] in authored):
                # Unwrap only an exact match. Extra instructions in an old template
                # or a file edited outside Studio must survive byte-for-byte.
                generated = prompts_from_script(dict(style=style, scenes=[dict(scene, acting=self.acting(scene))],
                                                     new_characters=[]))
                local = generated["shots"][0]["prompt"].strip() == authored
            group = plan.get("scene_groups", {}).get(job.get("group"), {})
            source = scene["shot"] if local else authored
            # Older split beats inherited the opening reset. Keep actual breaks, never drop
            # the required approved pose of an uninterrupted sub-shot in the same group.
            if (scene.get("environment_reset") and scene.get("continuous") and group
                    and job["id"] in group["shots"][1:]):
                scene = dict(scene, environment_reset=False)
            frame = prompt_compiler.compile_frame(scene, job, authored, local_template=local,
                time_cut=bool(group.get("time_cut") and group["shots"][0] == job["id"]))
            authored = frame.description
        # Approved character sheets made before structured prompts retain their
        # original audit input. A new import or generation uses the new format.
        legacy_sheet = for_review and kind == "reference" and not job.get("prompt_format")
        details = [f"Mã việc {job['id']}" + ("" if kind == "background" else f" · {job['title']}")]
        if not legacy_sheet:
            details.append("POSITIVE PROMPT · Nội dung cần vẽ")
        keep, change = "", ""
        clues = []
        if job["kind"] == "reference":
            details.append(render_prompt("visual-reference"))
            key = job["character_id"]
            approved = plan["references"].get(key) or self.approved_references().get(key)
            if for_review and job["approved"]:
                # Review against the same sample that was active when this image
                # was made. Its own approval must not change its audit inputs.
                approved = job.get("prior_sample")
            if approved and approved["file"] and self.store.asset(approved["file"]).is_file():
                references.append({**approved, "role": "character"})
                details.append("Đây là biến thể của mẫu đã duyệt. Giữ nguyên nhận diện của nhân vật trong mẫu gốc.")
            profile = plan.get("character_designs", {}).get(key)
            if job.get("variant_of"):
                details.append("Chỉ vẽ phiên bản được chỉ định. Không trộn thiết kế của hai thời kỳ.")
            elif profile:
                separate = [design_library.BOARDS[board] for board in design_library.PROP_BOARDS
                            if profile.get("boards", {}).get(board)]
                details.append("Hồ sơ tạo hình v" + str(profile["version"]) + "\n" +
                               design_library.design_text(profile, include_equipment=not separate))
                if separate:
                    details.append("Đã có ảnh riêng cho phụ kiện · " + ", ".join(separate) +
                                   ". Chỉ vẽ nhân vật và ngoại trang. Tách các đạo cụ rời khỏi tờ mẫu này, "
                                   "kể cả ô phụ hoặc hình thu nhỏ. Các vật đó được gắn riêng ở bước vẽ khung.")
                references.extend({"name": profile["name"] + " · " + design_library.BOARDS[board],
                                   "file": file, "version": profile["version"], "role": board}
                                  for board, file in profile.get("boards", {}).items()
                                  if board == "scale" and self.store.asset(file).is_file())
            else:
                props = list(dict.fromkeys(person["props"] for scene in plan.get("scenes", [])
                                           for person in scene["cast"] if person.get("character_id") == key
                                           and person.get("props")))
                if props:
                    details.append("Phụ kiện xuất hiện trong chương, chỉ lấy thiết kế từng vật\n" + "\n".join(props[:8]))
        elif job["kind"] == "background":
            if job.get("environment"):
                details.append("Một tranh nền trống ngang 16:9 có chiều sâu. Không chữ, không người. "
                               "Mẫu trước chỉ cho chất liệu và mốc bền vững. Đổi ánh sáng, vùng quan sát và "
                               "dấu vết theo trạng thái mới, không phục hồi những phần đã biến đổi.")
            else:
                details.append(render_prompt("visual-background-request"))
            if job.get("landmarks"):
                details.append("Mặt bằng đã lưu\n" + "\n".join(f"{row['label']} · {row['position']}" for row in job["landmarks"]))
            if base := self.background_base(plan, job):
                references.append(self.background_ref(base, "base"))
        else:
            composition = scene_art.PANEL_COMPOSITION
            if job.get("frame_composition") or (not for_review and
                    (plan.get("world_migration") or plan.get("direction",{}).get("version")==7)):
                from .studio_flow import load_flow
                if not hasattr(self,"_frame_layout"):
                    flow = load_flow(self.store.story_dir(self.story_id),"2")
                    self._frame_layout = next((n["settings"].get("comicLayout","plain") for n in flow["nodes"]
                                               if n["action"]=="render"),"plain")
                if job.get("frame_composition", self._frame_layout)=="plain":
                    composition = ("Một khung toàn màn hình, giữ trọn ảnh khi dựng, không cắt ghép trang. "
                                   "Đặt trọng tâm rõ, chừa khoảng thở quanh cử chỉ chính, không để mất chi tiết "
                                   "quan trọng ở mép. Không kẻ ô, không vẽ chữ, nhãn hay bong bóng.")
            if frame:
                details.append("Một khoảnh khắc trong khung ngang 16:9. " + composition)
                details.append("Chỉ dẫn đã chỉnh và mô tả của khung này quyết định thời điểm, góc máy, "
                               "vị trí và trạng thái từng vai. Tôn trọng góc nhìn, trục và hướng sáng. "
                               "Khi đổi góc, dựng lại phối cảnh, độ che khuất và tỷ lệ. "
                               "Giữ khớp cổ, vai, hông tự nhiên, đúng hướng mắt, điểm tì và điểm chạm. "
                               "Giữ đường nét khuôn mặt và dấu hiệu bất đối xứng đúng bên khi xoay.")
            else:
                details.append(render_prompt("visual-shot", panel=composition))
        if style and style not in authored:
            details.append("Phong cách hình ảnh của bộ\n" + style)
        language = language_profile(self.store.story_dir(self.story_id))
        if language.get("canonical_style_en"):
            details.append("Phong cách đã chốt\n" + language["canonical_style_en"])
        if legacy_sheet and language.get("canonical_negative_en"):
            details.append("Các chi tiết cần tránh\n" + language["canonical_negative_en"])
        if authored:
            details.append("Chỉ dẫn hình ảnh\n" + authored)
        if extra := chapter_prompt(self.path, f"image-{job['kind']}"):
            details.append(extra)
        if job["kind"] == "shot":
            if scene and scene.get("cast") and (not for_review or job.get("prompt_format")==prompt_compiler.FORMAT or job.get("body_qa")):
                from . import anatomy
                details.append(anatomy.guide(scene))
            if frame and frame.guidance:
                details.append("Khoảnh khắc cần vẽ\n" + "\n".join(prompt_compiler.distinct(frame.guidance)))
            elif not frame and scene and not job.get("custom_prompt") and not scene.get("shot_override") and scene.get("motion"):
                details.append("Nhịp thị giác · chỉ minh họa đúng khoảnh khắc của khung này\n" + action_direction.brief(scene))
            if plan.get("continuity"):
                from .continuity import attach
                attach(plan,job,references,details)
            if anchor := job.get("continuity_anchor"):
                references.insert(0, dict(name=anchor["id"], role="continuity", file=anchor["file"], version=0))
                details.append("Ảnh 1 là mốc tư thế cùng cảnh. Ưu tiên tuyệt đối tương quan chân, tay, "
                               "điểm tì và độ cao nền đã chốt trong ảnh này. Giữ vai, góc máy và biểu cảm "
                               "theo nhịp hiện tại. Không đưa thêm người hoặc hành động từ ảnh mốc vào khung.")
            if (layout := job.get("layout_file")) and self.store.asset(layout).is_file():
                references.append({"name": "Phác thảo " + job["id"], "file": layout, "version": 0, "role": "layout"})
                details.append("Dùng phác thảo để khóa góc máy, vị trí, tỷ lệ và cử chỉ. Lấy tạo hình và chất liệu từ mẫu đã duyệt.")
            # Keep the shot description separate from inherited set geometry.
            if scene:
                details.append(f"Bối cảnh {scene['location']}.")
                cast = []
                for person in scene["cast"]:
                    name = person["name"]
                    canonical = plan["references"].get(person.get("character_id"), {}).get("name", name)
                    if name != canonical:
                        name += f" (cùng nhận diện với mẫu {canonical})"
                    cast.append(" · ".join(filter(None, (
                        name,
                        f"Ngoại trang {person['outfit']}" if person.get("outfit") else "",
                        f"Đạo cụ {person['props']}" if person.get("props") else "",
                    ))))
                if cast:
                    details.append("Vai trong khung\n" + "\n".join(cast))
                if not (frame and frame.manual) and (occasion := scene_design.cues(scene, job)):
                    details.append("Tạo hình theo hoàn cảnh\n" + "\n".join(occasion))
                if scene.get("world_cues"):
                    details.append("Nét nhận diện theo thời kỳ, chỉ áp dụng cho vai trong khung. "
                                   "Ưu tiên trạng thái ở nhịp hiện tại.\n" + "\n".join(scene["world_cues"]))
                if scene.get("design_active"):
                    profiles = plan.get("character_designs", {})
                    clues = visual_locks.design_cues(scene, profiles)
                    if clues:
                        details.append("Hồ sơ để giữ tạo hình\n" + "\n".join(clues) +
                                       "\nChỉ vẽ đạo cụ được dùng ở cảnh này. So tỷ lệ người trên cùng mặt phẳng.")
                    references.extend(visual_locks.board_references(scene, profiles))
                mode = scene.get("narrative_mode")
                if mode in NARRATIVE_MODES:
                    details.append("Lớp kể của hình " + NARRATIVE_MODES[mode].lower() +
                                   ". Thể hiện bằng bố cục và ánh sáng theo phong cách của bộ.")
                if not (frame and frame.manual) and (cue := scene_art.effective_camera_cue(scene)) and cue not in authored:
                    details.append("Nhịp góc máy gợi ý\n" + cue)
                narration = " ".join(line["text"] for line in scene.get("lines", [])[:3])
                if narration and not (frame and (frame.manual or scene.get("source_scene_id"))):
                    details.append("Lời đọc chỉ để lấy sắc thái. Không thêm vai, vật hay sự kiện từ lời kể vào hình.\n"
                                   + narration[:520])
                if job.get("group"):
                    group = plan["scene_groups"][job["group"]]
                    background = plan["background_jobs"][group["background"]]
                    keep = scene_art.shot_continuity(group, background, scene)
                    acting = self.acting(scene)
                    change = scene["shot"] + (f"\nSắc thái thoại để tham khảo {acting}. "
                                              "Ưu tiên diễn biến được mô tả trong khung." if acting else "")
                    details.append("Chi tiết cần giữ\n" + keep)
                    if frame and frame.manual:
                        change = authored
                    elif frame and scene["shot"] in authored:
                        if acting and acting not in authored:
                            details.append("Sắc thái thoại · " + acting)
                    elif scene["shot"] not in authored or (acting and acting not in authored):
                        details.append("Thay đổi ở khung này\n" + change)
                    recall = design_library.selected_recall(scene)
                    if recall and scene["recall"].get("mode") == "redraw":
                        references.append({**recall, "name": f"Chương {recall['chapter']} · {recall['scene']} · {recall['title']}",
                                           "version": recall["revision"][:8], "role": "event"})
                        details.append("Hồi tưởng lại từ khung nguồn đã đính kèm. Giữ đúng không gian, vật mốc và trạng thái "
                                       "nhân vật của sự kiện. Chỉ đổi góc máy hoặc biểu cảm theo storyboard.")
                    selected = set(scene.get("landmarks", []))
                    if selected:
                        points = [f"{item['label']} · {item['position']}" for item in background.get("landmarks", [])
                                  if item["id"] in selected]
                        details.append("Vật mốc đã xác nhận cho khung, ưu tiên hơn mô tả bố trí cũ\n" + "\n".join(points) +
                                       "\nGiữ vị trí trên mặt bằng. Giữ vùng trống và các vật bị khuất theo góc máy.")
                    if background["approved"] and self.store.asset(background["file"]).is_file():
                        references.append(self.background_ref(background))
                    if view_id := group.get("view_map",{}).get(job["id"]):
                        view = plan["background_jobs"][view_id]
                        if self.job_status(plan,view)=="Đã duyệt":
                            references.append(self.background_ref(view))
                            details.append("Ảnh nền thứ hai bổ sung vùng khuất của cùng mặt bằng. "
                                           "Theo góc máy của storyboard, không ghép hai ảnh.")
                    earlier = self.previous_shot(plan, job) if with_previous and not (frame and frame.cut) else None
                    if earlier and (with_previous != "approved" or earlier["approved"]):
                        references.append({"name": earlier["id"] + " · " + earlier["title"],
                                           "file": earlier["file"], "version": 0, "role": "previous"})
        if style_sample := style_reference.load_style(self, background=kind == "background"):
            identity = style_sample.pop("identity", "")
            if (identity and job["kind"] == "reference" and job["character_id"] == identity
                    and not any(ref["role"] == "character" for ref in references)):
                references.append({**style_sample, "role": "character", "name": job["title"]})
                details.append("Ảnh gốc được chọn cho chính nhân vật này. Giữ đúng khuôn mặt, ngoại trang, "
                               "tỷ lệ, nét vẽ và bảng màu theo mẫu. Bỏ chữ và các ô phụ kiện đã tách riêng.")
            else:
                if plan.get("continuity"):
                    neutral = style_reference.swatches(self,style_sample)
                    if neutral:
                        references.append(neutral)
                        details.append("Bảng chất liệu chỉ dùng cho nét mực, ánh sáng và bảng màu. Không vẽ ô mẫu, "
                                       "đường lưới hay đưa nhân vật từ ảnh tham chiếu vào cảnh.")
                else:
                    references.append({"version": 1, **style_sample})
                    details.append(render_prompt("visual-background-style" if kind == "background" else "visual-style"))
        if not legacy_sheet:
            # Exclusions apply to the descriptions only. Never rewrite attachment metadata.
            details[2:] = [text for part in details[2:] if (text := filter_positive(part, language)).strip()]
        references = visual_locks.unique_references(references)
        attachments = ""
        if references:
            roles = {"character": "Mẫu nhân vật", "background": "Ảnh chuẩn bối cảnh", "event": "Khung hồi tưởng gốc",
                     **design_library.BOARDS, "style": "Chỉ lấy nét vẽ",
                     "base": "Bối cảnh gốc của biến thể", "previous": "Khung trước cùng cảnh", "layout": "Phác thảo bố cục",
                     "continuity": "Mốc liên kết theo chỉ dẫn"}
            names = []
            index = 0
            for ref in references:
                version = f" · v{ref['version']}" if ref["version"] else ""
                if not legacy_sheet and len(version) > 16:
                    version = version[:14]
                file = Path(ref["file"]).name if ref["file"] else "chờ duyệt ảnh mẫu"
                if ref["file"]:
                    index += 1
                    file = f"Mẫu {index} · {file}"
                names.append(f"{file} · {roles[ref['role']]} · {ref['name']}{version}")
            attachments = "Vai trò của ảnh tham chiếu\n" + "\n".join(names)
            details.append(attachments)
            if job.get("variant_of"):
                details.append("Mẫu gốc liên kết cùng danh tính. Khi có biến hình hoặc đổi tuổi, cơ thể, khuôn mặt, "
                               "tỷ lệ và trang phục phải đúng mô tả thời kỳ mới, không pha trộn hai hình dạng.")
            elif frame and job["references"]:
                details.append("Dùng đúng mẫu từng vai cho mặt, tuổi, vóc dáng và nhận diện khi xoay. "
                               "Giữ tạo hình đúng thời kỳ. Mẫu phụ kiện cho hình dáng, tỷ lệ và chất liệu. "
                               "Trạng thái, số lượng và chủ sở hữu theo khung hiện tại. Vật đã tháo phải tách khỏi cơ thể.")
            elif job["references"]:
                details.append(render_prompt("visual-reference-match"))
            if any(ref["role"] == "previous" for ref in references):
                if frame:
                    details.append("Từ khung trước chỉ nối trục, hướng di chuyển, dấu tích và vị trí còn phù hợp. "
                                   "Không chép góc máy, tư thế đã đổi, người ngoài hình hay hiệu ứng thoáng qua.")
                else:
                    details.append(render_prompt("visual-previous"))
        if kind == "background":
            details.append("Xuất tranh nền liền mạch, chi tiết vật liệu rõ ở độ phân giải cao, không để nhiễu, nhòe hoặc dải màu gãy.")
        elif job.get("group"):
            details.append(render_prompt("visual-quality"))
        policy = None
        if scene and plan.get("continuity"):
            from . import frame_policy
            policy = frame_policy.brief(scene,job,manual=edited or (authored!=job["prompt"] and not frame) or
                        plan["scene_groups"].get(job.get("group"),{}).get("edited"))
            details.append(frame_policy.instructions(policy))
        boundary = len(details)
        if not legacy_sheet:
            details.append("NEGATIVE PROMPT · Chi tiết cần tránh\n" + render_prompt("visual-negative-" + kind))
            if not (job.get("custom_prompt") or (frame and frame.manual)):
                if excluded := location_bible.negative((scene or job).get("environment",{})):
                    details.append("Sai lệch địa danh cần tránh · "+excluded)
            if frame and (avoid := frame.negative(job.get("negative", ""))):
                details.append(avoid)
            elif job.get("negative"):
                details.append(job["negative"])
            if scene and (not for_review or job.get("prompt_format")==prompt_compiler.FORMAT or job.get("body_qa")):
                from . import anatomy
                details.append(anatomy.NEGATIVE)
            if not frame and scene and scene.get("source_scene_id"):
                details.append("Không xoắn cổ hay lưng, lệch khớp vai, thừa ngón, mọc tay hoặc dính người vào nền. "
                               "Không nhân đôi, đảo chủ đạo cụ, đổi phục trang, đảo trục hoặc để trống chỗ đang có người.")
            if negative := series_negative(language):
                details.append("Các chi tiết cần tránh thêm của bộ\n" + negative)
        details.append(render_prompt("visual-output"))
        if frame:
            mismatch = frame.check(scene, job, source, "\n\n".join(details[:boundary]), "\n\n".join(details[boundary:]),
                                   keep, extra, attachments, language, style=style, design=clues)
            if mismatch:
                # A single deterministic fallback, no retry and no extra provider call.
                original = self._image_request(plan, job, with_previous, for_review, False)
                original["compiler"] = dict(manual=frame.manual, fallback=True, notes=[], layers=[], phase="",
                    prior=frame.summary(job)["prior"],
                    warnings=[f"Không đối chiếu được {mismatch}. Giữ prompt gốc cho khung này."])
                return original
        prompt = "\n\n".join(details)
        revision_parts = [plan["script_hash"], prompt, references, job["file"], job["approved"],
                          job.get("image_basis"), job.get("needs_regeneration")]
        if visual_locks.director_locked(job):
            revision_parts.append("director_locked")
        revision = digest(json_text(revision_parts))
        return {
            "prompt": prompt, "references": references, "revision": revision, "keep": keep, "change": change,
            **({"compiler": frame.summary(job)} if frame else {}),
            **({"framePolicy":policy} if policy else {}),
            "visualExtra": extra, "emptyDescription": not bool(filter_positive(authored, language).strip()),
        }

    def export_job(self, job_id: str) -> Path:
        with self.store.lock(self.story_id):
            plan = self.plan()
            job = self.job(plan, job_id)
            if self.job_status(plan, job) in IMAGE_WAIT_STATES:
                raise StoryError("Duyệt mẫu nhân vật và bối cảnh trước khi xuất bộ tệp của khung.")
            request = self.image_request(plan, job)
            references = request["references"]
            manifest = {
                "story_id": self.story_id, "chapter": self.number,
                "job_id": job_id, "title": job["title"], "prompt": request["prompt"],
                "provider": "gemini-apps", "suggested_image_name": f"{job_id}.png",
                "references": [{"name": ref["name"], "version": ref["version"], "role": ref["role"],
                                "file": Path(ref["file"]).name} for ref in references if ref["file"]],
            }
            key = digest(json_text(manifest))[:12]
            folder = self.path / "gemini" / job_id / key
            for reference in (item for item in references if item["file"]):
                source = self.store.asset(reference["file"])
                target = folder / source.name
                if not target.exists():
                    write_bytes(target, source.read_bytes())
            write_bytes(folder / "prompt.txt", (request["prompt"] + "\n").encode("utf-8"))
            write_json(folder / "job.json", manifest)
            return folder

    def set_director_lock(self, tag, revision, locked):
        if type(locked) is not bool:
            raise StoryError("Chọn khóa hoặc mở khóa khung.")
        with self.store.image_lock(self.story_id):
            plan = self.plan()
            item = self.job(plan, tag)
            if item["kind"] != "shot" or not item["file"]:
                raise StoryError("Chỉ khóa được khung truyện đã có ảnh.")
            if self.image_request(plan, item)["revision"] != revision:
                raise StoryError("Khung vừa thay đổi. Tải lại trước khi khóa hoặc mở khóa.")
            if locked:
                if self.job_status(plan, item) != "Đã duyệt" or item.get("image_repair", {}).get("guard"):
                    raise StoryError("Hoàn tất kiểm định và duyệt ảnh trước khi khóa khung.")
                item["director_lock"] = item["file"]
            else:
                item.pop("director_lock", None)
                item.pop("sealed_by",None)
            write_json(self.path / "image-jobs.json", plan)

    def edit_image_prompt(self, job_id: str, prompt: str, *, expected_revision="") -> None:
        if not prompt.strip():
            raise StoryError("Prompt ảnh cần có nội dung.")
        with self.store.lock(self.story_id):
            plan = self.plan()
            job = self.job(plan, job_id)
            if expected_revision and self.image_request(plan, job)["revision"] != expected_revision:
                raise StoryError("Công việc ảnh vừa thay đổi. Nạp lại trước khi sửa.")
            value = prompt.strip()
            if self.image_prompt(plan, job) != value:
                if visual_locks.director_locked(job):
                    raise StoryError("Mở khóa khung trước khi sửa prompt.")
                self._keep_approved_sample(plan, job)
                path = image_prompt_file(self.path, plan["script_hash"], job_id)
                write_bytes(path, (value + "\n").encode("utf-8"))
                job.update(prompt=value, approved=False, custom_prompt=True)
                if job["file"]:
                    job["needs_regeneration"] = True
                write_json(self.path / "image-jobs.json", plan)

    def shot_brief(self, job_id):
        plan = self.plan()
        item = self.job(plan, job_id)
        scene = next((row for row in plan["scenes"] if row["scene_id"] == job_id), None)
        if not scene or not item.get("group"):
            raise StoryError("Chuẩn bị hình và bối cảnh theo Flow 2 trước khi lập storyboard.")
        background = plan["background_jobs"][plan["scene_groups"][item["group"]]["background"]]
        memory = scene.get("recall") or design_library.recall_options(self, [scene]).get(job_id, {})
        profiles = design_library.profiles(self)
        detected = visual_locks.detected_boards(scene, profiles)
        actors = dict.fromkeys(actor["character_id"] for actor in scene["cast"])
        return {
            "scene": job_id, "title": scene["title"], "shot": scene["shot"],
            "panel": scene.get("panel_role", design_library.inferred_panel(scene["shot"])),
            "landmarks": background.get("landmarks", []), "selectedLandmarks": scene.get("landmarks", []),
            "recall": memory, "useDesign": scene.get("design_active", False),
            "equipment": [{"id": design_library.prop_board_id(key, board), "name": profiles[key]["name"],
                           "label": design_library.BOARDS[board]} for key in actors if key in profiles
                          for board in design_library.PROP_BOARDS if board in profiles[key].get("boards", {})],
            "selectedEquipment": scene.get("equipment_boards", detected),
            "detectedEquipment": detected,
            "automaticEquipment": "equipment_boards" not in scene,
            "layout": item.get("layout_file", ""),
            "revision": self.image_request(plan, item)["revision"],
        }

    def save_shot_layout(self, job_id, revision, source):
        with self.store.lock(self.story_id):
            current = self.shot_brief(job_id)
            if revision != current["revision"]:
                raise StoryError("Khung vừa thay đổi. Mở lại storyboard.")
            plan = self.plan()
            item = self.job(plan, job_id)
            if visual_locks.director_locked(item):
                raise StoryError("Mở khóa khung trước khi thay phác thảo.")
            if source is None:
                item.pop("layout_file", None)
            else:
                try:
                    with Image.open(source) as image:
                        image.verify()
                except (OSError, Image.DecompressionBombError) as exc:
                    raise StoryError("Không mở được ảnh phác thảo.") from exc
                data = source.read_bytes()
                path = self.path / "assets" / f"layout-{job_id}-{digest(data)[:16]}{source.suffix.lower()}"
                write_bytes(path, data)
                item["layout_file"] = self.store.relative(path)
            write_json(self.path / "image-jobs.json", plan)

    def save_shot_brief(self, job_id, revision, *, shot, panel, landmarks, recall_id, recall_mode, use_design,
                        equipment=None):
        if panel not in {"wide", "regular", "detail"} or recall_mode not in {"", "redraw", "reuse", "independent"}:
            raise StoryError("Chọn tỷ lệ ô và cách thể hiện hồi tưởng hợp lệ.")
        with self.store.lock(self.story_id):
            current = self.shot_brief(job_id)
            if revision != current["revision"]:
                raise StoryError("Khung hoặc mẫu đã đổi. Mở lại storyboard trước khi lưu.")
            if visual_locks.director_locked(self.job(self.plan(), job_id)):
                raise StoryError("Mở khóa khung trước khi thay storyboard.")
            known = {row["id"] for row in current["landmarks"]}
            if not isinstance(landmarks, list) or any(not isinstance(key, str) or key not in known for key in landmarks):
                raise StoryError("Vật mốc tương tác phải thuộc mặt bằng đã lưu. Kiểm tra Dựng bối cảnh.")
            boards = {row["id"] for row in current["equipment"]}
            if equipment is not None and (not isinstance(equipment, list) or
                    any(not isinstance(key, str) or key not in boards for key in equipment)):
                raise StoryError("Chọn ảnh đạo cụ thuộc nhân vật trong khung.")
            memory = current["recall"]
            source = next((row for row in memory.get("options", []) if row["id"] == recall_id), None)
            if recall_mode in {"redraw", "reuse"} and not source:
                raise StoryError("Chọn khung nguồn của hồi tưởng.")
            plan = self.plan()
            item = self.job(plan, job_id)
            scene = next(row for row in plan["scenes"] if row["scene_id"] == job_id)
            scene.update(panel_role=panel, landmarks=list(dict.fromkeys(landmarks)), design_active=use_design)
            if equipment is None:
                scene.pop("equipment_boards", None)
            else:
                scene["equipment_boards"] = list(dict.fromkeys(equipment))
            if shot != scene["shot"]:
                scene.update(shot=shot, shot_override=shot)
                if plan.get("direction"):
                    scene.update(change=shot, camera=shot.splitlines()[0])
                    for person in scene["cast"]:
                        person.pop("blocking", None)
                    if item["file"]:
                        item.update(approved=False, needs_regeneration=True)
                item.update(prompt=shot, custom_prompt=True)
                path = image_prompt_file(self.path, plan["script_hash"], job_id)
                if path.is_file():
                    write_bytes(path, (shot + "\n").encode("utf-8"))
            if memory:
                scene["recall"] = {**memory, "selected": source["id"] if source else "", "mode": recall_mode}
            if use_design:
                known_profiles = design_library.profiles(self)
                active = plan.setdefault("character_designs", {})
                active.update({actor["character_id"]: known_profiles[actor["character_id"]]
                               for actor in scene["cast"] if actor["character_id"] in known_profiles})
            write_json(self.path / "image-jobs.json", plan)
        if source and recall_mode == "reuse":
            self.reuse_recall(job_id)

    def reuse_recall(self, job_id):
        plan = self.plan()
        scene = next(row for row in plan["scenes"] if row["scene_id"] == job_id)
        if scene.get("recall", {}).get("mode") != "reuse":
            return False
        source = design_library.selected_recall(scene)
        if not source or not self.store.asset(source["file"]).is_file():
            raise StoryError("Ảnh hồi tưởng đã duyệt không còn ở đường dẫn đã lưu.")
        item = self.job(plan, job_id)
        saved = self.import_image(job_id, self.store.asset(source["file"]), "hoi-tuong-da-duyet",
                                  expected_revision=self.image_request(plan, item)["revision"])
        fresh = self.plan()
        current = self.job(fresh, job_id)
        if self.store.asset(current["file"]) != saved or self.job_status(fresh, current) != "Chờ duyệt":
            raise StoryError("Ảnh hồi tưởng vừa thay đổi. Mở khung để chọn lại nguồn.")
        if not fresh.get("continuity"):
            self.approve_image(job_id, expected_revision=self.image_request(fresh, current)["revision"])
        return True

    def save_landmarks(self, tag, revision, lines):
        with self.store.lock(self.story_id):
            plan = self.plan()
            job = self.job(plan, tag)
            if job["kind"] != "background" or self.image_request(plan, job)["revision"] != revision:
                raise StoryError("Bối cảnh đã đổi. Mở lại trước khi lưu vật mốc.")
            entries = {}
            for line in lines.splitlines():
                label, separator, position = map(str.strip, line.partition("|"))
                if not label:
                    continue
                key = slug(label)
                if not separator or not position or not key or key in entries:
                    raise StoryError("Mỗi dòng gồm tên vật mốc riêng và vị trí, cách nhau bằng ký tự |.")
                entries[key] = {"id": key, "label": label[:120], "position": position[:500]}
            job["landmarks"] = list(entries.values())
            library = scene_art.background_library(self)
            if tag in library:
                library[tag]["landmarks"] = job["landmarks"]
                write_json(scene_art.library_file(self), library)
            write_json(self.path / "image-jobs.json", plan)

    def import_image(self, job_id: str, file: Path, origin: str, *, expected_revision: str = "",
                     with_previous=True, repair=None) -> Path:
        with self.store.image_lock(self.story_id):
            plan = self.plan()
            job = self.job(plan, job_id)
            if visual_locks.director_locked(job):
                raise StoryError("Mở khóa khung trước khi thay ảnh.")
            if self.job_status(plan, job) in IMAGE_WAIT_STATES:
                raise StoryError("Duyệt mẫu nhân vật và bối cảnh trước khi nhập khung.")
            if expected_revision and (self.image_request(plan, job, with_previous=with_previous)["revision"] != expected_revision or
                                      digest(json_text(self.script())) != plan["script_hash"]):
                raise StoryError("Cảnh, prompt hoặc ảnh mẫu vừa thay đổi. Nạp lại để chọn đúng bản ảnh.")
            try:
                with Image.open(file) as image:
                    format_name = image.format
                    image.load()
                    size = image.size
                    if image.getexif().get(274) in (5, 6, 7, 8):
                        size = size[::-1]
            except (OSError, UnidentifiedImageError, Image.DecompressionBombError) as exc:
                raise StoryError(f"Không mở được ảnh {file}.") from exc
            ext = {"PNG": "png", "JPEG": "jpg", "WEBP": "webp"}.get(format_name)
            if ext is None:
                raise StoryError("Hỗ trợ ảnh PNG, JPEG và WebP.")
            data = file.read_bytes()
            target = self.path / "assets" / f"{job_id}-{digest(data)[:12]}.{ext}"
            relative = self.store.relative(target)
            if not target.exists():
                write_bytes(target, data)
            if repair or job["file"] != relative or self.job_status(plan, job) == "Cần tạo lại":
                if job["file"] and job.get("group") and plan.get("direction"):
                    chain = plan["scene_groups"][job["group"]]["shots"]
                    following = chain[chain.index(job_id)+1:chain.index(job_id)+2]
                    following += [g["shots"][0] for g in plan["scene_groups"].values() if g.get("previous") == job_id]
                    for tag in following:
                        neighbor = self.job(plan,tag)
                        if neighbor.get("approved") and neighbor.get("image_basis")==self.shot_basis(plan,neighbor):
                            write_json(self.path/"studio"/"cuts"/(digest(tag)+".json"),
                                       dict(file=job["file"],basis=neighbor["image_basis"]))
                self._keep_approved_sample(plan, job)
                if repair and job["file"]:
                    attempts = job.get("image_repair", {}).get("auto_attempts", 0)
                    job["image_repair"] = {
                        "before": job["file"], "after": relative,
                        "original": repair.get("original") or job["file"],
                        "auto_attempts": attempts + 1 if repair.get("automatic") else 0,
                        "box": repair.get("box"),
                    }
                    if repair.get("guard"):
                        job["image_repair"]["guard"] = repair["guard"]
                elif not (repair is None and origin == "upscaled"):
                    job.pop("image_repair", None)
                authored = self.image_prompt(plan, job)
                if authored != job["prompt"]:
                    job.update(prompt=authored, custom_prompt=True)
                job.update(file=relative, origin=origin.strip() or "nhap-tep", approved=False, size=list(size))
                if job.get("variant_of"):
                    job["base_file"] = plan["references"][job["variant_of"]]["file"]
                if job["kind"] == "reference":
                    job["prompt_format"] = 2
                if job["kind"] == "shot" and origin != "upscaled":
                    job["prompt_format"] = prompt_compiler.FORMAT
                    if plan.get("direction"):
                        job["body_qa"] = 1
                if job["kind"] == "shot" and hasattr(self,"_frame_layout") and origin != "upscaled":
                    job["frame_composition"] = self._frame_layout
                if guidance := chapter_prompt(self.path, f"image-{job['kind']}"):
                    job["chapter_guidance"] = guidance
                else:
                    job.pop("chapter_guidance", None)
                job.pop("needs_regeneration", None)
                if job.get("group"):
                    row = next((s for s in plan["scenes"] if s["scene_id"]==job_id), {})
                    if origin != "upscaled" and row.get("environment") and "retained_space" in row and not (
                            job.get("custom_prompt") or row.get("shot_override")):
                        row["environment"].update(row.pop("retained_space"))
                        for line in row["lines"]:
                            line["environment"] = row["environment"]
                    if origin != "upscaled" and "retained_art" in row:
                        row["character_art"] = row.pop("retained_art")
                    job["image_basis"] = self.shot_basis(plan, job)
                elif job.get("base_id") and (base := self.background_base(plan, job)):
                    if job.get("view"):
                        job["view_source"] = base["file"]
                    else:
                        job["base"] = {key: base[key] for key in ("location", "variant", "version", "file")}
            write_json(self.path / "image-jobs.json", plan)
            return target

    def approve_image(self, job_id: str, *, expected_revision="", seal_by="") -> None:
        with self.store.image_lock(self.story_id):
            plan = self.plan()
            job = self.job(plan, job_id)
            if expected_revision and (self.image_request(plan, job)["revision"] != expected_revision
                                      or plan["script_hash"] != digest(json_text(self.script()))):
                raise StoryError("Công việc ảnh vừa thay đổi. Xem lại ảnh hiện tại trước khi duyệt.")
            status = self.job_status(plan, job)
            if status not in {"Chờ duyệt", "Đã duyệt"}:
                raise StoryError(f"Công việc {job_id} đang {status.lower()}.")
            self._mark_image_approved(plan, job)
            if seal_by and job["kind"]=="shot":
                from .continuity import seal
                seal(job,seal_by)
            write_json(self.path / "image-jobs.json", plan)

    def approve_image_batch(self, kind: str, revisions, *, excluded=()) -> int:
        with self.store.lock(self.story_id):
            plan = self.plan()
            if plan["script_hash"] != digest(json_text(self.script())):
                raise StoryError("Kịch bản vừa thay đổi. Duyệt kịch bản trước khi duyệt ảnh.")
            items = self.image_batch_items(plan, kind, revisions, "Chờ duyệt", excluded=excluded)
            for item in items:
                self._mark_image_approved(plan, item)
            write_json(self.path / "image-jobs.json", plan)
            return len(items)

    @staticmethod
    def _keep_approved_sample(plan: dict, job: dict) -> None:
        # Preserve the plan hash of the video built with the sample still in use.
        if job["kind"] == "reference" and job["approved"] and "approved_sample" not in job:
            active = plan["references"].get(job["character_id"])
            if active and active["file"] == job["file"]:
                job["approved_sample"] = dict(job)

    def _mark_image_approved(self, plan: dict, job: dict) -> None:
        if job["kind"] == "reference":
            key = job["character_id"]
            active = plan["references"].get(key)
            if active is None or active["file"] != job["file"]:
                prior = active or self.approved_references().get(key)
                if prior and prior["file"] and prior["file"] != job["file"]:
                    job["prior_sample"] = prior
                if job.get("variant_of"):
                    reference = dict(active, file=job["file"], origin=job["origin"], version=active["version"] + 1)
                else:
                    reference = self.store.add_reference(self.story_id, job["title"], job["file"], job["origin"])
                    design_library.mark_style(self, reference)
                    design_library.sync_plans(self, key, reference=reference)
                job.pop("approved_sample", None)
                if active is not None:
                    plan["references"][key] = reference
                    # Old plans have no image_basis. Mark only the frames that use this sample.
                    for shot in plan["jobs"]:
                        if key in shot["references"] and shot["file"] and not shot.get("group"):
                            shot.update(approved=False, needs_regeneration=True)
        elif job["kind"] == "background":
            if not job["approved"]:
                job["version"] = scene_art.approve_background(self, job, self.plan_style(plan))
        job["approved"] = True

    def handoff(self, plan: dict, approved: dict | None = None) -> dict:
        approved = approved if approved is not None else self.approved()
        continuity = {
            field: [{"segment_id": part["segment_id"], "text": text}
                    for part in approved["review"] for text in part[field]]
            for field in ("events", "open_threads", "revealed")
        }
        if "handoff_events" in approved:
            continuity["events"] = approved["handoff_events"]
        result = {
            **continuity,
            "states": plan["states"],
            "characters": [ref["name"] for ref in plan["references"].values()
                           if not any(j.get("variant_of") and j["character_id"] == ref["character_id"]
                                      for j in plan.get("jobs", []))],
            "references": list(plan["references"].values()),
        }
        if "scene_groups" in plan:
            result["backgrounds"] = [
                {key: plan["background_jobs"][tag][key] for key in ("id", "location", "variant", "file", "version")}
                for tag in self.active_background_ids(plan)
            ]
        return result

    def status(self) -> str:
        if not (self.path / "approved.json").exists():
            return "Chờ duyệt kịch bản" if (self.path / "script.json").exists() else "Chưa dựng"
        plan_path = self.path / "image-jobs.json"
        if not plan_path.exists():
            return "Chờ chuẩn bị hình"
        plan = read_json(plan_path)
        if plan["script_hash"] != self.approved()["script_hash"] or not self.style_matches(plan):
            return "Chờ chuẩn bị hình"
        if self.pending_images(plan):
            return "Chờ ảnh hoặc duyệt"
        published_path = self.path / "published.json"
        if published_path.exists():
            published = read_json(published_path)
            audio_path = self.path / "audio.json"
            audio_hash = digest(json_text(read_json(audio_path))) if audio_path.exists() else ""
            if (published["plan_hash"] == self.image_plan_hash(plan) and published["audio_hash"] == audio_hash
                    and self.store.asset(published["video"]).is_file()):
                return "Đã xuất video"
        return "Sẵn sàng ráp khi có giọng"
