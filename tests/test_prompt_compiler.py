"""Projection tests use local fixtures only. No API, account or live data required."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import unittest
from unittest.mock import patch

from truyen_ai import prompt_compiler as pc
from truyen_ai.prompt_library import image_prompt_file
from truyen_ai.store import write_json
import test_visual_locks as fixtures


def drawing(phase="build"):
    return dict(shot="Lam còn đứng trên bậc bên trái.", continuous=True,
                cast=[dict(form="lam", name="Lam", outfit="Áo xanh", props="Khăn bạc")],
                performance={"lam": dict(movement="Lao đi rồi trở về", effects="Vệt tím", limits="Không đổi màu")},
                motion=dict(kind="power", phase=phase, intent="Lao đi", residue="Mặt cầu còn ướt"),
                combat=dict(kind="power", level=3, turn="Qua bờ", outcome="Đã đến đích", effects="high",
                            roles={"lam": dict(palette="Xanh", limits="Không đổi màu", signature="Hào quang")},
                            skills=[dict(name="Mây", form="lam", owner="Lam", status="approved", effect="Sương dày")],
                            vfx=dict(body="Tóc bay", energy="Sắc ngọc", motion="Dải xoáy",
                                     impact="Điểm sáng", surroundings="Lá rung", residue="Sỏi đọng")))


def project(scene):
    return pc.compile_frame(scene, dict(prompt=scene["shot"]), scene["shot"])


class ProjectionTests(unittest.TestCase):
    def test_only_the_visible_instant_and_authorized_effects(self):
        for phase, allowed in dict(build=["energy"], rush=["body", "energy", "motion"],
                peak=["body", "energy", "motion", "impact", "surroundings"],
                echo=["surroundings", "residue"], pause=["residue"]).items():
            with self.subTest(phase=phase):
                scene = drawing(phase)
                result = project(scene)
                prompt = "\n".join(result.guidance)
                self.assertIn("Mặt cầu còn ướt", prompt)
                self.assertNotIn("Lao đi", prompt)
                self.assertNotIn("Qua bờ", prompt)
                self.assertNotIn("Đã đến đích", prompt)
                self.assertEqual("Sương dày" in prompt, phase=="peak")
                self.assertEqual("Năng lực trong khung" in prompt, phase not in ("echo","pause"))
                for key, value in scene["combat"]["vfx"].items():
                    self.assertEqual(value in prompt, key in allowed, key)

    def test_hidden_actor_or_unverified_power_does_not_transfer(self):
        for change in (dict(form="other"), dict(status="suggestion"), dict(status="book"), dict(status=None)):
            scene = drawing("peak")
            scene["combat"]["skills"][0].update(change)
            result = project(scene)
            self.assertTrue(result.warnings)
            self.assertFalse(result.layers)
            self.assertNotIn("Sương dày", str(result.guidance))
            self.assertEqual(scene["shot"], result.description)

    def test_cut_does_not_import_traces_or_old_motion(self):
        for change in (dict(environment_reset=True), dict(continuous=False)):
            scene = dict(drawing(), **change)
            scene.pop("combat")
            frame = project(scene)
            self.assertTrue(frame.cut)
            self.assertIn("Không đổi màu", str(frame.guidance))
            self.assertNotIn("Mặt cầu còn ướt", str(frame.guidance))
            self.assertNotIn("Lao đi", str(frame.guidance))

    def test_unknown_or_inconsistent_metadata_has_a_local_fallback(self):
        for phase in (None, [], "future"):
            frame = project(drawing(phase))
            self.assertFalse(frame.layers)
            self.assertTrue(frame.warnings)
        for bad in (dict(kind="combat"), dict(skills=None), dict(vfx=[])):
            scene = drawing("peak")
            scene["combat"].update(bad)
            frame = project(scene)
            self.assertFalse(frame.layers)
            self.assertTrue(frame.warnings)
        self.assertEqual(project(drawing("peak")).phase, "Điểm nhấn")

    def test_no_deduplication_across_opposite_statements(self):
        frame = project(drawing())
        negative = frame.negative("Không đeo khăn.\nKhông đeo khăn.\nKhông bỏ khăn đỏ.")
        self.assertEqual(negative.count("Không đeo khăn."), 1)
        self.assertIn("Không bỏ khăn đỏ.", negative)
        self.assertFalse(frame.negative("").startswith("\n"))

    def test_board_check_matches_the_projection(self):
        scene = drawing("rush")
        unit = dict(scene, **scene["motion"], beat="test")
        row = dict(id="test", visible=[dict(form="lam")], action=scene["shot"])
        actual = pc.board_guidance([unit], [row], dict(lam=dict(identity="Lam")))
        frame = project(scene)
        self.assertEqual(actual["test"], frame.guidance + frame.exclusions)

    def test_reviewer_can_veto_generic_cues_without_changing_storyboard(self):
        scene = dict(drawing("peak"), omit_hints=True)
        frame = project(scene)
        self.assertFalse(frame.guidance or frame.exclusions)
        self.assertEqual(frame.description, scene["shot"])
        self.assertIn("Kiểm định storyboard", frame.notes[0])

    def test_parallel_projection_does_not_mutate_or_share_data(self):
        rows = [drawing(key) for key in pc.PHASES]
        saved = deepcopy(rows)
        expected = list(map(project, rows))
        with ThreadPoolExecutor(max_workers=5) as pool:
            actual = list(pool.map(project, rows*100))
        self.assertEqual(expected*100, actual)
        self.assertEqual(rows, saved)
        actual[0].guidance.clear()
        self.assertEqual(actual[5], expected[0])


class RequestTests(unittest.TestCase):
    def setUp(self):
        self.fx = fixtures.VisualLockTests()
        self.fx.setUp()
        self.addCleanup(self.fx.doCleanups)
        self.fx.ready()
        self.run = self.fx.run1
        self.plan = self.run.plan()
        self.scene = self.plan["scenes"][0]
        self.job = self.run.job(self.plan, "s001")
        self.scene.update(motion=dict(phase="build", kind="combat", intent="Sự kiện sau",
                                     direction="Cả đoạn", presentation="full"), source_scene_id="source",
                          world_cues=["Dấu nhận diện đặc biệt"], offscreen=["Lữ khách"])
        self.job.update(negative="Không thêm Lữ khách.\nKhông đổi vai.", prompt=self.scene["shot"])

    def request(self, **kw):
        return self.run.image_request(self.plan, self.job, **kw)

    def test_positive_and_negative_lock_original_input_and_attachment_order(self):
        before = deepcopy(self.plan)
        future = self.request()
        audit = self.request(for_review=True)
        self.assertNotIn("compiler", audit)
        self.assertEqual(audit["references"], future["references"])
        self.assertEqual(self.plan, before)
        positive, negative = future["prompt"].split("NEGATIVE PROMPT")
        self.assertIn("Dấu nhận diện đặc biệt", positive)
        self.assertIn("Sự kiện sau", audit["prompt"])
        self.assertNotIn("Sự kiện sau", positive)
        self.assertIn(self.scene["shot"], positive)
        self.assertIn(self.job["negative"], negative)
        self.assertNotIn("Lữ khách", positive)
        self.assertFalse(future["compiler"].get("fallback"))
        for index, ref in enumerate(future["references"], 1):
            self.assertIn(f"Mẫu {index} · ", positive)
            self.assertIn(ref["name"], positive)
        self.job["prompt_format"] = pc.FORMAT
        self.assertEqual(self.request(for_review=True)["prompt"], future["prompt"])

    def test_external_prompt_and_user_edit_do_not_mix_with_previous_poses(self):
        custom = "Cận cảnh riêng.\n\nGiữ nguyên sắc nâu. Không đổi tay."
        path = image_prompt_file(self.run.path, self.plan["script_hash"], "s001")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(custom, encoding="utf-8")
        for marker in (False, True):
            self.job.update(custom_prompt=marker)
            request = self.request()
            self.assertTrue(request["compiler"]["manual"])
            self.assertIn(custom, request["prompt"])
            self.assertNotIn(self.scene["shot"], request["prompt"])
            self.assertNotIn("Sự kiện sau", request["prompt"])
            self.assertNotIn("Lấy đà", request["prompt"])
            self.assertIn("Dấu nhận diện đặc biệt", request["prompt"])

    def test_lost_source_or_negative_falls_back_once_with_original_references(self):
        baseline = self.request(for_review=True)
        bad = pc.Frame("Sai nội dung", False, False)
        with patch.object(pc, "compile_frame", return_value=bad) as compiler:
            request = self.request()
            compiler.assert_called_once()
        self.assertTrue(request["compiler"]["fallback"])
        self.assertIn(self.job["prompt"], request["prompt"])
        self.assertEqual(request["references"], baseline["references"])
        self.scene["shot"] = self.job["prompt"]
        with patch.object(pc.Frame, "negative", return_value="Đã bỏ sót"):
            request = self.request()
        self.assertTrue(request["compiler"]["fallback"])
        self.assertIn(self.job["negative"], request["prompt"])
        self.assertFalse(self.request()["compiler"].get("fallback"))

    def test_import_preserves_format_on_upscale_and_old_input_on_recheck(self):
        write_json(self.run.path / "image-jobs.json", self.plan)
        self.run.import_image("s001", self.fx.picture("pink"), "9router-image")
        plan = self.run.plan()
        job = self.run.job(plan, "s001")
        self.assertEqual(job["prompt_format"], pc.FORMAT)
        self.assertEqual(self.run.image_request(plan, job)["prompt"],
                         self.run.image_request(plan, job, for_review=True)["prompt"])
        job.pop("prompt_format")
        write_json(self.run.path / "image-jobs.json", plan)
        self.run.import_image("s001", self.fx.picture("black"), "upscaled")
        job = self.run.job(self.run.plan(), "s001")
        self.assertNotIn("prompt_format", job)

    def test_manual_edit_keeps_line_breaks_even_with_old_camera_field(self):
        text = "Góc rộng\n\nNhịp góc máy gợi ý. Cận mặt"
        self.scene.update(camera_cue="Cận mặt", shot_override=text)
        self.job.update(custom_prompt=True, prompt=text)
        self.assertIn(text, self.request()["prompt"])

    def test_previous_frame_is_not_reused_when_the_environment_resets(self):
        self.run.import_image("s001", self.fx.picture("pink"), "9router-image")
        self.run.approve_image("s001")
        self.plan = self.run.plan()
        self.job = self.run.job(self.plan, "s002")
        self.scene = self.plan["scenes"][1]
        self.assertIn("previous", [r["role"] for r in self.request()["references"]])
        self.scene.update(environment_reset=True)
        self.assertNotIn("previous", [r["role"] for r in self.request()["references"]])
