"""Offline end-to-end checks of Studio's image batch jobs."""
import json
import re
import tempfile
import unittest
from contextlib import contextmanager
from io import BytesIO
from pathlib import Path
from threading import Barrier, Lock
from types import SimpleNamespace

from PIL import Image

from truyen_ai import image_review
from truyen_ai.store import Store, StoryError, digest, json_text, write_json
from truyen_ai.studio import Studio


# Six unrelated shots force a second wave. Ten allow two full pools at once.
TEN_SHOTS = tuple(f"s{i:03d}" for i in range(1, 11))
TAGS = TEN_SHOTS[:6]
SIZE = (1280, 720)


class Stage:
    """Hold the first wave until all expected calls are inside the fake provider."""
    def __init__(self, overlap=None, *, second_wave=False, parallel=5):
        self.ready = Barrier(parallel, timeout=30)
        self.overlap = overlap
        self.second_wave = second_wave
        self.lock = Lock()
        self.calls = {}
        self.active = self.peak = 0

    @contextmanager
    def call(self, prompt, paths):
        tag = re.search(r"Mã việc (s\d+)", prompt).group(1)
        with self.lock:
            if tag in self.calls:
                raise AssertionError(f"Repeated provider call for {tag}")
            self.calls[tag] = (prompt, list(paths))
            first_wave = len(self.calls) <= self.ready.parties
            self.active += 1
            self.peak = max(self.peak, self.active)
        try:
            if first_wave:
                self.ready.wait()
            if self.overlap and first_wave != self.second_wave:
                self.overlap.wait()
            yield tag
        finally:
            with self.lock:
                self.active -= 1


def png(color, size=SIZE):
    stream = BytesIO()
    Image.new("RGB", size, color).save(stream, "PNG")
    return stream.getvalue()


class ImageBatchTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.store = Store(self.root)
        self.store.add_story("song", "Bến sông")
        self.store.add_chapter("song", 1, "Chương 1", "Mây đi qua bến sông.")
        self.create, self.audit = Stage(), Stage()
        self.output = {tag: png((i, 40, 60)) for i, tag in enumerate(TEN_SHOTS)}
        provider = SimpleNamespace(
            supports_parallel_turns=True, image_model="fixture-image",
            status=lambda **kw: {"state": "connected"},
            options=lambda model, effort: {"model": "fixture-vision"},
            generate_image=self.generate, turn=self.review,
        )
        self.studio = Studio(self.store, SimpleNamespace(timeout=60), provider=provider)
        self.addCleanup(self.studio.jobs.shutdown, timeout=60)
        self.chapter = self.studio.chapter("song", 1)
        self.original = self.root / "original.png"
        self.original.write_bytes(png("navy"))

    def generate(self, prompt, options, references, **kwargs):
        self.assertEqual(SIZE, kwargs["size"])
        with self.create.call(prompt, references) as tag:
            return {"image": self.output[tag], "model": "fixture-image"}

    def review(self, prompt, options, *, schema, images, emit, **kwargs):
        self.assertEqual(image_review.SCORED_REVIEW_SCHEMA, schema)
        with self.audit.call(prompt, images):
            emit(usage={"total": {"totalTokens": 7}})
            return {"model": "fixture-vision", "text": json.dumps({
                "issues": [], "notes": [], "prompt": "", "edit_instruction_en": "",
                "suspect_asset_id": "", "repair_scope": "NONE",
            })}

    def prepare_storyboard(self, timelines):
        scenes = [{
            "title": f"Bến {index}", "timeline": timeline,
            "location": "Bến sông",
            "shot": f"Mây ngồi trên bậc đá thứ {index}.", "narrative_mode": "hien-tai",
            "cast": [{"name": "Mây", "props": "", "outfit": "Áo chàm"}],
            "lines": [{"speaker": "Mây", "listener": "", "text": "Tôi đợi ở đây."}],
        } for index, timeline in enumerate(timelines, 1)]
        script = {"sections": [{"segment_id": "d001", "scenes": scenes}]}
        run = self.chapter
        write_json(run.path / "segments.json", {"source_hash": digest(run.source()), "segments": [run.source()]})
        write_json(run.path / "script.json", script)
        run.approve_manually(digest(json_text(script)))
        plan = run.prepare(local_prompts=True)
        self.assertEqual(len(set(timelines)), len(plan["scene_groups"]))
        return plan

    def prepare(self, mode, *, consecutive=False, tags=TAGS):
        # Distinct timelines give independent groups on one approved set unless
        # these shots deliberately depend on their predecessor for continuity.
        count = len(tags) if consecutive else max(len(tags), 10 if mode == "repair" else 8)
        run = self.chapter
        plan = self.prepare_storyboard(["hien-tai" if consecutive else f"hien-tai-{i}" for i in range(1, count + 1)])
        for item in run.image_jobs(plan):
            tag = item["id"]
            if mode == "create" and tag in tags:
                continue
            run.import_image(tag, self.original, "fixture")
            if item["kind"] != "shot" or tag == "s008":
                run.approve_image(tag)

        plan = run.plan()
        self.old = {item["id"]: item for item in plan["jobs"] if item["kind"] == "shot"}
        self.refs = {tag: run.reference_paths(plan, self.old[tag]) for tag in tags}
        self.assertEqual(2, len(self.refs[TAGS[0]]))
        # s007 already passed QA. s008 is approved. s009 needs a source fix and s010 is unchecked.
        for tag, item in self.old.items():
            if tag in tags and mode != "repair":
                continue
            if tag != "s007" and not (mode == "repair" and (tag in tags or tag == "s009")):
                continue
            scope = {"s007": "NONE", "s009": "FIX_BASE_ASSET"}.get(tag, "FULL_REGEN")
            write_json(image_review.review_file(run, item), {
                "file": item["file"], "image_basis": item["image_basis"], "scored": True,
                "revision": image_review.review_input(run, plan, item)[-1],
                "issues": [] if tag == "s007" else [
                    {"code": "identity", "message": "Sai nét mặt.", "severity": "error", "impact": 10}],
                "prompt": "" if tag == "s007" else f"Khôi phục góc mặt {tag}.", "repair_scope": scope,
                "suspect_asset_id": self.refs[TAGS[0]][0].name if tag == "s009" else "",
            })
        self.untouched = {tag: self.report(tag) for tag in self.old if tag not in tags}
        return {tag: run.image_request(plan, self.old[tag])["revision"] for tag in tags}

    def report(self, tag):
        path = image_review.review_file(self.chapter, self.old[tag])
        return path.read_bytes() if path.is_file() else None

    def wait_finished(self, started):
        jobs = self.studio.jobs
        with jobs.lock:
            self.assertTrue(jobs.lock.wait_for(lambda: jobs.get(started["id"])["ended"] is not None, timeout=90))
            return jobs.get(started["id"])

    def wait_batch(self, started, count):
        job = self.wait_finished(started)
        self.assertEqual("done", job["state"], job["message"])
        self.assertEqual((count, count), (job["value"]["completed"], job["value"]["total"]))
        return job

    def check_batch(self, start, mode, *args):
        revisions = self.prepare(mode)
        with self.assertRaises(StoryError):
            start(self.chapter, "shot", {**revisions, "s003": "0" * 64}, *args)
        self.assertFalse(self.create.calls or self.audit.calls)
        job = self.wait_batch(start(self.chapter, "shot", revisions, *args), len(TAGS))
        self.assertEqual(6 * 7, job["usage"]["totalTokens"])
        self.assertEqual(5, self.audit.peak)
        self.assertEqual(set(TAGS), set(self.audit.calls))
        self.assertEqual(0 if mode == "audit" else 5, self.create.peak)
        self.assertEqual(set() if mode == "audit" else set(TAGS), set(self.create.calls))

        plan = self.chapter.plan()
        for tag, report in self.untouched.items():
            self.assertEqual(self.old[tag], self.chapter.job(plan, tag))
            self.assertEqual(report, self.report(tag))
        for tag in TAGS:
            current = self.chapter.job(plan, tag)
            self.assertEqual("Chờ duyệt", self.chapter.job_status(plan, current))
            result = self.store.asset(current["file"])
            qa = image_review.summary(self.chapter, plan, current, SIZE)
            self.assertTrue(qa["checked"] and qa["scored"])
            self.assertEqual([], qa["issues"])
            expected = [result, *self.refs[tag]]
            if mode == "audit":
                self.assertEqual(self.old[tag], current)
            else:
                self.assertEqual(self.output[tag], result.read_bytes())
                prompt, attachments = self.create.calls[tag]
                if mode == "repair":
                    before = self.old[tag]["file"]
                    self.assertEqual([self.store.asset(before), *self.refs[tag]], attachments)
                    self.assertEqual(before, current["image_repair"]["before"])
                    self.assertNotIn("guard", current["image_repair"])
                    expected.append(self.store.asset(before))
                    self.assertEqual([tag], [key for key, text in args[0].items() if text in prompt])
                else:
                    self.assertEqual(self.refs[tag], attachments)
            self.assertEqual(expected, self.audit.calls[tag][1])

    def test_quota_error_stops_generation_waiting_for_a_slot(self):
        revisions = self.prepare("create", tags=TEN_SHOTS)

        def fail(prompt, options, references, **kwargs):
            with self.create.call(prompt, references):
                raise StoryError("Hết hạn mức.")

        self.studio.provider.generate_image = fail
        started = self.studio.start_image_batch(self.chapter, "shot", revisions)
        jobs = self.studio.jobs
        with jobs.lock:
            self.assertTrue(jobs.lock.wait_for(lambda: jobs.get(started["id"])["ended"] is not None, timeout=60))
            job = jobs.get(started["id"])
        self.assertEqual(("error", "Hết hạn mức."), (job["state"], job["message"]))
        self.assertEqual(5, len(self.create.calls))
        self.assertFalse(self.audit.calls)
        self.assertFalse(job["value"]["generating"])
        self.assertEqual(0, job["value"]["completed"])

    def test_generate_and_review_independent_shots(self):
        self.check_batch(self.studio.start_image_batch, "create")

    def start_auto(self, plan, previous, *, fail="", native=SIZE, target=SIZE):
        run = self.chapter
        items = run.image_jobs(plan)
        revisions = {item["id"]: run.image_request(plan, item)["revision"] for item in items}
        assets = {item["kind"]: item["id"] for item in items if item["kind"] != "shot"}
        self.assertEqual({"reference", "background"}, set(assets))
        outputs = {item["id"]: png((i, 80, 120), native) for i, item in enumerate(items)}
        self.calls = []

        def check_inputs(stage, prompt, paths):
            tag = re.search(r"Mã việc (\S+)", prompt).group(1)
            self.calls.append((stage, tag))
            current = run.plan()
            item = run.job(current, tag)
            if stage == "review":
                self.assertEqual(self.store.asset(item["file"]), paths[0])
                paths = paths[1:]
            if item["kind"] == "shot":
                required = [*assets.values()]
                if tag in previous:
                    required.append(previous[tag])
                for key in required:
                    dependency = run.job(current, key)
                    self.assertEqual("Đã duyệt", run.job_status(current, dependency), (stage, tag, key))
                    self.assertIn(self.store.asset(dependency["file"]), paths)
            return tag

        def generate(prompt, options, references, **kwargs):
            tag = check_inputs("generate", prompt, references)
            self.assertEqual(None if tag == assets["reference"] else target, kwargs["size"])
            return {"image": outputs[tag], "model": "fixture-image"}

        def review(prompt, options, *, images, **kwargs):
            tag = check_inputs("review", prompt, images)
            self.assertEqual(images[0].read_bytes(), outputs[tag])
            result = {"issues": [], "notes": [], "prompt": "", "edit_instruction_en": "",
                      "suspect_asset_id": "", "repair_scope": "NONE"}
            if tag == fail:
                result.update(issues=[{"code": "identity", "message": "Mẫu nhân vật sai.", "severity": "error",
                                       "impact": 10, "box": None}], prompt="Kiểm tra mẫu nhân vật.",
                              repair_scope="FIX_BASE_ASSET", suspect_asset_id=assets["reference"])
            return {"model": "fixture-vision", "text": json.dumps(result)}

        self.studio.provider.generate_image = generate
        self.studio.provider.turn = review
        return self.studio.start_image_auto_batch(run, revisions)

    def test_auto_all_approves_missing_assets_and_each_previous_shot_before_use(self):
        run = self.chapter
        plan = self.prepare_storyboard(["hien-tai"] * 3)
        self.assertTrue(all(not item["file"] for item in run.image_jobs(plan)))
        started = self.start_auto(plan, {"s002": "s001", "s003": "s002"})
        self.wait_batch(started, 5)
        assets = [item["id"] for item in run.image_jobs(plan) if item["kind"] != "shot"]
        self.assertCountEqual([(stage, tag) for tag in assets for stage in ("generate", "review")], self.calls[:4])
        self.assertEqual([(stage, tag) for tag in TAGS[:3] for stage in ("generate", "review")], self.calls[4:])
        plan = run.plan()
        for item in run.image_jobs(plan):
            self.assertEqual("Đã duyệt", run.job_status(plan, item), item["id"])
            self.assertTrue(image_review.summary(run, plan, item, SIZE)["checked"])

    def test_full_hd_keeps_native_frames_and_their_reviews_even_if_router_ignores_size(self):
        run = self.chapter
        plan = self.prepare_storyboard(["hien-tai"] * 2)
        flow = self.studio._flows(run.story_id)["2"]
        next(n for n in flow["nodes"] if n["action"] == "render")["settings"]["resolution"] = "1080p"
        self.studio.set_flow(run.story_id, "2", flow)
        target = (1920, 1080)
        self.wait_batch(self.start_auto(plan, {"s002": "s001"}, native=(1672, 941), target=target), 4)
        self.assertEqual(8, len(self.calls))
        plan = run.plan()
        for item in run.image_jobs(plan):
            self.assertEqual("Đã duyệt", run.job_status(plan, item))
            self.assertEqual("9router-image", item["origin"])
            self.assertEqual([1672, 941], item["size"])
            quality = image_review.summary(run, plan, item, target)
            self.assertTrue(quality["checked"])
            self.assertFalse(quality["issues"] or quality["sizeNotice"] or quality["canUpscale"])
            self.assertFalse(quality["prompt"])
            smaller = image_review.summary(run, plan, item, SIZE)
            self.assertTrue(smaller["checked"] and not smaller["issues"])

    def test_auto_all_holds_only_successors_of_the_failed_shot(self):
        run = self.chapter
        plan = self.prepare_storyboard(["hien-tai", "hien-tai", "qua-khu"])
        for item in run.image_jobs(plan):
            if item["kind"] != "shot":
                run.import_image(item["id"], self.original, "fixture")
                run.approve_image(item["id"])
        plan = run.plan()
        before = run.job(plan, "s002")
        job = self.wait_finished(self.start_auto(plan, {"s002": "s001"}, fail="s001"))
        self.assertEqual("waiting", job["state"], job["message"])
        self.assertCountEqual([(stage, tag) for tag in ("s001", "s003") for stage in ("generate", "review")],
                              self.calls)
        plan = run.plan()
        first = run.job(plan, "s001")
        self.assertEqual("Chờ duyệt", run.job_status(plan, first))
        self.assertEqual("FIX_BASE_ASSET", image_review.summary(run, plan, first, SIZE)["repairScope"])
        self.assertEqual(before, run.job(plan, "s002"))
        self.assertFalse(image_review.review_file(run, before).exists())
        self.assertEqual("Đã duyệt", run.job_status(plan, run.job(plan, "s003")))

    def test_five_creations_continue_while_five_reviews_are_in_flight(self):
        revisions = self.prepare("create", tags=TEN_SHOTS)
        # A single pool, or waiting for all QA before more generation, cannot
        # satisfy this rendezvous. No wall-clock speed assertions are needed.
        overlap = Barrier(10, timeout=30)
        self.create = Stage(overlap, second_wave=True)
        self.audit = Stage(overlap)
        self.wait_batch(self.studio.start_image_batch(self.chapter, "shot", revisions), len(TEN_SHOTS))
        for stage in (self.create, self.audit):
            self.assertEqual(5, stage.peak)
            self.assertEqual(set(TEN_SHOTS), set(stage.calls))

    def test_audit_only_missing_reports(self):
        self.check_batch(self.studio.start_image_audit_batch, "audit")

    def test_audit_all_rechecks_only_the_neighbor_with_a_new_reference(self):
        revisions = self.prepare("audit", consecutive=True, tags=TAGS[:3])
        run = self.chapter
        plan = run.plan()
        paths = {tag: self.store.asset(item["file"]) for tag, item in self.old.items()}
        # s002 passed without a usable predecessor. Its pass made it available
        # as the previous frame for s003 before this batch was requested.
        for tag in ("s002", "s003"):
            item = self.old[tag]
            write_json(image_review.review_file(run, item), {
                "file": item["file"], "image_basis": item["image_basis"], "scored": True,
                "revision": image_review.review_input(run, plan, item)[-1],
                "issues": [], "prompt": "", "repair_scope": "NONE",
            })
        self.assertIsNone(self.report("s001"))
        self.assertNotIn(paths["s001"], run.reference_paths(plan, self.old["s002"]))
        self.assertIn(paths["s002"], run.reference_paths(plan, self.old["s003"]))
        last_report = self.report("s003")
        self.create, self.audit = Stage(parallel=1), Stage(parallel=1)
        self.wait_batch(self.studio.start_image_audit_batch(run, "shot", {"s001": revisions["s001"]}), 2)
        self.assertFalse(self.create.calls)
        self.assertEqual(["s001", "s002"], list(self.audit.calls))
        self.assertIn(paths["s001"], self.audit.calls["s002"][1])
        self.assertEqual(last_report, self.report("s003"))
        plan = run.plan()
        for tag, original in self.old.items():
            item = run.job(plan, tag)
            self.assertEqual(original, item)
            self.assertEqual("Chờ duyệt", run.job_status(plan, item))
            self.assertTrue(image_review.summary(run, plan, item, SIZE)["checked"])

    def test_repair_uses_individual_edits_and_rechecks_against_each_original(self):
        repairs = {tag: f"Khôi phục góc mặt {tag}." if i % 2 else f"Chỉnh riêng trán và mắt {tag}."
                   for i, tag in enumerate(TAGS)}
        self.check_batch(self.studio.start_image_repair_batch, "repair", repairs)

    def check_consecutive_repair(self, *, still_bad):
        revisions = self.prepare("repair", consecutive=True, tags=TAGS[:2])
        run = self.chapter
        plan = run.plan()
        repairs = {tag: image_review.summary(run, plan, item, SIZE)["prompt"] for tag, item in self.old.items()}
        self.assertTrue(all(repairs.values()))
        old = {tag: self.store.asset(item["file"]) for tag, item in self.old.items()}
        self.assertNotIn(old["s001"], self.refs["s002"])
        updated = "Chỉnh hướng mắt theo bậc đá vừa được sửa."
        calls, outputs = [], {}

        def generate(prompt, options, references, **kwargs):
            tag = re.search(r"Mã việc (s\d+)", prompt).group(1)
            calls.append(("repair", tag))
            self.assertEqual(old[tag], references[0])
            if tag == "s002":
                self.assertIn(outputs["s001"], references)
                self.assertIn(updated, prompt)
                self.assertNotIn(repairs[tag], prompt)
            return {"image": self.output[tag], "model": "fixture-image"}

        def review(prompt, options, *, images, **kwargs):
            tag = re.search(r"Mã việc (s\d+)", prompt).group(1)
            recheck = images[0] == old[tag]
            calls.append(("recheck" if recheck else "verify", tag))
            if tag == "s002":
                self.assertIn(outputs["s001"], images)
            if not recheck:
                self.assertEqual(self.output[tag], images[0].read_bytes())
                self.assertEqual(old[tag], images[-1])
                outputs[tag] = images[0]
            result = {"issues": [], "notes": [], "prompt": "", "edit_instruction_en": "",
                      "suspect_asset_id": "", "repair_scope": "NONE"}
            if recheck and still_bad:
                result.update(issues=[{"code": "acting", "message": "Hướng mắt sai.", "severity": "error",
                                       "impact": 10, "box": None}], prompt=updated, repair_scope="FULL_REGEN")
            return {"model": "fixture-vision", "text": json.dumps(result)}

        self.studio.provider.generate_image = generate
        self.studio.provider.turn = review
        self.wait_batch(self.studio.start_image_repair_batch(run, "shot", revisions, repairs), 2)
        expected = [("repair", "s001"), ("verify", "s001"), ("recheck", "s002")]
        if still_bad:
            expected += [("repair", "s002"), ("verify", "s002")]
        self.assertEqual(expected, calls)
        plan = run.plan()
        for tag in revisions:
            item = run.job(plan, tag)
            self.assertEqual("Chờ duyệt", run.job_status(plan, item))
            self.assertEqual(outputs.get(tag, old[tag]), self.store.asset(item["file"]))
            report = image_review.summary(run, plan, item, SIZE)
            self.assertTrue(report["checked"])
            self.assertEqual([], report["issues"])
        if not still_bad:
            self.assertNotIn("image_repair", run.job(plan, "s002"))

    def test_repaired_previous_shot_can_clear_the_next_without_regeneration(self):
        self.check_consecutive_repair(still_bad=False)

    def test_repaired_previous_shot_forces_fresh_suggestion_before_the_next_edit(self):
        self.check_consecutive_repair(still_bad=True)
