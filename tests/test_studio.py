"""Studio regressions for resumable flows and draft handoff."""
from base64 import b64encode
from contextlib import contextmanager
from io import BytesIO
import json
import tempfile
import unittest
import wave
from pathlib import Path
from queue import Queue
from threading import Event
from types import SimpleNamespace
from unittest.mock import Mock, patch
from uuid import uuid4

from PIL import Image

from truyen_ai import image_review, media, scene_art, script_quality
from truyen_ai.agents import CodexTimeout
from truyen_ai.contracts import COMPILE_VISUALS, CONTRACTS
from truyen_ai.media import RATE, ffmpeg, import_audio
from truyen_ai.model_suggestions import QA_EFFORT, QA_MODEL
from truyen_ai.store import Store, StoryError, digest, json_text, read_json, write_json
from truyen_ai.studio import Studio
from truyen_ai.studio_jobs import StudioAgent
from truyen_ai.studio_previews import BatchPreview
from truyen_ai.studio_repairs import REPAIR_SCHEMA
from truyen_ai.studio_script_quality import ScriptAuditor
from truyen_ai.studio_flow import AI_ACTIONS, LEGACY_IMAGE_GATE, default_flow, ordered
from truyen_ai.studio_state import ChapterState
from truyen_ai.web_auth import ChatGPTLogin
from truyen_ai.work_control import WorkStopped


def script_finding(rule, field, quote, message, *, source="SCRIPT_LINE"):
    return {"scene": 1, "field": field, "rule_id": rule, "evidence_source": source,
            "evidence_quote": quote, "message": message, "fix_hint": "Sửa theo bằng chứng đã nêu."}


class SampleCodex:
    def __init__(self):
        self.requests = []
        self.review_event = "Mây đợi ở bến."

    def options(self, model, effort):
        return {"model": model or "fixture-model", "effort": effort or "low"}

    def status(self, *, refresh=False):
        return {"state": "signed-out"}

    def turn(self, prompt, options, *, schema=None, emit, **kwargs):
        self.requests.append((schema, prompt, options))
        if schema is None:
            return {"thread": kwargs.get("thread_id") or uuid4().hex, "text": "Phản hồi mẫu.",
                    "usage": {}, "model": options["model"]}
        if schema == CONTRACTS["read"]:
            result = {"events": [], "speakers": [], "uncertainties": []}
        elif schema == CONTRACTS["write"]:
            result = {"scenes": [{
                "title": "Bến sông", "location": "Bến", "timeline": "hien-tai",
                "narrative_mode": "hien-tai", "shot": "Mây ngồi bên bến.",
                "cast": [], "lines": [{
                    "speaker": "Mây", "listener": "", "text": "Tôi đợi ở đây.",
                    "kind": "ke", "emotion": "tu-nhien", "pause_ms": 200,
                }],
            }]}
        elif schema in (CONTRACTS["review"], script_quality.AUDIT):
            result = {"issues": [], "events": [self.review_event], "open_threads": [], "revealed": []}
        elif schema == image_review.SCORED_REVIEW_SCHEMA:
            if not kwargs["images"]:
                raise AssertionError("Visual check must inspect actual images")
            result = {"issues": [], "notes": [], "prompt": "", "edit_instruction_en": "", "suspect_asset_id": "",
                      "repair_scope": "NONE"}
        else:
            raise AssertionError("Unknown model request")
        emit(usage={"total": {"totalTokens": 16, "inputTokens": 12, "outputTokens": 4}})
        return {"text": json.dumps(result)}


# Wait on job events instead of polling the file-heavy Windows integration tests.
JOB_TIMEOUT = 60


class StudioTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.project = Path(__file__).resolve().parents[1]
        self.data = Path(self.temp.name)
        self.store = Store(self.project, self.data)
        self.story = "ben-song"
        self.store.add_story(self.story, "Bến sông")
        for number in (1, 2):
            self.store.add_chapter(self.story, number, f"Chương {number}", "Mây ngồi bên bến sông.")
        self.provider = SampleCodex()
        self.config = SimpleNamespace(codex="codex", timeout=10)
        self.studio = Studio(self.store, self.config, provider=self.provider)
        self.chapter = self.studio.chapter(self.story, 1)
        self.addCleanup(lambda: self.studio.jobs.shutdown(timeout=JOB_TIMEOUT))

    def background(self, scope="2", step="", *, next_chapter=False):
        started = self.studio.start_flow(self.story, 1, {"scope": scope, "step": step, "next": next_chapter})
        updated = self.wait_job(started)
        self.assertNotEqual("error", updated["state"], updated["message"])
        return updated

    def wait_job(self, started):
        jobs = self.studio.jobs
        with jobs.lock:
            finished = jobs.lock.wait_for(lambda: jobs.get(started["id"])["ended"] is not None, timeout=JOB_TIMEOUT)
            result = jobs.get(started["id"])
        self.assertTrue(finished, f"Studio timed out at {result['step']} · {result['message']}")
        return result

    def view(self):
        return self.studio.view(self.story, 1)

    def image(self, tag="s001"):
        return next(job for job in self.view()["images"] if job["id"] == tag)

    def test_chapter_view_caches_are_local_and_reflect_edits_on_return(self):
        from test_workflow import LocalAgentFixture
        self.chapter.runner = LocalAgentFixture()
        self.chapter.draft()
        self.chapter.approve()
        plan = self.chapter.prepare(local_prompts=True)
        source = self.data / "sample.png"
        Image.new("RGB", (160, 90), "blue").save(source)
        for tag in [*self.chapter.missing_references(plan), *self.chapter.active_background_ids(plan), "s001"]:
            self.chapter.import_image(tag, source, "fixture")
            self.chapter.approve_image(tag)
        expected = ChapterState(self.chapter)
        with patch.object(self.store, "asset", wraps=self.store.asset) as resolve:
            first = self.view()
            shot = self.chapter.job(expected.plan, "s001")
            paths = [call.args[0] for call in resolve.call_args_list]
            self.assertEqual(paths.count(shot["file"]), 1)
        self.assertEqual([row["imageRevision"] for row in first["images"]],
                         [row["imageRevision"] for row in expected.images])
        second = self.studio.view(self.story, 2)
        self.assertEqual(second["chapter"]["number"], 2)
        self.assertFalse(second["images"])
        self.chapter.edit_image_prompt("s001", "Nhìn từ bờ bên kia")
        updated = self.image()
        self.assertEqual(updated["prompt"], "Nhìn từ bờ bên kia")
        self.assertEqual(updated["status"], "Cần tạo lại")
        self.assertNotEqual(updated["imageRevision"],
                            next(row["imageRevision"] for row in first["images"] if row["id"] == "s001"))

    def approve_sets(self, source):
        for job in self.view()["images"]:
            if job["kind"] == "background" and job["status"] != "Đã duyệt":
                self.chapter.import_image(job["id"], source, "fixture")
                self.chapter.approve_image(job["id"])

    def configure(self, step, **values):
        flow = self.view()["flows"]["2"]
        node = next(node for node in flow["nodes"] if node["id"] == step)
        node.update(values)
        self.studio.set_flow(self.story, "2", flow)

    def test_phase_one_cluster_stops_at_content_handoff(self):
        waiting = self.studio.view(self.story, 2)
        self.assertEqual(1, waiting["awaitingHandoff"])
        with self.assertRaisesRegex(StoryError, "Chờ Chương 1 bàn giao"):
            self.studio.start_flow(self.story, 2, {"scope": "2", "step": "read", "contentOnly": True})
        with patch.object(self.studio, "_generate_image", side_effect=AssertionError("Image work was scheduled")) as generate:
            job = self.studio.clusters.start(self.story, {"firstChapter": 1, "lastChapter": 2, "contentOnly": True})
            result = self.wait_job(job)
            generate.assert_not_called()
        self.assertEqual("done", result["state"], result["message"])
        self.assertEqual("content-complete", result["phase"])
        self.assertTrue(result["contentOnly"])
        self.assertFalse((self.chapter.path / "image-jobs.json").exists())
        rows = self.studio.handoffs(self.story)
        self.assertEqual([1, 2], [row["chapter"] for row in rows])
        self.assertTrue(all(row["content"] and not row["render"] for row in rows))
        view = self.studio.view(self.story, 2)
        self.assertIsNone(view["awaitingHandoff"])
        self.assertEqual(["read", "write", "review", "approve-script"], view["contentSteps"])
        self.assertEqual(rows[0]["content"]["revision"], view["handoffSources"][0]["revision"])
        self.assertFalse(view["handoffSources"][0]["stale"])

    def test_phase_one_preserves_the_exact_handoff_used_by_a_later_chapter(self):
        job = self.studio.clusters.start(self.story, {"firstChapter": 1, "lastChapter": 2, "contentOnly": True})
        finished = self.wait_job(job)
        self.assertEqual("done", finished["state"], finished["message"])
        original = self.view()["narrativeHandoff"]
        self.assertTrue(any("Mây đợi ở bến." in request for _, request, _ in self.provider.requests))
        source = self.chapter.script()
        source["sections"][0]["scenes"][0]["lines"][0]["text"] = "Tôi sẽ rời bến."
        self.studio.update_script(self.chapter, source, original["script_hash"])
        self.chapter.approve_manually(digest(json_text(source)))
        edit = self.view()["scriptHistory"][0]
        self.assertEqual("edited", edit["outcome"])
        self.assertEqual({"section": "d001", "scene": 1, "field": "lines.1.text",
                          "before": "Tôi đợi ở đây.", "after": "Tôi sẽ rời bến."}, edit["changes"][0])
        latest = self.view()["narrativeHandoff"]
        self.assertNotEqual(original["revision"], latest["revision"])
        second = self.studio.view(self.story, 2)
        self.assertTrue(second["approved"])
        self.assertEqual([{
            "chapter": 1, "script_hash": original["script_hash"], "revision": original["revision"],
            "current_revision": latest["revision"], "stale": True,
        }], second["handoffSources"])
        self.assertEqual(original, self.store.handoff_version(self.story, 1, original["revision"]))
        with self.assertRaisesRegex(StoryError, "phiên bản bàn giao"):
            self.store.handoff_version(self.story, 1, "../approved")

    def test_v4_cluster_requires_a_consecutive_range(self):
        self.store.add_chapter(self.story, 4, "Chương 4", "Mây qua sông.")
        with self.assertRaisesRegex(StoryError, "Chương 3"):
            self.studio.clusters.start(self.story, {"firstChapter": 1, "lastChapter": 4})
        with patch.object(self.studio, "_auto_image_gate", return_value="Chờ duyệt ảnh."):
            result = self.wait_job(self.studio.clusters.start(self.story, {"firstChapter": 1, "lastChapter": 2}))
        self.assertEqual("waiting", result["state"], result["message"])
        self.assertEqual(["done", "done"], [row["content"] for row in result["chapters"]])
        self.assertTrue(self.studio.view(self.story, 2)["approved"])
        self.assertFalse(self.studio.view(self.story, 4)["reading"])
        self.assertEqual(5, result["automation"]["impactLimit"])
        reopened = Studio(self.store, self.config, provider=self.provider)
        self.assertEqual(result["id"], reopened.clusters.list(self.story)[0]["id"])

    def test_batch_preview_completion_retries_when_a_windows_reader_has_it_open(self):
        job = SimpleNamespace(id="fixture", result_saved=Mock())
        preview = BatchPreview(self.chapter, "write", "", job)
        busy = PermissionError("Reader has the preview open")
        busy.winerror = 32
        with patch.object(Path, "unlink", autospec=True, side_effect=[busy, None]) as unlink:
            preview.complete()
        self.assertEqual(2, unlink.call_count)
        job.result_saved.assert_called_once_with()

    def test_v4_cluster_publishes_next_range_while_production_is_busy(self):
        entered, release = Event(), Event()
        original = self.studio._execute

        def execute(run, job, *args, **kwargs):
            if run.number == 1 and kwargs.get("phase") == "visual-prep":
                entered.set()
                if not release.wait(JOB_TIMEOUT * 2):
                    raise StoryError("Test worker did not release production")
            return original(run, job, *args, **kwargs)

        with patch.object(self.studio, "_execute", side_effect=execute), \
                patch.object(self.studio, "_auto_image_gate", return_value="Chờ duyệt ảnh."):
            first = self.studio.clusters.start(self.story, {"firstChapter": 1, "lastChapter": 1})
            try:
                self.assertTrue(entered.wait(JOB_TIMEOUT), self.studio.jobs.get(first["id"]))
                with self.assertRaisesRegex(StoryError, "đã nằm trong"):
                    self.studio.clusters.start(self.story, {"firstChapter": 1, "lastChapter": 2})
                second = self.studio.clusters.start(self.story, {"firstChapter": 2, "lastChapter": 2})
                with self.studio.jobs.lock:
                    self.assertTrue(self.studio.jobs.lock.wait_for(lambda: self.studio.jobs.get(second["id"]).get("phase")
                                   == "queued-production", timeout=JOB_TIMEOUT), self.studio.jobs.get(second["id"]))
                self.assertTrue(self.studio.view(self.story, 2)["approved"])
                self.assertTrue(any("Mây đợi ở bến." in prompt for _, prompt, _ in self.provider.requests))
            finally:
                release.set()
            self.assertEqual("waiting", self.wait_job(first)["state"])
            self.assertEqual("waiting", self.wait_job(second)["state"])

    def test_v4_cluster_can_resume_saved_content_after_cancellation(self):
        entered = Event()
        original = self.studio._step

        def step(run, state, row, defaults, rows, job, instruction, requested):
            if run.number == 2 and row["action"] == "read":
                entered.set()
                job.cancel.wait(JOB_TIMEOUT * 2)
                job.checkpoint()
            return original(run, state, row, defaults, rows, job, instruction, requested)

        scope = {"firstChapter": 1, "lastChapter": 2}
        with patch.object(self.studio, "_step", side_effect=step):
            first = self.studio.clusters.start(self.story, scope)
            try:
                self.assertTrue(entered.wait(JOB_TIMEOUT), self.studio.jobs.get(first["id"]))
                self.store.add_chapter(self.story, 3, "Chương 3", "Mây rời bến.")
            finally:
                self.studio.jobs.control(self.story, 1, first["id"], "cancel")
            self.assertEqual("cancelled", self.wait_job(first)["state"])
            self.assertTrue(self.studio.jobs.shutdown(timeout=JOB_TIMEOUT))
        self.assertTrue(self.studio.view(self.story, 1)["approved"])
        reread = []

        def observe(run, state, row, *args):
            if row["action"] == "read":
                reread.append(run.number)
            return original(run, state, row, *args)

        with patch.object(self.studio, "_step", side_effect=observe), \
                patch.object(self.studio, "_auto_image_gate", return_value="Chờ duyệt ảnh."):
            resumed = self.wait_job(self.studio.clusters.start(self.story, scope))
        self.assertEqual("waiting", resumed["state"], resumed["message"])
        self.assertEqual([2], reread)

    def test_visual_queue_prepares_chapters_and_exports_in_parallel(self):
        image_chapters, prepared = [], []
        started_export, second_image = Event(), Event()
        def execute(run, job, *args, phase, **_):
            if phase == "visual-prep":
                prepared.append(run.number)
            if phase == "images":
                self.assertEqual([1, 2], prepared)
                image_chapters.append(run.number)
                job.progress("image", "s001", 1, 1, saved=True)
                if run.number == 2:
                    second_image.set()
                    self.assertTrue(started_export.wait(JOB_TIMEOUT))
            elif phase == "export" and run.number == 1:
                started_export.set()
                self.assertTrue(second_image.wait(JOB_TIMEOUT))
            return True

        with (
            patch.object(self.studio, "_execute", side_effect=execute),
        ):
            result = self.wait_job(self.studio.clusters.start(self.story, {"firstChapter": 1, "lastChapter": 2}))
        self.assertEqual("done", result["state"], result["message"])
        self.assertEqual([1, 2], image_chapters)
        self.assertEqual(["done", "done"], [row["images"] for row in result["chapters"]])
        self.assertEqual(["done", "done"], [row["production"] for row in result["chapters"]])
        self.assertEqual([1, 1], [row["imageProgress"]["completed"] for row in result["chapters"]])

    def test_v4_visual_queue_sets_aside_a_chapter_that_needs_review(self):
        published = []

        def execute(run, job, *args, phase, **_):
            if phase == "images" and run.number == 1:
                job.update(state="waiting", message="Cần duyệt s001.")
                return False
            if phase == "export":
                published.append(run.number)
            return True

        with (
            patch.object(self.studio, "_execute", side_effect=execute),
        ):
            result = self.wait_job(self.studio.clusters.start(self.story, {"firstChapter": 1, "lastChapter": 2}))
        self.assertEqual("waiting", result["state"])
        self.assertIn("Chương 1", result["message"])
        self.assertEqual(["waiting", "done"], [row["images"] for row in result["chapters"]])
        self.assertEqual([2], published)

    def test_cluster_image_phase_can_attach_assets_approved_after_storyboard_prep(self):
        chapter = self.studio.chapter(self.story, 2)
        folder = self.store.story_dir(self.story)
        sample_path = folder / "sample.png"
        Image.new("RGB", (128, 128)).save(sample_path)
        sample_path = self.store.relative(sample_path)
        style = chapter.story["style"]
        background_id = scene_art.background_id("Bến", "", style)
        background = chapter.new_job(background_id, "background", "Bến", "Nền bến", [])
        background.update(location="Bến", variant="", version=0)
        character = self.store.add_reference(self.story, "Mây", sample_path, "fixture")
        key = character["character_id"]
        sample = chapter.new_job(f"ref-{key}", "reference", "Mây", "Tờ mẫu Mây", [], key)
        local_draft = chapter.new_job("ref-draft", "reference", "Mây", "Sửa mẫu Mây", [], key)
        local_draft.update(file=sample_path, custom_prompt=True)
        revision = "a" * 64
        plan = {"script_hash": revision, "style": style, "references": {key: {**character, "file": ""}},
                "jobs": [sample, local_draft], "background_jobs": {background_id: background},
                "scene_groups": {"canh-s001": {"background": background_id}}}
        write_json(chapter.path / "approved.json", {"script_hash": revision})
        write_json(chapter.path / "image-jobs.json", plan)
        scene_art.approve_background(self.chapter, {**background, "file": sample_path, "origin": "fixture"}, style)

        self.assertEqual(2, chapter.inherit_ready_visuals())
        updated = chapter.plan()
        self.assertEqual([], chapter.missing_references(updated))
        self.assertEqual(sample_path, updated["references"][key]["file"])
        self.assertTrue(updated["background_jobs"][background_id]["approved"])
        self.assertEqual(local_draft, updated["jobs"][1])
        self.assertEqual(0, chapter.inherit_ready_visuals())

    def test_gemini_read_uses_its_saved_model_independently_of_codex_choices(self):
        chosen = "gemini-test-reading"

        class Reader:
            name, label = "gemini", "Gemini fixture"

            def options(reader, model):
                self.assertEqual(chosen, model)
                return {"model": model, "provider": "gemini"}

            def turn(reader, prompt, options, **kwargs):
                self.assertEqual(CONTRACTS["read-batch"], kwargs["schema"])
                payload = json.loads(prompt.rsplit("\nDữ liệu\n", 1)[1])
                return {"model": options["model"], "text": json.dumps({"sections": [
                    {"segment_id": part["segment_id"], "facts": {"events": [], "speakers": [], "uncertainties": []}}
                    for part in payload["segments"]
                ]})}

        self.studio.gemini = Reader()
        self.configure("read", settings={"provider": "gemini", "model": chosen, "effort": "high"})
        options = self.view()["steps"]["2"][0]["settings"]
        self.assertEqual({"provider": "gemini", "geminiModel": chosen}, options)
        job = self.wait_job(self.studio.start_flow(self.story, 1, {
            "step": "read", "settings": {"model": "codex-chat", "effort": "high"},
        }))
        self.assertEqual("done", job["state"], job["message"])
        self.assertEqual([chosen], job["stepRuns"]["2:read"]["models"])
        self.assertFalse(self.provider.requests)

    def test_storyboard_reuses_saved_layout_after_model_change_when_inputs_match(self):
        saved_options = {"model": "previous-model", "effort": "xhigh"}
        current_options = {"model": "current-model", "effort": "high"}
        scripts = self.chapter.path / "studio"
        write_json(scripts / "runs" / "previous.json", {"defaults": saved_options,
                    "flows": {"2": {"nodes": [{"action": "art", "settings": {}}]}}})
        schema = CONTRACTS["scene-art-dual"]
        result = {"openings": [{"shot": "s001", "variant": "ben", "layout": "Bến vắng", "staging": "Đặt cây phía trái.",
                               "layout_en": "The tree is on the left."}]}
        request = "Bố trí bến theo sơ đồ và mốc đã duyệt."
        key = digest(json_text(["codex", schema, request, saved_options]))[:20]
        path = scripts / "cache" / f"scene-art-s001-{key}.json"
        write_json(path, result)
        job = Mock()
        agent = StudioAgent(self.project, path.parent, self.provider, current_options, "", job, 10,
                            layout_cache_options=self.studio._layout_cache_options(self.chapter))
        check = Mock()
        self.assertEqual(result, agent.request("scene-art", "s001", schema, request, "Bố trí", check=check))
        check.assert_called_once_with(result)
        job.codex_turn.assert_not_called()
        job.cache_hit.assert_called_once()

        other = StudioAgent(self.project, path.parent, self.provider, current_options, "", job, 10)
        self.assertEqual(result, other.request("scene-art", "s001", schema, request, "Bố trí"))
        job.codex_turn.assert_not_called()
        job.codex_turn.return_value = {"text": json.dumps(result)}
        other.request("scene-art", "s001", schema, request + " Thêm mốc từ hồ sơ.", "Bố trí")
        self.assertEqual(current_options, job.codex_turn.call_args.args[2])

    def finalize_artifacts(self):
        self.studio.confirm(self.chapter, "2", "approve-script")
        self.assertEqual("create-sets", self.background("1")["step"])
        source = self.data / "art.png"
        Image.new("RGB", (160, 90), "#234251").save(source)
        self.approve_sets(source)
        self.chapter.import_image("s001", source, "fixture")
        self.chapter.approve_image("s001")
        speech = self.data / "voice.wav"
        with wave.open(str(speech), "wb") as file:
            file.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
            file.writeframes(b"\0" * (RATE // 2))
        import_audio(self.chapter, "s001-l01", speech)

    def test_flow_resumes_at_review_and_publishes_only_the_current_candidate(self):
        self.configure("write", description="Giữ câu ngắn", prompt="Thử mô tả bến.", settings={
            "model": "writing-model", "effort": "medium",
        })
        self.configure("voice", settings={"voiceMode": "manual"})
        first = self.background("1")
        self.assertEqual(("waiting", "1", "2", "approve-script"),
                         (first["state"], first["rootScope"], first["scope"], first["step"]))
        self.assertEqual(48, first["usage"]["totalTokens"])
        self.assertEqual(first["flowVersions"]["2"], self.view()["flows"]["2"]["version"])
        _, prompt, model = self.provider.requests[1]
        self.assertIn("Giữ câu ngắn", prompt)
        self.assertIn("Thử mô tả bến.", prompt)
        self.assertEqual({"model": "writing-model", "effort": "medium"}, model)

        self.studio = Studio(Store(self.project, self.data), self.config, provider=self.provider)
        self.assertEqual("approve-script", self.view()["flowJob"]["step"])
        self.finalize_artifacts()
        self.assertEqual("approve-video", self.background("1")["step"])
        self.assertFalse((self.chapter.path / "published.json").exists())
        first_candidate = self.view()["candidateRevision"]
        with self.assertRaisesRegex(StoryError, "Bản xem vừa thay đổi"):
            self.studio.confirm(self.chapter, "2", "approve-video", revision="outdated")
        self.studio.confirm(self.chapter, "2", "approve-video", revision=first_candidate)

        published = read_json(self.chapter.path / "published.json")
        self.provider.review_event = "Mây đợi thuyền qua."
        self.configure("review", prompt="Cập nhật diễn biến.")
        self.background(step="review")
        self.studio.confirm(self.chapter, "2", "approve-script")
        self.assertEqual("approve-video", self.background("1")["step"])
        updated = self.view()
        self.assertNotEqual(first_candidate, updated["candidateRevision"])
        self.assertEqual("preview", updated["videos"][0]["state"])
        self.assertEqual(published, read_json(self.chapter.path / "published.json"))
        self.studio.confirm(self.chapter, "2", "approve-video", revision=updated["candidateRevision"])
        self.assertEqual(published["video"], read_json(self.chapter.path / "published.json")["video"])
        following = self.background("1", next_chapter=True)
        self.assertEqual(2, following["chapter"])
        self.assertIn("Mây đợi thuyền qua.", self.provider.requests[-3][1])

    def test_editing_writer_in_legacy_chapter_reopens_reading(self):
        self.background(step="read")
        self.background(step="write")
        self.background(step="review")
        (self.chapter.path / "reading.json").unlink()
        (self.chapter.path / "studio" / "steps.json").unlink()
        self.assertEqual("done", self.view()["steps"]["2"][0]["status"])
        self.configure("write", prompt="Viết lại lời kể cho đoạn mở.")
        rows = self.view()["steps"]["2"]
        self.assertEqual(("ready", "blocked"), (rows[0]["status"], rows[1]["status"]))
        self.assertEqual("approve-script", self.background()["step"])
        self.assertTrue((self.chapter.path / "reading.json").is_file())

    def test_saving_script_reopens_review_and_checks_revision(self):
        self.background()
        self.studio.confirm(self.chapter, "2", "approve-script")
        before = self.view()
        script = read_json(self.chapter.path / "script.json")
        line = script["sections"][0]["scenes"][0]["lines"][0]
        line["text"] = "Tôi đã chờ từ lúc trời còn tối."
        revision = before["scriptRevision"]

        self.assertTrue(self.studio.update_script(self.chapter, script, revision))
        current = self.view()
        statuses = {node["action"]: node["status"] for node in current["steps"]["2"]}
        self.assertEqual(("ready", "blocked"), (statuses["review"], statuses["approve-script"]))
        self.assertFalse(current["approved"])
        self.assertFalse(self.studio.update_script(self.chapter, script, current["scriptRevision"]))
        self.assertEqual(before["script"], read_json(
            self.chapter.path / "versions" / f"script-{revision[:12]}.json"
        ))
        with self.assertRaisesRegex(StoryError, "Kịch bản đã thay đổi"):
            self.studio.update_script(self.chapter, before["script"], revision)
        self.background(step="review")
        self.assertIn(line["text"], self.provider.requests[-1][1])
        self.studio.confirm(self.chapter, "2", "approve-script")
        self.assertTrue(self.view()["approved"])

    def test_replacing_source_reopens_reading_and_preserves_published_video(self):
        self.configure("voice", settings={"voiceMode": "manual"})
        self.background()
        self.finalize_artifacts()
        self.background()
        self.studio.confirm(self.chapter, "2", "approve-video")
        before = self.view()
        published = read_json(self.chapter.path / "published.json")
        revision = before["sourceRevision"]
        source = "Mây sang cầu vào buổi chiều."

        self.assertFalse(self.studio.update_source(self.chapter, before["source"], revision))
        self.assertTrue(self.studio.update_source(self.chapter, source, revision))
        current = self.view()
        self.assertEqual(source + "\n", current["source"])
        self.assertEqual(("ready", "blocked"), tuple(node["status"] for node in current["steps"]["2"][:2]))
        self.assertIsNone(current["script"])
        self.assertIsNone(current["flowJob"])
        self.assertFalse(current["approved"])
        self.assertEqual(published, read_json(self.chapter.path / "published.json"))
        self.assertEqual(before["videos"][0]["video"], current["videos"][0]["video"])
        old = next((self.chapter.path / "versions").glob(f"source-{revision[:12]}-*"))
        self.assertEqual(before["source"], (old / "source.txt").read_text(encoding="utf-8"))
        self.assertEqual(before["script"], read_json(old / "script.json"))
        self.assertTrue((old / "audio.json").is_file())
        with self.assertRaisesRegex(StoryError, "Văn bản đã thay đổi"):
            self.studio.update_source(self.chapter, "Nguồn cũ.", revision)
        self.background(step="read")
        self.assertIn(source, self.provider.requests[-1][1])

    def test_edited_legacy_script_survives_rerunning_an_earlier_step(self):
        self.background()
        self.studio.confirm(self.chapter, "2", "approve-script")
        (self.chapter.path / "reading.json").unlink()
        (self.chapter.path / "studio" / "steps.json").unlink()
        self.configure("read", prompt="Bổ sung bối cảnh của cảnh mở.")

        view = self.view()
        edited = "Tôi nhìn thuyền từ bên kia bến."
        script = view["script"]
        script["sections"][0]["scenes"][0]["lines"][0]["text"] = edited
        self.assertTrue(self.studio.update_script(self.chapter, script, view["scriptRevision"]))
        self.provider.requests.clear()
        self.assertEqual("approve-script", self.background()["step"])
        self.assertEqual([CONTRACTS["read"], CONTRACTS["review"]],
                         [request[0] for request in self.provider.requests])
        self.assertIn(edited, self.provider.requests[-1][1])
        self.assertEqual(script, self.view()["script"])

        self.background(step="write")
        self.assertNotEqual(script, self.view()["script"])

    def test_trash_restore_and_reuse_the_original_project_code(self):
        self.store.add_reference(self.story, "Mây", "stories/ben-song/anh.png", "fixture")
        original = self.chapter.source()
        self.studio.trash_project(self.story)
        self.assertEqual([], self.store.stories())
        self.assertEqual(original, self.chapter.source())
        with self.assertRaisesRegex(StoryError, "Chưa có bộ"):
            self.studio.view(self.story, 1)
        row = self.store.trashed_stories()[0]
        self.assertEqual((self.story, 2), (row["id"], row["chapters"]))
        duplicate = self.store.add_story(self.story, "Bến sông")
        self.assertEqual("ben-song-2", duplicate)
        self.store.add_story("ben-phu", "BẾN SÔNG (2)")
        restored = self.studio.restore_project(self.story, row["deleted_at"])
        self.assertEqual({"id": self.story, "title": "Bến sông (3)"}, restored)
        self.assertEqual(original, self.view()["source"])

        self.studio.trash_project(self.story)
        deleted_at = self.store.trashed_stories()[0]["deleted_at"]
        with self.assertRaisesRegex(StoryError, "đã thay đổi"):
            self.studio.purge_project(self.story, row["deleted_at"])
        self.studio.purge_project(self.story, deleted_at)
        self.assertFalse(self.chapter.path.exists())
        self.assertEqual([], self.store.chapters(self.story))
        self.assertEqual({}, self.store.references(self.story))
        self.assertEqual(self.story, self.store.add_story(self.story, "Bến sông"))
        self.assertEqual([], self.store.chapters(self.story))
        self.assertEqual([], self.store.trashed_stories())

    def test_style_change_reopens_art_but_preserves_the_script(self):
        self.studio.set_style(self.story, "Tranh mực")
        self.background()
        self.studio.confirm(self.chapter, "2", "approve-script")
        self.assertEqual("create-sets", self.background()["step"])
        original = self.view()
        old_prompt = self.image()["detailedPrompt"]
        self.assertIn("Tranh mực", old_prompt)

        self.studio.set_style(self.story, "Tranh giấy cắt")
        updated = self.view()
        states = {row["id"]: row["status"] for row in updated["steps"]["2"]}
        self.assertEqual(("done", "done", "done", "ready", "blocked"),
                         tuple(states[key] for key in ("read", "write", "review", "art", "gemini")))
        self.assertEqual(original["script"], updated["script"])
        self.assertTrue(updated["approved"])
        self.assertEqual("create-sets", self.background()["step"])
        self.assertIn("Tranh giấy cắt", self.image()["detailedPrompt"])

    def test_metadata_keeps_completed_steps_and_their_original_models(self):
        # A blocked step can be configured before any of its inputs exist.
        self.assertEqual("blocked", self.view()["steps"]["2"][1]["status"])
        self.configure("write", prompt="Biên tập rõ người nói.", settings={"model": "first-model"})
        self.background()
        completed = self.view()["steps"]["2"]
        first_log = completed[1]["lastRun"]
        self.assertEqual(["first-model"], first_log["models"])
        self.assertGreaterEqual(first_log["ended"], first_log["started"])
        self.assertGreater(first_log["usage"]["inputTokens"], 0)

        self.configure("write", title="Biên kịch mới", note="Nhãn tham khảo", settings={"model": "future-model"})
        self.studio.set_defaults(self.story, {"model": "other-default", "effort": "medium"})
        reopened = self.view()["steps"]["2"]
        self.assertEqual([row["status"] for row in completed], [row["status"] for row in reopened])
        self.assertEqual(first_log, reopened[1]["lastRun"])
        self.assertEqual("future-model", reopened[1]["settings"]["model"])

        self.configure("write", prompt="Thêm lời bình về con thuyền.")
        updated = self.view()["steps"]["2"]
        self.assertEqual(("done", "ready", "blocked"), tuple(row["status"] for row in updated[:3]))
        self.assertEqual(first_log, updated[1]["lastRun"])

    def test_configuration_saved_during_reading_applies_to_the_next_step(self):
        original = self.provider.turn
        entered, release = Event(), Event()

        def pause_reading(prompt, options, *, schema=None, **kwargs):
            if schema == CONTRACTS["read"]:
                entered.set()
                if not release.wait(JOB_TIMEOUT * 2):
                    raise AssertionError("Reading was not released")
            return original(prompt, options, schema=schema, **kwargs)

        self.provider.turn = pause_reading
        started = self.studio.start_flow(self.story, 1, {"scope": "2"})
        try:
            self.assertTrue(entered.wait(JOB_TIMEOUT))
            with self.assertRaisesRegex(StoryError, "đang chạy"):
                self.studio.trash_project(self.story)
            self.configure("write", prompt="Dùng chỉ dẫn vừa được lưu.")
        finally:
            release.set()
        self.assertEqual("waiting", self.wait_job(started)["state"])
        written = next(prompt for schema, prompt, _ in self.provider.requests if schema == CONTRACTS["write"])
        self.assertIn("Dùng chỉ dẫn vừa được lưu.", written)

    def test_writing_preview_can_pause_edit_and_resume_without_rewriting_saved_input(self):
        self.chapter.update_source("Mây đợi. " * 120, digest(self.chapter.source()))
        with self.store.lock(self.story):
            self.assertEqual(3, len(self.chapter._chunk_source(400, 4)))
        self.background(step="read")
        entered, release = Event(), Event()
        original_turn = self.provider.turn
        calls = []

        def write(prompt, options, *, schema=None, emit, **kwargs):
            if schema == CONTRACTS["write"]:
                payload = json.loads(prompt.rsplit("\n\nDữ liệu\n", 1)[1])
                calls.append(payload)
                if len(calls) == 2:
                    entered.set()
                    self.assertTrue(release.wait(JOB_TIMEOUT * 2))
            return original_turn(prompt, options, schema=schema, emit=emit, **kwargs)

        self.provider.turn = write
        job = self.studio.start_flow(self.story, 1, {"scope": "2", "step": "write", "instruction": "Giữ lời kể ngắn."})
        try:
            self.assertTrue(entered.wait(JOB_TIMEOUT))
            current = self.view()
            preview = current["batchPreviews"]["write"]
            self.assertEqual(["d001"], [row["segment_id"] for row in preview["sections"]])
            self.assertIsNone(current["script"])
            self.store.add_chapter(self.story, 3, "Chương mới", "Gió quay lại.")
            self.assertEqual(3, len(self.store.chapters(self.story)))
            self.assertEqual("pause", self.studio.jobs.control(self.story, 1, job["id"], "pause")["stopRequested"])
        finally:
            release.set()
        paused = self.wait_job(job)
        self.assertEqual("paused", paused["state"])
        self.assertEqual("paused", paused["stepRuns"]["2:write"]["state"])
        self.studio = Studio(self.store, self.config, provider=self.provider)
        preview = self.view()["batchPreviews"]["write"]
        self.assertEqual(["d001", "d002"], [row["segment_id"] for row in preview["sections"]])
        preview["sections"][0]["scenes"][0]["lines"][0]["text"] = "Tôi sẽ sang bờ bên kia."
        self.assertTrue(self.studio.update_script_preview(self.chapter, {"sections": preview["sections"]}, preview["revision"]))
        with self.assertRaisesRegex(StoryError, "Bản xem kịch bản đã đổi"):
            self.studio.update_script_preview(self.chapter, {"sections": preview["sections"]}, preview["revision"])
        resumed = self.studio.start_flow(self.story, 1, {"scope": "2", "resumeJob": job["id"]})
        self.assertEqual("done", self.wait_job(resumed)["state"])
        result = self.view()
        self.assertEqual(["d001", "d002", "d002", "d003"], [entry["segment_id"] for entry in calls])
        self.assertEqual("Tôi sẽ sang bờ bên kia.", calls[2]["previous_scene"]["edited_scenes"][0]["lines"][0]["text"])
        self.assertEqual("Tôi sẽ sang bờ bên kia.", result["script"]["sections"][0]["scenes"][0]["lines"][0]["text"])
        self.assertFalse(result["batchPreviews"])

    def test_cancel_codex_requests_interrupt_without_timeout_retry(self):
        provider = ChatGPTLogin("unused", self.data)
        provider._start = lambda: None
        cancel = Event()
        calls = []

        def send(method, params, **kwargs):
            calls.append(method)
            if method == "thread/start":
                return {"thread": {"id": "thread"}}
            if method == "turn/start":
                cancel.set()
                return {"turn": {"id": "turn"}}
            if method == "turn/interrupt":
                self.assertEqual({"threadId": "thread", "turnId": "turn"}, params)
                provider.turns["thread"].put({"method": "turn/completed", "params": {"turn": {
                    "id": "turn", "status": "interrupted",
                }}})
            return {}

        provider._request = send
        with self.assertRaises(WorkStopped):
            provider.turn("Dừng lượt mẫu", {}, cancel=cancel, timeout=2)
        self.assertEqual(1, calls.count("turn/start"))
        self.assertEqual(1, calls.count("turn/interrupt"))

    def test_video_trash_restores_multiple_versions_without_resetting_handoff(self):
        self.background()
        self.finalize_artifacts()
        self.assertEqual("approve-video", self.background()["step"])
        self.studio.confirm(self.chapter, "2", "approve-video", revision=self.view()["candidateRevision"])
        latest, = self.studio.videos(self.story)
        tag = "a" * 16
        old = self.store.chapter_dir(self.story, 2) / "renders" / tag / "chuong.mp4"
        old.parent.mkdir(parents=True)
        old.write_bytes(b"fixture")
        keys = [f"1:{latest['id']}", f"2:{tag}"]
        with self.assertRaises(StoryError):
            self.studio.update_video_trash(self.story, keys + ["2:" + "f" * 16])
        self.assertEqual(2, len(self.studio.videos(self.story)))
        self.assertEqual(2, self.studio.update_video_trash(self.story, keys))
        self.assertEqual([], self.studio.videos(self.story))
        self.assertTrue(self.view()["handoff"])
        self.assertTrue(all(row["status"] == "done" for row in self.view()["steps"]["2"]))
        self.assertEqual(set(keys), {f"{row['chapter']}:{row['id']}" for row in self.studio.trashed_videos()})
        reopened = Studio(self.store, self.config, provider=self.provider)
        self.assertEqual(2, reopened.update_video_trash(self.story, keys, restore=True))
        self.assertEqual(2, len(reopened.videos(self.story)))
        self.assertEqual([], reopened.trashed_videos())

    def test_separate_chats_preserve_context_and_delete_the_selected_history(self):
        chats_dir = self.chapter.path / "studio"
        write_json(chats_dir / "chat.json", {"thread": "old-codex-thread", "messages": [], "totals": {}})
        self.assertEqual("legacy", self.view()["chatId"])
        first = self.studio.create_chat(self.chapter)["id"]
        other = self.studio.create_chat(self.chapter)["id"]
        begin = self.studio.start_chat
        first_job = self.wait_job(begin(self.chapter, {"chatId": first, "message": "Phân tích đoạn mở."}))
        self.assertEqual("done", first_job["state"])
        thread = read_json(chats_dir / "chats" / f"{first}.json")["thread"]
        self.assertEqual("done", self.wait_job(begin(self.chapter, {"chatId": first, "message": "Nói rõ hơn."}))["state"])
        self.assertEqual(thread, read_json(chats_dir / "chats" / f"{first}.json")["thread"])
        self.assertEqual("done", self.wait_job(begin(self.chapter, {"chatId": other, "message": "Xem lời thoại."}))["state"])
        self.assertNotEqual(thread, read_json(chats_dir / "chats" / f"{other}.json")["thread"])
        self.assertEqual("Phân tích đoạn mở.", self.studio.view(self.story, 1, first)["chat"][0]["text"])
        self.studio.delete_chat(self.chapter, first)
        self.assertEqual({other, "legacy"}, {row["id"] for row in self.view()["chats"]})
        self.assertFalse((chats_dir / "chats" / f"{first}.json").exists())
        self.assertEqual("Xem lời thoại.", self.studio.view(self.story, 1, other)["chat"][0]["text"])

    def test_codex_retries_only_a_confirmed_timeout_and_keeps_the_step_log(self):
        original = self.provider.turn
        attempts = []

        def once(prompt, options, **kwargs):
            attempts.append(options)
            if len(attempts) == 1:
                raise CodexTimeout("Codex hết thời gian chờ.")
            return original(prompt, options, **kwargs)

        self.provider.turn = once
        completed = self.background(step="read")
        self.assertEqual(2, len(attempts))
        report = self.view()["steps"]["2"][0]["lastRun"]
        self.assertEqual(completed["id"], report["job"])
        self.assertTrue(any("Tự động thử lại" in entry["text"] for entry in report["logs"]))

        def other_error(*args, **kwargs):
            attempts.append(kwargs)
            raise StoryError("Hạn mức Codex đã hết.")

        self.provider.turn = other_error
        self.configure("read", prompt="Phân biệt người kể và người nói.")
        failed = self.wait_job(self.studio.start_flow(self.story, 1, {"scope": "2", "step": "read"}))
        self.assertEqual("error", failed["state"])
        self.assertEqual(3, len(attempts))
        self.assertEqual("Hạn mức Codex đã hết.", self.view()["steps"]["2"][0]["lastRun"]["message"])

    def test_older_step_records_are_preserved_across_model_changes(self):
        self.background()
        path = self.chapter.path / "studio" / "steps.json"
        records = read_json(path)
        revisions = {}
        for step in ordered(self.view()["flows"]["2"]["nodes"]):
            old_mark = digest(json_text({
                "node": step, "after": [revisions[key] for key in step["after"]],
                "defaults": {"model": "older-model"} if step["action"] in AI_ACTIONS and step["id"] != "art" else {},
            }))[:16]
            record = records.get("2:" + step["id"])
            if record:
                record.pop("format")
                record["mark"] = old_mark
            revisions[step["id"]] = digest(json_text([old_mark, record["job"] if record else None]))[:16]
        write_json(path, records)
        write_json(self.store.story_dir(self.story) / "studio" / "settings.json", {"model": "older-model"})
        self.assertEqual(["done"] * 3, [row["status"] for row in self.view()["steps"]["2"][:3]])
        self.studio.set_defaults(self.story, {"model": "newer-model"})
        self.assertEqual(["done"] * 3, [row["status"] for row in self.view()["steps"]["2"][:3]])

    def test_app_server_timeout_is_retryable_when_codex_confirms_interrupt(self):
        notifications = Queue()
        provider = ChatGPTLogin("unused")
        calls = []

        def request(method, params, **kwargs):
            calls.append(method)
            if method == "turn/start":
                return {"turn": {"id": "turn-test"}}
            notifications.put({"method": "turn/completed", "params": {
                "turn": {"id": "turn-test", "status": "interrupted"},
            }})
            return {}

        provider._request = request
        with self.assertRaises(CodexTimeout):
            provider._run_turn(notifications, "thread-test", "Nội dung", {}, None, lambda **kwargs: None, 0)
        self.assertEqual(["turn/start", "turn/interrupt"], calls)

    def test_script_approval_with_errors_requires_the_review_that_was_seen(self):
        self.background()
        path = self.chapter.path / "review.json"
        review = read_json(path)
        issue = {"scene": 1, "severity": "error", "message": "Cần sửa lời của nhân vật."}
        review["sections"][0]["issues"] = [issue]
        write_json(path, review)
        shown = self.view()
        approve = self.studio.confirm
        with self.assertRaisesRegex(StoryError, "Còn 1 lỗi"):
            approve(self.chapter, "2", "approve-script", review_revision=shown["reviewRevision"])
        with self.assertRaisesRegex(StoryError, "Mở báo cáo hiện tại"):
            approve(self.chapter, "2", "approve-script", accept_errors=True)
        self.assertFalse(self.view()["approved"])

        issue["message"] = "Cần sửa lời của người kể."
        write_json(path, review)
        with self.assertRaisesRegex(StoryError, "Báo cáo kiểm định vừa thay đổi"):
            approve(self.chapter, "2", "approve-script", review_revision=shown["reviewRevision"], accept_errors=True)
        self.assertFalse(self.view()["approved"])

        approve(self.chapter, "2", "approve-script", review_revision=self.view()["reviewRevision"], accept_errors=True)
        current = self.view()
        self.assertTrue(current["approved"])
        steps = {row["id"]: row for row in current["steps"]["2"]}
        self.assertEqual("ready", steps["art"]["status"])
        self.assertIn("chấp nhận 1 lỗi", steps["approve-script"]["lastRun"]["message"])

    def test_script_repairs_select_scenes_and_keep_the_users_edited_text(self):
        self.background()
        path = self.chapter.path / "review.json"
        report = read_json(path)
        report["sections"][0]["issues"] = [
            {"scene": 1, "severity": "error", "message": "Cần làm rõ người kể."},
            {"scene": 1, "severity": "warning", "message": "Xem lại nhịp đọc."},
        ]
        write_json(path, report)
        shown = self.view()
        review_revision = shown["reviewRevision"]
        original = shown["script"]
        calls = []

        def suggest(prompt, options, *, schema, **kwargs):
            self.assertEqual(REPAIR_SCHEMA, schema)
            payload = json.loads(prompt.split("\n\n", 1)[1])
            self.assertEqual([(1, "error"), (2, "warning")],
                             [(issue["number"], issue["severity"]) for issue in payload["issues"]])
            calls.append(1)
            scene = json.loads(json.dumps(original["sections"][0]["scenes"][0]))
            scene["lines"][0]["text"] = "Tôi vẫn đợi thuyền."
            fix = {"scene": 1, "reason": "Làm rõ lời kể.", "revised": scene, "locations": [
                {"issue": 1, "field": "lines.1.text"},
                {"issue": 2, "field": "lines.1.pause_ms"},
                {"issue": 2, "field": "lines.2.speaker"},
                {"issue": 3, "field": "shot"},
            ]}
            return {"text": json.dumps({"fixes": [fix]}), "model": options["model"]}

        self.provider.turn = suggest
        task = self.studio.start_script_repairs(self.chapter, review_revision)
        self.assertEqual("done", self.wait_job(task)["state"])
        state = self.view()
        self.assertEqual([{"issue": 1, "field": "lines.1.text"}, {"issue": 2, "field": "lines.1.pause_ms"}],
                         state["scriptRepairs"]["locations"]["d001:1"])
        self.assertEqual(original, state["script"])
        self.assertFalse(state["approved"])
        self.assertEqual([1], calls)
        self.assertIsNone(self.studio.start_script_repairs(self.chapter, review_revision))
        proposal = state["scriptRepairs"]["suggestions"]["d001:1"]["revised"]
        proposal["lines"][0]["text"] = "Tôi đợi chuyến đò qua bến."
        with self.assertRaisesRegex(StoryError, "mỗi cảnh"):
            self.studio.apply_script_repairs(self.chapter, review_revision, [{"id": "d001:2", "revised": proposal}])
        with self.assertRaisesRegex(StoryError, "Báo cáo kiểm định vừa thay đổi"):
            self.studio.apply_script_repairs(self.chapter, "other-revision", [{"id": "d001:1", "revised": proposal}])

        self.studio.apply_script_repairs(self.chapter, review_revision, [{"id": "d001:1", "revised": proposal}])
        updated = self.view()
        self.assertEqual(proposal, updated["script"]["sections"][0]["scenes"][0])
        self.assertFalse(updated["approved"])
        self.assertIsNone(updated["scriptRepairs"])
        steps = {row["action"]: row["status"] for row in updated["steps"]["2"]}
        self.assertEqual(("done", "ready", "blocked"), (steps["write"], steps["review"], steps["approve-script"]))
        archived = self.chapter.path / "versions" / f"script-{shown['scriptRevision'][:12]}.json"
        self.assertEqual(original, read_json(archived))
        reopened = Studio(self.store, self.config, provider=self.provider).view(self.story, 1)
        self.assertEqual([{"id": "d001:1", "section": "d001", "scene": 1,
                           "before": original["sections"][0]["scenes"][0], "after": proposal}], reopened["appliedRepairs"])

    def test_script_repairs_resume_a_missing_scene_and_save_its_explanation(self):
        self.background()
        view = self.view()
        script = view["script"]
        scenes = script["sections"][0]["scenes"]
        other = json.loads(json.dumps(scenes[0]))
        other["title"] = "Sang bến"
        scenes.append(other)
        self.studio.update_script(self.chapter, script, view["scriptRevision"])
        self.background(step="review")

        report_path = self.chapter.path / "review.json"
        report = read_json(report_path)
        report["sections"][0]["issues"] = [
            {"scene": number, "severity": "error", "message": "Xem lại lời kể."} for number in (1, 2)
        ]
        write_json(report_path, report)
        revision = self.view()["reviewRevision"]
        first = json.loads(json.dumps(scenes[0]))
        first["lines"][0]["text"] = "Tôi vẫn đợi ở bến."
        cache = self.chapter.path / "studio" / "repairs" / f"{revision}.json"
        write_json(cache, {"suggestions": {"d001:1": {"reason": "Làm rõ điểm chờ.", "revised": first}},
                           "completed": ["d001"], "complete": True})
        self.assertFalse(self.view()["scriptRepairs"]["complete"])

        def suggest(prompt, options, *, schema, **kwargs):
            payload = json.loads(prompt.split("\n\n", 1)[1])
            self.assertEqual([2], payload["allowed_scenes"])
            return {"text": json.dumps({"fixes": [{"scene": 2, "reason": "Lời kể phù hợp với nguồn.", "revised": None,
                                                  "locations": [{"issue": 2, "field": "lines.1.text"}]}]}),
                    "model": options["model"]}

        self.provider.turn = suggest
        task = self.studio.start_script_repairs(self.chapter, revision)
        self.assertEqual("done", self.wait_job(task)["state"])
        results = self.view()["scriptRepairs"]
        self.assertTrue(results["complete"])
        self.assertEqual({"d001:2": "Lời kể phù hợp với nguồn."}, results["notes"])
        self.assertEqual(first, results["suggestions"]["d001:1"]["revised"])
        self.assertIsNone(self.studio.start_script_repairs(self.chapter, revision))

    def test_warning_can_be_repaired_individually_without_starting_a_batch(self):
        self.background()
        report_path = self.chapter.path / "review.json"
        report = read_json(report_path)
        report["sections"][0]["issues"] = [{"scene": 0, "severity": "warning", "message": "Xem lại nhịp đọc."}]
        write_json(report_path, report)
        current = self.view()
        revision = current["reviewRevision"]
        self.assertEqual([], current["scriptRepairs"]["automatic"])
        self.assertIsNone(self.studio.start_script_repairs(self.chapter, revision))

        def suggest(prompt, options, *, schema, **kwargs):
            payload = json.loads(prompt.split("\n\n", 1)[1])
            self.assertEqual([1], payload["allowed_scenes"])
            self.assertEqual("warning", payload["issues"][0]["severity"])
            scene = payload["scenes"][0]
            scene["lines"][0]["pause_ms"] = 650
            fix = {"scene": 1, "reason": "Thêm một nhịp chờ.", "revised": scene,
                   "locations": [{"issue": 1, "field": "lines.1.pause_ms"}]}
            return {"text": json.dumps({"fixes": [fix]}), "model": options["model"]}

        self.provider.turn = suggest
        job = self.studio.start_script_repairs(self.chapter, revision, "d001:1")
        self.assertEqual("done", self.wait_job(job)["state"])
        proposal = self.view()["scriptRepairs"]["suggestions"]["d001:1"]["revised"]
        self.studio.apply_script_repairs(self.chapter, revision, [{"id": "d001:1", "revised": proposal}])
        applied = self.view()["appliedRepairs"][0]
        self.assertEqual((200, 650), (applied["before"]["lines"][0]["pause_ms"], applied["after"]["lines"][0]["pause_ms"]))

    def test_guided_script_repair_targets_only_the_selected_issue_and_uses_the_draft(self):
        self.background()
        report_path = self.chapter.path / "review.json"
        report = read_json(report_path)
        report["sections"][0]["issues"] = [
            {"scene": 1, "severity": "error", "message": "Xem lại người kể."},
            {"scene": 1, "severity": "warning", "message": "Xem lại nhịp đọc."},
            {"scene": 1, "severity": "warning", "message": "Xem lại âm điệu."},
        ]
        write_json(report_path, report)
        current = self.view()
        revision = current["reviewRevision"]
        draft = current["script"]["sections"][0]["scenes"][0]
        draft["lines"][0]["speaker"] = "Người kể"
        draft["lines"][0]["text"] = "Tôi vẫn đợi thuyền."
        cache = self.chapter.path / "studio" / "repairs" / f"{revision}.json"
        write_json(cache, {
            "suggestions": {"d001:1": {"reason": "Đã rõ người kể.", "revised": draft}},
            "locations": {"d001:1": [{"issue": 1, "field": "lines.1.speaker"}]},
        })
        with self.assertRaisesRegex(StoryError, "Nhận xét đã thay đổi"):
            self.studio.start_script_repairs(self.chapter, revision, "d001:1", issue_number=4)

        def suggest(prompt, options, *, schema, **kwargs):
            payload = json.loads(prompt.split("\n\n", 1)[1])
            self.assertEqual([1], payload["allowed_scenes"])
            self.assertEqual([2], [issue["number"] for issue in payload["issues"]])
            self.assertEqual("Giữ lời đang soạn, nghỉ thêm.", payload["guidance"])
            scene = payload["draft_scene"]
            self.assertEqual("Người kể", scene["lines"][0]["speaker"])
            self.assertEqual("Tôi vẫn đợi thuyền.", scene["lines"][0]["text"])
            scene["lines"][0]["pause_ms"] = 550
            fix = {"scene": 1, "reason": "Đã thêm khoảng nghỉ.", "revised": scene,
                   "locations": [{"issue": 2, "field": "lines.1.pause_ms"}]}
            return {"text": json.dumps({"fixes": [fix]}), "model": options["model"]}

        self.provider.turn = suggest
        job = self.studio.start_script_repairs(self.chapter, revision, "d001:1", issue_number=2,
                                               guidance="Giữ lời đang soạn, nghỉ thêm.", scene_draft=draft)
        self.assertEqual("done", self.wait_job(job)["state"])
        found = self.view()["scriptRepairs"]
        self.assertEqual([1, 2], found["checked"]["d001:1"])
        self.assertEqual(["d001:1"], found["pending"])
        self.assertEqual([], found["automatic"])
        self.assertEqual([{"issue": 1, "field": "lines.1.speaker"}, {"issue": 2, "field": "lines.1.pause_ms"}],
                         found["locations"]["d001:1"])
        proposal = found["suggestions"]["d001:1"]
        self.assertEqual(job["id"], proposal["job"])
        self.assertEqual((550, "Tôi vẫn đợi thuyền."),
                         (proposal["revised"]["lines"][0]["pause_ms"], proposal["revised"]["lines"][0]["text"]))
        self.assertEqual("Mây", self.view()["script"]["sections"][0]["scenes"][0]["lines"][0]["speaker"])

    def test_run_all_repairs_errors_and_warnings_then_waits_for_remaining_warnings(self):
        segments = self.chapter.path / "segments.json"
        write_json(segments, {"source_hash": digest(self.chapter.source()),
                              "segments": ["Mây đợi.", "Thuyền đến."], "limit": 1600, "scene_limit": 4})
        review_calls, repair_calls = [], []
        original = self.provider.turn

        def turn(prompt, options, *, schema, **kwargs):
            if schema == REPAIR_SCHEMA:
                body = json.loads(prompt.split("\n\n", 1)[1])
                segment = body["segment_id"]
                scene = body["scenes"][0]
                first = scene["lines"][0]["text"] == "Tôi đợi ở đây."
                scene["lines"][0]["text"] = "Tôi đợi bên bến." if first else "Tôi đợi thuyền bên bến."
                repair_calls.append((segment, [issue["severity"] for issue in body["issues"]]))
                return {"text": json.dumps({"fixes": [{"scene": 1, "reason": "Làm rõ lời kể.", "revised": scene,
                                                      "locations": []}]})}
            result = original(prompt, options, schema=schema, **kwargs)
            if schema == CONTRACTS["review"]:
                body = json.loads(prompt.split("\n\nDữ liệu\n", 1)[1])
                segment, line = body["segment_id"], body["scenes"][0]["lines"][0]["text"]
                review_calls.append(segment)
                report = json.loads(result["text"])
                if segment == "d001" and line != "Tôi đợi thuyền bên bến.":
                    report["issues"].append({"scene": 1, "severity": "error", "impact": 10,
                                             "message": "Cần làm rõ điều đang đợi."})
                if segment == "d001" or line == "Tôi đợi ở đây.":
                    report["issues"].append({"scene": 1, "severity": "warning", "impact": 2,
                                             "message": "Cân nhắc nhịp đọc."})
                result["text"] = json.dumps(report)
            return result

        self.provider.turn = turn
        job = self.wait_job(self.studio.start_flow(self.story, 1, {"scope": "1", "autoRepair": True}))
        self.assertEqual(("waiting", "1", "2", "approve-script"),
                         (job["state"], job["rootScope"], job["scope"], job["step"]))
        self.assertIn("Đã hết lỗi. Còn 1 góp ý", job["message"])
        self.assertEqual([("d001", ["error", "warning"]), ("d002", ["warning"]), ("d001", ["error", "warning"])],
                         repair_calls)
        # A changed line at the end of d001 is also a review input for d002.
        self.assertEqual(["d001", "d002"] * 3, review_calls)
        current = self.view()
        self.assertEqual(current["reviewRevision"], job["reviewHold"]["revision"])
        self.assertFalse(current["approved"])
        self.assertEqual(["d001:1", "d002:1"], [row["id"] for row in current["appliedRepairs"]])
        self.assertEqual("Tôi đợi ở đây.", current["appliedRepairs"][0]["before"]["lines"][0]["text"])
        self.assertEqual("Tôi đợi thuyền bên bến.", current["appliedRepairs"][0]["after"]["lines"][0]["text"])

    def test_batch_buttons_apply_only_the_requested_severities_and_recheck(self):
        originals = self.provider.turn
        calls = []

        def turn(prompt, options, *, schema, **kwargs):
            if schema == REPAIR_SCHEMA:
                body = json.loads(prompt.split("\n\n", 1)[1])
                severities = [item["severity"] for item in body["issues"]]
                calls.append(severities)
                scene = body["scenes"][0]
                if "error" in severities:
                    scene["lines"][0]["speaker"] = "Người kể"
                if "warning" in severities:
                    scene["lines"][0]["pause_ms"] = 500
                return {"text": json.dumps({"fixes": [{"scene": 1, "reason": "Sửa theo báo cáo.", "revised": scene,
                                                      "locations": []}]})}
            result = originals(prompt, options, schema=schema, **kwargs)
            if schema == CONTRACTS["review"]:
                line = json.loads(prompt.split("\n\nDữ liệu\n", 1)[1])["scenes"][0]["lines"][0]
                report = json.loads(result["text"])
                if line["speaker"] != "Người kể":
                    report["issues"].append({"scene": 1, "severity": "error", "impact": 10, "message": "Đổi người kể."})
                if line["pause_ms"] < 500:
                    report["issues"].append({"scene": 1, "severity": "warning", "impact": 2, "message": "Thêm khoảng nghỉ."})
                result["text"] = json.dumps(report)
            return result

        self.provider.turn = turn
        self.background()
        options = {"step": "approve-script", "repairMode": "errors", "reviewRevision": self.view()["reviewRevision"]}
        with self.assertRaisesRegex(StoryError, "Báo cáo kiểm định vừa thay đổi"):
            self.studio.start_flow(self.story, 1, {**options, "reviewRevision": "old"})
        first = self.wait_job(self.studio.start_flow(self.story, 1, options))
        self.assertEqual("waiting", first["state"])
        current = self.view()
        line = current["script"]["sections"][0]["scenes"][0]["lines"][0]
        self.assertEqual(("Người kể", 200), (line["speaker"], line["pause_ms"]))
        self.assertEqual(["warning"], [item["severity"] for item in current["review"]["sections"][0]["issues"]])
        second = self.wait_job(self.studio.start_flow(self.story, 1, {
            **options, "repairMode": "all", "reviewRevision": current["reviewRevision"],
        }))
        self.assertEqual("waiting", second["state"])
        current = self.view()
        self.assertFalse(current["approved"])
        self.assertEqual([], current["review"]["sections"][0]["issues"])
        self.assertEqual([["error"], ["warning"]], calls)

        complete = self.wait_job(self.studio.start_flow(self.story, 1, {"autoRepair": True}))
        self.assertEqual(("waiting", "create-sets"), (complete["state"], complete["step"]))
        current = self.view()
        self.assertTrue(current["automaticApproval"])
        self.assertEqual("automatic", read_json(self.chapter.path / "approved.json")["approval_method"])

    def test_run_all_stalls_when_fixing_changes_the_script_without_reducing_errors(self):
        original = self.provider.turn
        rounds = []

        def turn(prompt, options, *, schema, **kwargs):
            if schema == REPAIR_SCHEMA:
                body = json.loads(prompt.split("\n\n", 1)[1])
                scene = body["scenes"][0]
                rounds.append(body["segment_id"])
                scene["lines"][0]["text"] = f"Thử chỉnh lần {len(rounds)}."
                return {"text": json.dumps({"fixes": [{"scene": 1, "reason": "Thử lại.", "revised": scene,
                                                      "locations": []}]})}
            result = original(prompt, options, schema=schema, **kwargs)
            if schema == CONTRACTS["review"]:
                report = json.loads(result["text"])
                report["issues"] = [{"scene": 1, "severity": "error", "impact": 10, "message": "Xem lại lời thoại."}]
                result["text"] = json.dumps(report)
            return result

        self.provider.turn = turn
        job = self.wait_job(self.studio.start_flow(self.story, 1, {"autoRepair": True}))
        self.assertEqual(("waiting", "approve-script"), (job["state"], job["step"]))
        self.assertIn("Số lỗi không giảm sau 2 vòng", job["message"])
        self.assertEqual(["d001", "d001"], rounds)
        self.assertFalse(self.view()["approved"])

    def test_run_all_with_ai_repairs_to_strict_threshold_and_hands_off_the_chapter(self):
        self.assertEqual({"timeoutMinutes": 60, "impactLimit": 5}, self.view()["automation"])
        self.configure("art", settings={"artMode": "local"})
        status_checks = []

        def status(*, refresh=False):
            status_checks.append(refresh)
            return {"state": "signed-out" if len(status_checks) == 1 else "connected"}

        self.provider.status = status
        original = self.provider.turn
        repair_turns, deadlines, image_requests, check_rounds = [], [], [], []
        sample_note = "Dải vải nằm khác phía vòng vàng ở góc nghiêng."

        def turn(prompt, options, *, schema, **kwargs):
            deadlines.append(kwargs["timeout"])
            if schema == script_quality.PATCH:
                body = json.loads(prompt.split("\n\nDữ liệu\n", 1)[1])
                issues = body["issues_to_fix"]
                repair_turns.append([item["impact"] for item in issues])
                issue = issues[0]
                key = issue["field"].rsplit(".", 1)[-1]
                line = body["scenes"][0]["lines"][0]
                return {"text": json.dumps({"patches": [{"issue_id": issue["id"], "decision": "Giữ đúng lời kể.",
                    "edits": [{"field": issue["field"], "before": line[key],
                               "after": "Tôi đợi ở bến." if key == "text" else 275}]}]})}
            if schema == script_quality.VERIFY:
                body = json.loads(prompt.split("\n\nDữ liệu\n", 1)[1])
                check_rounds.append("HARD_ERROR_ONLY" if "Mode HARD_ERROR_ONLY" in prompt else "VERIFY_ONLY")
                return {"text": json.dumps({"resolved": body["patched_issue_ids"], "issues": [
                    script_finding("TTS_UNREADABLE_OR_TOO_LONG", "location", "Bến", "Một góp ý mới ngoài chỗ đã vá."),
                ]})}
            result = original(prompt, options, schema=schema, **kwargs)
            value = json.loads(result["text"])
            if schema == CONTRACTS["write"]:
                value["scenes"][0]["cast"] = [{"name": "Mây", "outfit": "", "props": ""}]
            if schema == script_quality.AUDIT:
                value["issues"] = [
                    script_finding("SOURCE_FACT_MISMATCH", "lines.1.text", "bến sông", "Cần nêu nơi đợi.", source="RAW_SOURCE"),
                    script_finding("MISSING_BEAT_OR_EMOTION_TAG", "lines.1.pause_ms", "Tôi đợi ở đây.", "Chuyển cảnh gấp."),
                    script_finding("STYLE_PREFERENCE", "lines.1.text", "Tôi đợi ở đây.", "Có thể trau chuốt lời kể."),
                ]
            if schema == image_review.SCORED_REVIEW_SCHEMA and "Mã việc ref-" in prompt:
                value["notes"] = [sample_note]
            result["text"] = json.dumps(value)
            return result

        picture = BytesIO()
        Image.new("RGB", (1280, 720), "#255c5d").save(picture, format="PNG")
        voice_started = Event()

        def generate(prompt, options, references, **kwargs):
            self.assertTrue(voice_started.wait(JOB_TIMEOUT), "Voice should start while the first image is being created")
            deadlines.append(kwargs["timeout"])
            image_requests.append(prompt)
            return {"image": picture.getvalue(), "model": options["model"]}

        speech = self.data / "voice.wav"
        with wave.open(str(speech), "wb") as file:
            file.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
            file.writeframes(b"\0" * (RATE // 2))
        self.provider.turn = turn
        self.provider.generate_image = generate
        def speak(run, **kwargs):
            voice_started.set()
            return import_audio(run, "s001-l01", speech)

        with patch("truyen_ai.studio.synthesize", side_effect=speak):
            job = self.wait_job(self.studio.start_flow(self.story, 1, {
                "autoAll": True, "timeoutMinutes": 62, "impactLimit": 4,
            }))
        self.assertEqual("done", job["state"], job["message"])
        self.assertEqual([False, True], status_checks[:2])
        self.assertEqual([[10, 4], [4]], repair_turns)
        self.assertEqual(["VERIFY_ONLY", "HARD_ERROR_ONLY"], check_rounds)
        self.assertEqual({62 * 60}, set(deadlines))
        self.assertEqual(3, len(image_requests))
        view = self.view()
        self.assertEqual("done", view["voiceJob"]["state"])
        self.assertEqual({"timeoutMinutes": 62, "impactLimit": 4}, view["automation"])
        self.assertEqual(4, view["approvalImpactLimit"])
        self.assertEqual([3], [issue["impact"] for issue in view["review"]["sections"][0]["issues"]])
        rounds = [row for row in view["scriptHistory"] if row["kind"] == "review"]
        self.assertEqual([(3, "applied"), (2, "applied"), (1, "checked")],
                         [(row["round"], row["outcome"]) for row in rounds])
        self.assertEqual([10, 4, 3], [issue["impact"] for issue in rounds[2]["issues"]])
        self.assertEqual([3], [issue["impact"] for issue in rounds[0]["issues"]])
        self.assertEqual(("Tôi đợi ở đây.", "Tôi đợi ở bến."),
                         (rounds[1]["changes"][0]["before"], rounds[1]["changes"][0]["after"]))
        sample = next(item for item in view["images"] if item["kind"] == "reference")
        self.assertEqual("Đã duyệt", sample["status"])
        self.assertEqual([sample_note], sample["quality"]["notes"])
        self.assertTrue(all(node["status"] == "done" for node in view["steps"]["2"]))
        published = read_json(self.chapter.path / "published.json")
        self.assertTrue(self.store.asset(published["video"]).is_file())

    def test_run_all_with_ai_rechecks_legacy_suggestions_before_the_image_gate(self):
        self.configure("voice", settings={"voiceMode": "manual"})
        self.background()
        path = self.chapter.path / "review.json"
        old = read_json(path)
        old["sections"][0]["issues"] = [{"scene": 1, "severity": "warning", "message": "Cân nhắc nhịp đọc."}]
        write_json(path, old)
        for cached in (self.chapter.path / "studio" / "cache").glob("review-*.json"):
            cached.unlink()
        self.studio.confirm(self.chapter, "2", "approve-script")
        original = self.provider.turn

        def turn(prompt, options, *, schema, **kwargs):
            result = original(prompt, options, schema=schema, **kwargs)
            if schema == script_quality.AUDIT:
                value = json.loads(result["text"])
                value["issues"] = [script_finding("MISSING_BEAT_OR_EMOTION_TAG", "lines.1.pause_ms",
                                                 "Tôi đợi ở đây.", "Cân nhắc nhịp đọc.")]
                result["text"] = json.dumps(value)
            return result

        self.provider.turn = turn
        self.provider.status = lambda *, refresh=False: {"state": "unavailable", "notice": "Hết thời gian kết nối."}
        job = self.wait_job(self.studio.start_flow(self.story, 1, {"autoAll": True, "impactLimit": 5}))
        self.assertEqual(("waiting", "create-sets"), (job["state"], job["step"]), job["message"])
        self.assertIn("Hết thời gian kết nối.", job["message"])
        self.assertEqual(4, self.view()["review"]["sections"][0]["issues"][0]["impact"])
        self.assertEqual(5, self.view()["approvalImpactLimit"])

    def test_run_all_with_ai_does_not_approve_repeated_blocking_feedback(self):
        original = self.provider.turn
        attempts = []

        def turn(prompt, options, *, schema, **kwargs):
            if schema == script_quality.PATCH:
                body = json.loads(prompt.split("\n\nDữ liệu\n", 1)[1])
                issue = body["issues_to_fix"][0]
                attempts.append(body["scenes"][0]["lines"][0]["pause_ms"])
                return {"text": json.dumps({"patches": [{"issue_id": issue["id"], "decision": "Thử nhịp dài hơn.",
                    "edits": [{"field": issue["field"], "before": 200, "after": 350}]}]})}
            if schema == script_quality.VERIFY:
                return {"text": json.dumps({"resolved": [], "issues": [
                    script_finding("MISSING_BEAT_OR_EMOTION_TAG", "lines.1.pause_ms", "Tôi đợi ở đây.", "Nhịp nối vẫn thiếu."),
                ]})}
            result = original(prompt, options, schema=schema, **kwargs)
            if schema == script_quality.AUDIT:
                value = json.loads(result["text"])
                value["issues"] = [script_finding("MISSING_BEAT_OR_EMOTION_TAG", "lines.1.pause_ms",
                                                 "Tôi đợi ở đây.", "Chuyển cảnh còn mơ hồ.")]
                result["text"] = json.dumps(value)
            return result

        self.provider.turn = turn
        job = self.wait_job(self.studio.start_flow(self.story, 1, {"autoAll": True, "impactLimit": 4}))
        self.assertEqual(("waiting", "approve-script"), (job["state"], job["step"]), job["message"])
        self.assertEqual([200], attempts)
        self.assertFalse(self.view()["approved"])
        self.assertEqual(200, self.chapter.script()["sections"][0]["scenes"][0]["lines"][0]["pause_ms"])
        self.assertTrue(self.view()["review"]["qa"]["rounds"][-1]["rejected"])
        attempted, initial = self.view()["scriptHistory"]
        self.assertEqual(("rejected", 2), (attempted["outcome"], attempted["round"]))
        self.assertEqual(350, attempted["changes"][0]["after"])
        self.assertEqual("Chuyển cảnh còn mơ hồ.", initial["issues"][0]["message"])
        again = self.wait_job(self.studio.start_flow(self.story, 1, {"autoAll": True}))
        self.assertEqual("waiting", again["state"], again["message"])
        self.assertEqual([200], attempts)

    def test_structured_script_qa_preserves_hard_flags_and_rejects_reverts(self):
        self.background()
        part = self.chapter.script()["sections"][0]
        line = part["scenes"][0]["lines"][0]
        payload = {**part, "source": "Mây ngồi bên bến sông.", "reading_notes": {}, "address_matrix_vi": {},
                   "continuity": []}
        flags = script_quality.findings([
            script_finding("SOURCE_FACT_MISMATCH", "lines.1.text", "cây cầu", "Có thể sai dữ kiện.", source="RAW_SOURCE"),
            script_finding("STYLE_PREFERENCE", "lines.1.text", line["text"], "Đổi từ đồng nghĩa."),
            script_finding("MISSING_BEAT_OR_EMOTION_TAG", "lines.1.pause_ms", line["text"], "Thiếu nhịp."),
        ], payload)
        hard, style, pause = flags
        self.assertTrue(hard["manual_reason"])
        self.assertEqual((1, 2, 14), script_quality.score(flags, 0))
        response = {"resolved": [hard["id"], pause["id"]], "issues": []}
        self.assertEqual([hard, style], script_quality.verification(flags, response, payload, {pause["id"]}, hard_only=True))
        history = [{"unit": [part["segment_id"], 1, "lines.1"], "round": 2,
                    "changes": {"lines.1.pause_ms": [350, 200]}}]
        patch_value = {"patches": [{"issue_id": pause["id"], "edits": [{"field": "lines.1.pause_ms", "before": 200,
                       "after": 350}], "decision": "Đổi nhịp."}]}
        candidate, saved, rejected = script_quality.apply_patches(self.chapter, part, flags, patch_value, history)
        self.assertEqual(part, candidate)
        self.assertFalse(saved)
        self.assertIn("lặp lại giá trị", rejected[0])

    def test_script_verification_only_rechecks_changed_sections_and_keeps_other_findings(self):
        self.background()
        auditor = ScriptAuditor(self.chapter, Mock())
        script = self.chapter.script()
        scene = script["sections"][0]["scenes"][0]
        script["sections"] = [{"segment_id": f"d{i:03d}", "scenes": [scene, scene, scene]} for i in range(1, 6)]
        parts = [{"segment_id": part["segment_id"], "issues": []} for part in script["sections"]]
        blocker = {"id": "d001:1:lines.1.speaker:WRONG_SPEAKER_OR_TARGET", "severity": "error"}
        parts[0]["issues"] = [blocker]
        patched = {"id": "d003:2:lines.1.pause_ms:MISSING_BEAT_OR_EMOTION_TAG", "severity": "warning",
                   "scene": 2, "field": "lines.1.pause_ms"}
        parts[2]["issues"] = [patched]
        auditor.payload = Mock(return_value={"source": "Extrait", "reading_notes": {}, "address_matrix_vi": {},
                                             "continuity": [], "scenes": [scene, scene, scene], "segment_id": "d003"})
        auditor.call = Mock(return_value={"issues": [], "resolved": [patched["id"], blocker["id"]]})
        previous = {"sections": parts, "qa": {"round": 1, "ledger": []}}
        result, _ = auditor.verify(script, previous, {2: {2}}, [{"unit": ["d003", 2, "lines.1"], "issue_id": patched["id"]}])
        auditor.payload.assert_called_once_with(script, 2)
        self.assertEqual([], result["sections"][2]["issues"])
        self.assertEqual([blocker], result["sections"][0]["issues"])

    def test_image_repair_preserves_best_sample_background_and_frame(self):
        self.background()
        draft = self.view()
        script = draft["script"]
        script["sections"][0]["scenes"][0]["cast"] = [{"name": "Mây", "outfit": "Chàm", "props": ""}]
        self.studio.update_script(self.chapter, script, draft["scriptRevision"])
        self.studio.approve_script_manually(self.chapter, self.view()["scriptRevision"])
        self.background(step="art")
        base, candidate = self.data / "good.png", self.data / "worse.png"
        Image.new("RGB", (1280, 720), "navy").save(base)
        Image.new("RGB", (1280, 720), "orange").save(candidate)
        runner = Mock()

        def report(severity, impact, code):
            runner.codex_turn.return_value = {"text": json.dumps({
                "issues": [{"severity": severity, "impact": impact, "code": code, "message": "Cần kiểm tra.", "box": None}],
                "notes": [], "prompt": "Kiểm tra chi tiết.", "edit_instruction_en": "Correct the visible detail.",
                "suspect_asset_id": "", "repair_scope": "FULL_REGEN",
            })}

        for kind in ("reference", "background", "shot"):
            with self.subTest(kind=kind):
                tag = next(row["id"] for row in self.view()["images"] if row["kind"] == kind)
                original = self.chapter.import_image(tag, base, "fixture")
                plan = self.chapter.plan()
                item = self.chapter.job(plan, tag)
                report("warning", 5, "clarity")
                image_review.inspect(self.chapter, plan, item, self.provider, runner, {}, 10, (1280, 720), scored=True)
                quality = image_review.summary(self.chapter, plan, item, (1280, 720))
                rejected = self.chapter.import_image(tag, candidate, "fixture", repair=image_review.guarded_repair(
                    self.chapter, item, quality))
                plan = self.chapter.plan()
                item = self.chapter.job(plan, tag)
                report("error", 10, "identity")
                image_review.inspect(self.chapter, plan, item, self.provider, runner, {}, 10, (1280, 720), scored=True)
                self.assertEqual(original, runner.codex_turn.call_args.kwargs["images"][-1])
                worse = image_review.summary(self.chapter, plan, item, (1280, 720))
                changed, hold = image_review.finish_repair(self.chapter, item, worse, runner)
                self.assertTrue(changed)
                self.assertIn("giữ bản tốt hơn", hold)
                fresh = self.image(tag)
                self.assertEqual(self.store.relative(original), fresh["file"])
                self.assertTrue(fresh["repairRejected"].endswith(rejected.name))
                self.assertEqual([5], [issue["impact"] for issue in fresh["quality"]["issues"]])
                self.chapter.approve_image(tag)

    def test_auto_video_validation_reuses_failure_and_checks_a_rebuilt_file(self):
        self.background()
        self.finalize_artifacts()
        self.assertEqual("approve-video", self.background()["step"])
        candidate_path = self.chapter.path / "studio" / "candidate.json"
        candidate = read_json(candidate_path)
        video = self.store.asset(candidate["video"])
        old = video.stat().st_mtime_ns
        with patch.object(media, "ffmpeg", side_effect=media.FFmpegExitError("Hỏng luồng hình.")) as decoder:
            for _ in range(2):
                failed = self.wait_job(self.studio.start_flow(self.story, 1, {"autoAll": True}))
                self.assertEqual(("waiting", "approve-video"), (failed["state"], failed["step"]), failed["message"])
                self.assertIn("Hỏng luồng hình", failed["message"])
            decoder.assert_called_once()
        self.assertFalse((self.chapter.path / "published.json").exists())
        self.assertEqual("done", self.background(step="render")["state"])
        self.assertNotEqual(old, video.stat().st_mtime_ns)
        finished = self.wait_job(self.studio.start_flow(self.story, 1, {"autoAll": True}))
        self.assertEqual("done", finished["state"], finished["message"])
        self.assertTrue((self.chapter.path / "published.json").is_file())

    def test_cancelled_batch_resumes_rechecking_the_already_saved_script(self):
        self.background()
        report_path = self.chapter.path / "review.json"
        report = read_json(report_path)
        report["sections"][0]["issues"] = [{"scene": 1, "severity": "error", "message": "Chỉnh lời kể."}]
        write_json(report_path, report)
        requests = []
        checking = Event()
        original = self.provider.turn

        def turn(prompt, options, *, schema, **kwargs):
            requests.append(schema)
            if schema == REPAIR_SCHEMA:
                body = json.loads(prompt.split("\n\n", 1)[1])
                scene = body["scenes"][0]
                scene["lines"][0]["text"] = "Tôi ngồi đợi cạnh bến."
                return {"text": json.dumps({"fixes": [{"scene": 1, "reason": "Làm rõ.", "revised": scene,
                                                      "locations": []}]})}
            if schema == CONTRACTS["review"] and not checking.is_set():
                checking.set()
                kwargs["cancel"].wait(JOB_TIMEOUT * 2)
            return original(prompt, options, schema=schema, **kwargs)

        self.provider.turn = turn
        job = self.studio.start_flow(self.story, 1, {
            "step": "approve-script", "repairMode": "all", "reviewRevision": self.view()["reviewRevision"],
        })
        self.assertTrue(checking.wait(JOB_TIMEOUT))
        self.studio.jobs.control(self.story, 1, job["id"], "cancel")
        cancelled = self.wait_job(job)
        self.assertEqual(("cancelled", "review"), (cancelled["state"], cancelled["step"]))
        self.assertEqual("", self.view()["reviewRevision"])
        resumed = self.wait_job(self.studio.start_flow(self.story, 1, {"resumeJob": job["id"]}))
        self.assertEqual(("waiting", "approve-script"), (resumed["state"], resumed["step"]))
        self.assertTrue(self.view()["reviewRevision"])
        self.assertEqual([REPAIR_SCHEMA, CONTRACTS["review"], CONTRACTS["review"]], requests)

    def test_manual_script_approval_skips_review_and_continues_to_images(self):
        self.background(step="read")
        self.background(step="write")
        reading_path = self.chapter.path / "reading.json"
        reading = read_json(reading_path)
        reading["sections"][0]["facts"]["events"] = [
            {"actor": "Mây", "action": "đợi", "target": "thuyền", "when": "ở bến"}
        ]
        write_json(reading_path, reading)

        view = self.view()
        self.assertTrue(view["canApproveManually"])
        self.assertEqual("", view["reviewRevision"])
        with self.assertRaisesRegex(StoryError, "Kịch bản vừa thay đổi"):
            self.studio.approve_script_manually(self.chapter, "stale-revision")
        self.assertFalse(self.view()["approved"])

        self.studio.approve_script_manually(self.chapter, view["scriptRevision"])
        self.studio = Studio(self.store, self.config, provider=self.provider)
        approved = self.view()
        steps = {row["action"]: row for row in approved["steps"]["2"]}
        self.assertTrue(approved["approved"])
        self.assertTrue(approved["manualApproval"])
        self.assertFalse(approved["canApproveManually"])
        self.assertEqual("done", steps["review"]["status"])
        self.assertTrue(steps["review"]["skipped"])
        self.assertEqual("skipped", steps["review"]["lastRun"]["state"])
        self.assertEqual("done", steps["approve-script"]["status"])
        self.assertEqual("ready", steps["art"]["status"])
        self.assertFalse((self.chapter.path / "review.json").is_file())
        self.assertEqual("create-sets", self.background("1")["step"])
        self.assertEqual([CONTRACTS["read"], CONTRACTS["write"]], [item[0] for item in self.provider.requests])
        plan = self.chapter.plan()
        self.assertEqual(
            [{"segment_id": "d001", "text": "Mây đợi thuyền ở bến"}],
            self.chapter.handoff(plan)["events"],
        )

        script = approved["script"]
        script["sections"][0]["scenes"][0]["lines"][0]["text"] = "Tôi đợi thêm một lúc."
        self.studio.update_script(self.chapter, script, approved["scriptRevision"])
        changed = self.view()
        steps = {row["action"]: row for row in changed["steps"]["2"]}
        self.assertFalse(changed["approved"])
        self.assertTrue(changed["canApproveManually"])
        self.assertEqual("ready", steps["review"]["status"])
        self.assertFalse(steps["review"]["skipped"])
        self.assertEqual("blocked", steps["art"]["status"])

    def test_manual_script_approval_keeps_the_report_from_a_completed_review(self):
        self.background()
        prior = self.view()
        self.studio.approve_script_manually(self.chapter, prior["scriptRevision"])
        current = self.view()
        self.assertTrue(current["manualApproval"])
        self.assertEqual(prior["reviewRevision"], current["reviewRevision"])
        self.assertEqual(prior["review"]["sections"], self.chapter.approved()["review"])
        review = next(row for row in current["steps"]["2"] if row["action"] == "review")
        self.assertFalse(review["skipped"])
        self.assertEqual("done", review["lastRun"]["state"])

    def test_extra_character_sample_keeps_current_frames_and_is_reused_on_approval(self):
        self.background()
        self.finalize_artifacts()
        before = self.chapter.plan()
        tag = self.chapter.add_reference_job("Mây", "Tạo hình Mây khi đang đi đường.")
        draft = next(job for job in self.view()["images"] if job["id"] == tag)
        self.assertTrue(draft["extraReference"])
        self.assertEqual("Chờ ảnh", draft["status"])
        self.assertTrue(ChapterState(self.chapter).images_ok)

        with self.assertRaisesRegex(StoryError, "đã có mẫu"):
            self.chapter.add_reference_job(" mây ", "Mẫu trùng tên.")
        self.chapter.import_image(tag, self.data / "art.png", "fixture", expected_revision=draft["imageRevision"])
        self.assertEqual("Chờ duyệt", self.chapter.job_status(self.chapter.plan(), self.chapter.job(self.chapter.plan(), tag)))
        self.chapter.approve_image(tag)
        after = self.chapter.plan()
        self.assertEqual(self.chapter.image_plan_hash(before), self.chapter.image_plan_hash(after))
        self.assertEqual(self.chapter.handoff(before), self.chapter.handoff(after))
        self.assertTrue(ChapterState(self.chapter).images_ok)
        self.assertIn("Mây", [item["name"] for item in self.view()["references"]])

        revised = self.chapter.script()
        revised["sections"][0]["scenes"][0]["cast"] = [{"name": "Mây", "outfit": "", "props": ""}]
        self.studio.update_script(self.chapter, revised, self.view()["scriptRevision"])
        self.studio.approve_script_manually(self.chapter, self.view()["scriptRevision"])
        self.background(step="art")
        latest = self.view()
        self.assertEqual(["Mây"], [row["name"] for row in latest["chapterReferences"]])
        self.assertEqual(["Mây"], [row["name"] for row in self.image()["referenceImages"] if row["role"] == "character"])

    def test_router_image_goes_to_the_selected_job_and_checks_its_revision(self):
        self.background()
        self.studio.confirm(self.chapter, "2", "approve-script")
        self.background(step="art")
        background = self.data / "background.png"
        Image.new("RGB", (160, 90), "#c28453").save(background)
        self.approve_sets(background)
        image = self.image()
        self.assertIn("16:9", image["detailedPrompt"])
        self.assertIn(image["prompt"], image["detailedPrompt"])
        picture = BytesIO()
        Image.new("RGB", (160, 90), "#c5976f").save(picture, format="PNG")
        started, release = Event(), Event()

        def generate(prompt, options, references, **kwargs):
            self.assertEqual(image["detailedPrompt"], prompt)
            self.assertEqual([self.store.asset(image["referenceImages"][0]["file"])], references)
            started.set()
            self.assertTrue(release.wait(JOB_TIMEOUT * 2))
            return {"image": picture.getvalue(), "model": "fixture-model"}

        self.provider.generate_image = generate
        job = self.studio.start_image(self.chapter, image["id"], image["imageRevision"])
        try:
            self.assertTrue(started.wait(JOB_TIMEOUT))
            self.chapter.edit_image_prompt(image["id"], "Khung tranh đổi ánh sáng.")
        finally:
            release.set()
        self.assertEqual("error", self.wait_job(job)["state"])
        self.assertEqual("", self.image()["image"])

        current = self.image()
        self.provider.generate_image = lambda *args, **kwargs: {"image": picture.getvalue(), "model": "fixture-model"}
        job = self.studio.start_image(self.chapter, current["id"], current["imageRevision"])
        self.assertEqual("done", self.wait_job(job)["state"])
        current = self.image()
        self.assertEqual(("Chờ duyệt", "9router-image"), (current["status"], current["origin"]))
        self.assertNotEqual("", current["image"])
        self.chapter.approve_image(current["id"])
        self.assertEqual("Đã duyệt", self.image()["status"])

    def test_codex_image_transport_uses_the_attachment_and_accepts_an_image_only_turn(self):
        codex = ChatGPTLogin("unused", self.data)
        codex._start = lambda: None
        reference = self.data / "reference.png"
        Image.new("RGB", (32, 24), "#255c5d").save(reference)
        blob = reference.read_bytes()
        observed = [{"sha256": digest(blob), "path": str(reference)}]

        def send(method, params, **kwargs):
            if method == "modelProvider/capabilities/read":
                return {"imageGeneration": True}
            if method == "thread/start":
                return {"thread": {"id": "image-thread"}}
            if method == "turn/start":
                self.assertEqual({"type": "localImage", "path": str(reference)}, params["input"][1])
                queue = codex.turns["image-thread"]
                item = {
                    "type": "imageGeneration", "status": "completed",
                    "result": b64encode(blob).decode("ascii"), "inputImages": list(observed),
                }
                queue.put({"method": "item/completed", "params": {"turnId": "image-turn", "item": item}})
                queue.put({"method": "turn/completed", "params": {"turn": {"id": "image-turn", "status": "completed"}}})
                return {"turn": {"id": "image-turn"}}
            return {}

        codex._request = send
        self.assertEqual(blob, codex.generate_image("Phong cảnh", {}, [reference])["image"])
        observed.clear()
        with self.assertRaisesRegex(StoryError, "chưa dùng đúng bộ ảnh"):
            codex.generate_image("Phong cảnh", {}, [reference])

    def test_studio_does_not_fall_back_to_native_image_generation(self):
        self.background()
        self.studio.confirm(self.chapter, "2", "approve-script")
        self.background(step="art")
        item = next(row for row in self.view()["images"] if row["kind"] == "background")
        native = ChatGPTLogin("unused", self.data)
        native.generate_image = Mock(side_effect=AssertionError("Unexpected native image request"))
        self.studio.provider = native
        held = self.background()
        self.assertEqual(("waiting", "create-sets"), (held["state"], held["step"]))
        self.assertIn("9Router", held["message"])
        single = self.wait_job(self.studio.start_image(self.chapter, item["id"], item["imageRevision"]))
        self.assertEqual("error", single["state"])
        self.assertIn("9Router", single["message"])
        native.generate_image.assert_not_called()

    def test_flow_2_creates_then_reviews_characters_backgrounds_and_frames(self):
        self.background(step="read")
        self.background(step="write")
        view = self.view()
        script = view["script"]
        scene = script["sections"][0]["scenes"][0]
        scene["cast"].append({"name": "Mây", "outfit": "Áo chàm", "props": ""})
        self.studio.update_script(self.chapter, script, view["scriptRevision"])
        self.background(step="review")
        self.studio.confirm(self.chapter, "2", "approve-script")
        first = self.background()
        self.assertEqual(("waiting", "create-characters"), (first["state"], first["step"]))
        view = self.view()
        rows = {row["action"]: row["status"] for row in view["steps"]["2"]}
        self.assertEqual(("ready", "ready"), (rows["create-characters"], rows["create-sets"]))
        for action in ("approve-characters", "approve-sets", "create-shots", "gemini"):
            self.assertEqual("blocked", rows[action], action)
        self.assertEqual("ready", rows["voice"])
        reference = next(job for job in view["images"] if job["kind"] == "reference")
        self.assertEqual("Chờ mẫu", next(job["status"] for job in view["images"] if job["kind"] == "shot"))

        path = self.data / "new-model.png"
        Image.new("RGB", (160, 90), "#545855").save(path)
        self.chapter.import_image(reference["id"], path, "fixture")
        self.assertEqual("create-sets", self.background()["step"])
        background = next(job for job in view["images"] if job["kind"] == "background")
        self.chapter.import_image(background["id"], path, "fixture")
        self.assertEqual("approve-characters", self.background()["step"])
        self.chapter.approve_image(reference["id"])
        self.assertEqual("approve-sets", self.background()["step"])
        self.assertEqual("Chờ bối cảnh", self.image()["status"])
        self.chapter.approve_image(background["id"])
        self.assertEqual("create-shots", self.background()["step"])
        view = self.view()
        self.assertEqual(["Mây"], [image["name"] for image in view["chapterReferences"]])
        frame = next(job for job in view["images"] if job["kind"] == "shot")
        self.assertEqual("Chờ ảnh", frame["status"])
        self.assertIn("Mây", frame["detailedPrompt"])
        self.assertIn("Áo chàm", frame["detailedPrompt"])
        self.assertIn(scene["lines"][0]["text"], frame["detailedPrompt"])
        self.chapter.import_image(frame["id"], path, "fixture")
        self.assertEqual("gemini", self.background()["step"])
        self.chapter.approve_image(frame["id"])
        rows = {row["action"]: row["status"] for row in self.view()["steps"]["2"]}
        self.assertEqual(("done", "done", "ready"), (rows["approve-characters"], rows["gemini"], rows["voice"]))

        legacy = self.chapter.plan()
        legacy.pop("scene_groups")
        legacy.pop("background_jobs")
        legacy_shot = self.chapter.job(legacy, frame["id"])
        for key in ("group", "image_basis", "size"):
            legacy_shot.pop(key)
        write_json(self.chapter.path / "image-jobs.json", legacy)
        replacement = self.data / "replacement.png"
        Image.new("RGB", (160, 90), "#5a2333").save(replacement)
        self.chapter.import_image(reference["id"], replacement, "fixture")
        self.assertEqual("Đã duyệt", self.image()["status"])
        self.chapter.approve_image(reference["id"])
        self.assertEqual("Cần tạo lại", self.image()["status"])

    def test_reference_audit_is_rechecked_when_review_criteria_change(self):
        self.background()
        self.studio.confirm(self.chapter, "2", "approve-script")
        self.background(step="art")
        tag = self.chapter.add_reference_job("Sư già", "Giữ cùng khuôn mặt qua các góc.")
        source = self.data / "sample.png"
        Image.new("RGB", (1280, 720), "#3f6267").save(source)
        self.chapter.import_image(tag, source, "fixture")
        plan = self.chapter.plan()
        item = self.chapter.job(plan, tag)
        request = self.chapter.image_request(plan, item)
        old_revision = digest(json_text([item["file"], item.get("image_basis"), request["prompt"], []]))
        write_json(image_review.review_file(self.chapter, item), {
            "revision": old_revision, "file": item["file"],
            "issues": [{"code": "identity", "message": "Mẫu không theo tỷ lệ tám đầu."}],
            "prompt": "Chỉnh tỷ lệ.",
        })
        quality = self.image(tag)["quality"]
        self.assertFalse(quality["checked"])
        self.assertEqual([], quality["issues"])
        self.assertEqual("Chờ duyệt", self.image(tag)["status"])

    def test_replacing_an_approved_sample_reruns_only_its_frames_and_the_video(self):
        self.background()
        view = self.view()
        script = view["script"]
        scene = script["sections"][0]["scenes"][0]
        script["sections"][0]["scenes"] = [
            {**scene, "title": title, "cast": [{"name": name, "outfit": "", "props": ""}]}
            for title, name in (("Mây nhìn sông", "Mây"), ("Gió đứng một mình", "Gió"), ("Mây quay lại", "Mây"))
        ]
        self.studio.update_script(self.chapter, script, view["scriptRevision"])
        self.studio.approve_script_manually(self.chapter, self.view()["scriptRevision"])
        self.background(step="art")
        source = self.data / "sample.png"
        Image.new("RGB", (1280, 720), "#3f6267").save(source)
        for item in self.view()["images"]:
            self.chapter.import_image(item["id"], source, "fixture")
            self.chapter.approve_image(item["id"])

        speech = self.data / "voice.wav"
        with wave.open(str(speech), "wb") as file:
            file.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
            file.writeframes(b"\0" * (RATE // 3))
        for line in self.view()["lines"]:
            import_audio(self.chapter, line["id"], speech)
        audio_manifest = self.chapter.path / "audio.json"
        audio_before = audio_manifest.read_bytes()
        self.assertEqual("approve-video", self.background()["step"])
        before = self.view()
        self.studio.confirm(self.chapter, "2", "approve-video", revision=before["candidateRevision"])
        publication = read_json(self.chapter.path / "published.json")
        sample = next(item for item in before["images"] if item["kind"] == "reference" and item["title"] == "Mây")
        tag = sample["id"]

        self.chapter.edit_image_prompt(tag, "Mây đội mũ đi mưa.")
        self.assertEqual("Cần tạo lại", self.image(tag)["status"])
        self.chapter.import_image(tag, source, "fixture")
        self.chapter.approve_image(tag)
        self.assertEqual(publication["plan_hash"], self.chapter.image_plan_hash(self.chapter.plan()))

        image = BytesIO()
        Image.new("RGB", (1280, 720), "#b9703f").save(image, "PNG")
        jobs = []

        def generate(prompt, options, references, **kwargs):
            jobs.append(prompt.split()[2])
            return {"image": image.getvalue(), "model": options["model"]}

        self.provider.generate_image = generate
        self.assertEqual("done", self.wait_job(self.studio.start_image(
            self.chapter, tag, self.image(tag)["imageRevision"],
        ))["state"])
        draft = self.view()
        self.assertEqual([tag], jobs)
        self.assertEqual("Chờ duyệt", self.image(tag)["status"])
        self.assertEqual("Đã duyệt", self.image()["status"])
        self.assertEqual(sample["file"], next(ref["file"] for ref in draft["chapterReferences"] if ref["name"] == "Mây"))
        self.assertTrue(all(row["status"] == "done" for row in draft["steps"]["2"]))

        self.chapter.approve_image(tag)
        after = self.view()
        statuses = {node["id"]: node["status"] for node in after["steps"]["2"]}
        self.assertEqual(("done", "done", "done", "ready", "blocked", "blocked"), tuple(
            statuses[key] for key in ("art", "approve-sets", "voice", "create-shots", "gemini", "render")
        ))
        self.assertEqual("Đã duyệt", self.image("s002")["status"])
        pending = {item["id"]: item["imageRevision"] for item in after["images"] if item["status"] == "Cần tạo lại"}
        self.assertEqual({"s001", "s003"}, set(pending))
        batch = self.wait_job(self.studio.start_image_batch(self.chapter, "shot", pending))
        self.assertEqual("done", batch["state"], batch["message"])
        # The sample must come first. These two independent shots can start in either order.
        self.assertEqual(tag, jobs[0])
        self.assertCountEqual(["s001", "s003"], jobs[1:])
        revisions = {item["id"]: item["imageRevision"] for item in self.view()["images"] if item["status"] == "Chờ duyệt"}
        self.assertEqual(2, self.studio.approve_image_batch(self.chapter, "shot", revisions))
        resumed = self.background()
        self.assertEqual({"2:render", "2:approve-video"}, set(resumed["stepRuns"]))
        self.assertNotEqual(publication["video"], read_json(self.chapter.path / "studio" / "candidate.json")["video"])
        self.assertEqual(audio_before, audio_manifest.read_bytes())
        self.assertEqual(publication, read_json(self.chapter.path / "published.json"))

    def test_image_batches_resume_missing_shots_and_approve_only_current_images(self):
        self.background(step="read")
        self.background(step="write")
        view = self.view()
        script = view["script"]
        scene = script["sections"][0]["scenes"][0]
        script["sections"][0]["scenes"] = [
            {**scene, "title": "Bến vắng"},
            {**scene, "title": "Mặt sông"},
            {**scene, "title": "Hai bạn", "cast": [
                {"name": name, "outfit": "Áo chàm", "props": ""} for name in ("Mây", "Gió")
            ]},
        ]
        self.studio.update_script(self.chapter, script, view["scriptRevision"])
        self.studio.approve_script_manually(self.chapter, self.view()["scriptRevision"])
        self.background(step="art")

        picture = BytesIO()
        Image.new("RGB", (1280, 720), "#234251").save(picture, "PNG")
        background = self.data / "background.png"
        Image.new("RGB", (160, 90), "#f3b599").save(background)
        self.approve_sets(background)
        calls = []

        def generate(prompt, options, references, **kwargs):
            tag = prompt.split()[2]
            calls.append(tag)
            if tag == "s002" and calls.count(tag) == 1:
                raise StoryError("Đã hết hạn mức thử nghiệm.")
            if tag == "s002":
                self.assertEqual(2, len(references))
                self.assertTrue(any(path.name.startswith("s001-") for path in references))
            if tag == "s003":
                self.assertEqual(4, len(references))
            return {"image": picture.getvalue(), "model": options["model"]}

        self.provider.generate_image = generate

        def revisions(kind, status):
            statuses = {status, "Cần tạo lại"} if status == "Chờ ảnh" else {status}
            return {item["id"]: item["imageRevision"] for item in self.view()["images"]
                    if item["kind"] == kind and item["status"] in statuses}

        def generate_batch(kind):
            return self.wait_job(self.studio.start_image_batch(self.chapter, kind, revisions(kind, "Chờ ảnh")))

        self.assertEqual({"s001", "s002"}, set(revisions("shot", "Chờ ảnh")))
        failed = generate_batch("shot")
        self.assertEqual(("error", 1, "s002"), (failed["state"], failed["value"]["completed"], failed["value"]["current"]))
        self.assertEqual(["s001", "s002"], calls)
        self.assertEqual({"s001"}, set(revisions("shot", "Chờ duyệt")))
        self.assertEqual({"s003"}, set(revisions("shot", "Chờ mẫu")))
        self.assertEqual("done", generate_batch("shot")["state"])
        self.assertEqual(["s001", "s002", "s002"], calls)

        old = revisions("shot", "Chờ duyệt")
        self.chapter.edit_image_prompt("s001", "Chiều muộn trên bến vắng.")
        with self.assertRaisesRegex(StoryError, "Danh sách ảnh vừa thay đổi"):
            self.studio.approve_image_batch(self.chapter, "shot", old)
        self.assertEqual("Cần tạo lại", self.image()["status"])
        self.assertEqual("done", generate_batch("shot")["state"])
        self.assertEqual({"s001", "s002"}, set(revisions("shot", "Chờ duyệt")))
        self.assertEqual(2, self.studio.approve_image_batch(self.chapter, "shot", revisions("shot", "Chờ duyệt")))

        models = generate_batch("reference")
        self.assertEqual(("done", 2), (models["state"], models["value"]["completed"]))
        self.assertEqual(2, self.studio.approve_image_batch(
            self.chapter, "reference", revisions("reference", "Chờ duyệt"),
        ))
        self.assertEqual({"s003"}, set(revisions("shot", "Chờ ảnh")))
        self.assertEqual("done", generate_batch("shot")["state"])
        self.assertEqual(1, self.studio.approve_image_batch(self.chapter, "shot", revisions("shot", "Chờ duyệt")))
        nodes = {node["action"]: node for node in self.view()["steps"]["2"]}
        self.assertEqual("ready", nodes["voice"]["status"])
        self.assertEqual([QA_MODEL], nodes["create-shots"]["lastRun"]["models"])
        audits = [options for schema, _, options in self.provider.requests if schema == image_review.SCORED_REVIEW_SCHEMA]
        self.assertTrue(audits)
        for options in audits:
            self.assertEqual({"model": QA_MODEL, "effort": QA_EFFORT}, options)

    def test_existing_image_gate_migrates_without_rebuilding_a_valid_video(self):
        old_flow = default_flow("2")
        old_flow["nodes"] = [node for node in old_flow["nodes"] if node["action"] not in {"approve-characters", "approve-sets"}]
        gate = next(node for node in old_flow["nodes"] if node["action"] == "gemini")
        gate.update(title=LEGACY_IMAGE_GATE[0], description=LEGACY_IMAGE_GATE[1], after=["art"],
                    settings={"model": "previous-model"}, note="Prompt chung")
        next(node for node in old_flow["nodes"] if node["id"] == "voice")["after"] = ["gemini"]
        next(node for node in old_flow["nodes"] if node["id"] == "render")["after"] = ["voice"]
        folder = self.store.story_dir(self.story) / "studio"
        write_json(folder / "flow-2.json", old_flow)
        previous = {node["id"]: node for node in ChapterState(self.chapter).nodes("2", old_flow, {})}
        current = self.view()
        nodes = {node["id"]: node for node in current["steps"]["2"]}
        for group in ("characters", "sets"):
            self.assertEqual(["art"], nodes["create-" + group]["after"])
            self.assertEqual(["create-" + group], nodes["approve-" + group]["after"])
        self.assertEqual(["approve-characters", "approve-sets"], nodes["create-shots"]["after"])
        self.assertEqual(["create-shots"], nodes["gemini"]["after"])
        self.assertEqual(["approve-script"], nodes["voice"]["after"])
        self.assertEqual(["gemini", "voice"], nodes["render"]["after"])
        self.assertEqual("Duyệt khung truyện", nodes["gemini"]["title"])
        self.assertEqual("Prompt chung", nodes["gemini"]["note"])
        self.assertEqual("previous-model", nodes["approve-characters"]["settings"]["model"])
        for tag in ("art", "gemini"):
            self.assertEqual(previous[tag]["mark"], nodes[tag]["mark"])
        self.studio.set_flow(self.story, "2", current["flows"]["2"])
        self.assertEqual(current["flows"]["2"], self.view()["flows"]["2"])
        self.background()
        self.finalize_artifacts()
        self.assertEqual("approve-video", self.background()["step"])
        self.studio.confirm(self.chapter, "2", "approve-video", revision=self.view()["candidateRevision"])
        saved = self.chapter.path / "studio" / "steps.json"
        records = read_json(saved)
        legacy_mark = next(row["mark"] for row in ChapterState(self.chapter).nodes("2", old_flow, {}) if row["id"] == "render")
        self.assertNotEqual(records["2:render"]["mark"], legacy_mark)
        records["2:render"]["mark"] = legacy_mark
        write_json(saved, records)
        self.assertEqual({}, self.background()["stepRuns"])

    def test_visual_repair_uses_current_image_and_leaves_flagged_frames_out_of_batch_approval(self):
        self.background()
        self.studio.confirm(self.chapter, "2", "approve-script")
        self.background(step="art")
        self.configure("render", settings={"resolution": "1080p"})
        source = self.data / "background.png"
        Image.new("RGB", (160, 90), "#244057").save(source)
        self.approve_sets(source)
        picture = self.data / "shot.png"
        Image.new("RGB", (320, 180), "#4b7a71").save(picture)
        draft = self.image()
        self.studio.upload(self.chapter, "image", draft["id"], picture, "nhap-tep", revision=draft["imageRevision"])
        uploaded = self.wait_job(self.view()["imageJob"])
        self.assertEqual("done", uploaded["state"], uploaded["message"])
        self.assertTrue(self.image()["quality"]["checked"])
        model_turn = self.provider.turn

        def inspect(prompt, options, *, schema=None, emit, **kwargs):
            if schema != image_review.SCORED_REVIEW_SCHEMA:
                return model_turn(prompt, options, schema=schema, emit=emit, **kwargs)
            self.assertEqual(2, len(kwargs["images"]))
            original = kwargs["images"][0].name.startswith("s001-" + digest(picture.read_bytes())[:12])
            result = model_turn(prompt, options, schema=schema, emit=emit, **kwargs)
            if original:
                report = json.loads(result["text"])
                report.update(issues=[{"code": "background", "severity": "error", "impact": 9, "box": None,
                                       "message": "Cầu gỗ lệch sang bờ đối diện."}],
                              prompt="Đưa cầu về vị trí trên ảnh chuẩn.", repair_scope="FULL_REGEN")
                result["text"] = json.dumps(report)
            return result

        self.provider.turn = inspect
        current = self.image()
        self.assertEqual("done", self.wait_job(self.studio.start_image_audit(
            self.chapter, current["id"], current["imageRevision"],
        ))["state"])
        current = self.image()
        self.assertEqual(["background"], [issue["code"] for issue in current["quality"]["issues"]])
        self.assertTrue(current["quality"]["sizeNotice"])
        self.assertFalse(current["quality"]["canUpscale"])
        self.assertNotIn("1920", current["quality"]["prompt"])
        self.assertIn("Đưa cầu về", current["quality"]["prompt"])
        with self.assertRaises(StoryError):
            self.studio.approve_image_batch(self.chapter, "shot", {"s001": current["imageRevision"]})

        generated = BytesIO()
        Image.new("RGB", (1280, 720), "#674642").save(generated, "PNG")

        def repair(prompt, options, references, **kwargs):
            self.assertIn("Giữ nét mực, đưa cầu về gần bờ.", prompt)
            self.assertEqual((320, 180), kwargs["size"])
            self.assertIn(self.store.asset(current["file"]), references)
            return {"image": generated.getvalue(), "model": options["model"]}

        self.provider.generate_image = repair
        self.assertEqual("done", self.wait_job(self.studio.start_image(
            self.chapter, current["id"], current["imageRevision"], repair="Giữ nét mực, đưa cầu về gần bờ."
        ))["state"])
        current = self.image()
        self.assertTrue(current["quality"]["canUpscale"])
        self.assertEqual([], current["quality"]["issues"])
        self.assertEqual("", current["quality"]["prompt"])
        self.assertEqual("done", self.wait_job(self.studio.start_image_audit(
            self.chapter, current["id"], current["imageRevision"], upscale=True,
        ))["state"])
        current = self.image()
        self.assertEqual([1920, 1080], current["quality"]["size"])
        if not current["quality"]["checked"]:
            with self.assertRaises(StoryError):
                self.studio.approve_image(self.chapter, current["id"], current["imageRevision"])
            audited = self.wait_job(self.studio.start_image_audit(self.chapter, current["id"], current["imageRevision"]))
            self.assertEqual("done", audited["state"], audited["message"])
            current = self.image()
        self.assertTrue(current["quality"]["checked"])
        self.assertEqual([], current["quality"]["issues"])
        self.assertEqual(1, self.studio.approve_image_batch(self.chapter, "shot", {"s001": current["imageRevision"]}))
        self.configure("voice", settings={"voiceMode": "manual"})
        speech = self.data / "voice.wav"
        with wave.open(str(speech), "wb") as file:
            file.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
            file.writeframes(b"\0" * (RATE // 2))
        import_audio(self.chapter, "s001-l01", speech)
        self.background(step="render")
        output = read_json(self.chapter.path / "studio" / "candidate.json")
        frame = self.data / "frame.png"
        ffmpeg("-i", self.store.asset(output["video"]), "-frames:v", "1", frame)
        with Image.open(frame) as rendered:
            self.assertEqual((1920, 1080), rendered.size)

    def test_scene_variant_and_staging_only_reopen_frames_in_the_edited_group(self):
        self.background("2")
        view = self.view()
        script = view["script"]
        scene = script["sections"][0]["scenes"][0]
        script["sections"][0]["scenes"] = [
            scene, {**scene, "narrative_mode": "suy-nghi", "title": "Nhìn ra sông trong ý nghĩ"},
        ]
        self.studio.update_script(self.chapter, script, view["scriptRevision"])
        self.studio.approve_script_manually(self.chapter, self.view()["scriptRevision"])
        self.background(step="art")
        path = self.data / "background.png"
        Image.new("RGB", (160, 90), "#4e6856").save(path)
        groups = self.view()["sceneGroups"]
        self.assertEqual([["s001"], ["s002"]], [group["shots"] for group in groups])
        self.assertEqual(groups[0]["background"], groups[1]["background"])
        group = groups[1]
        self.studio.edit_scene_group(self.chapter, group["id"], group["revision"], "Bến sau lũ", "Cầu trôi nửa nhịp.", "")
        variant = next(job for job in self.view()["images"] if job.get("variant") == "Bến sau lũ")
        self.assertEqual("Chờ bối cảnh", variant["status"])
        self.approve_sets(path)
        self.assertEqual(["base"], [item["role"] for item in self.image(variant["id"])["referenceImages"]])
        for tag in ["s001", "s002"]:
            self.chapter.import_image(tag, path, "fixture")
            self.chapter.approve_image(tag)
        self.assertEqual(["background"], [item["role"] for item in self.image("s002")["referenceImages"]])

        group = self.view()["sceneGroups"][1]
        self.studio.edit_scene_group(self.chapter, group["id"], group["revision"], group["variant"], "Mây nhìn về phía cầu.", "")
        self.assertEqual("Đã duyệt", self.image()["status"])
        self.assertEqual("Cần tạo lại", self.image("s002")["status"])
