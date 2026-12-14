"""Offline integration coverage for story-specific visual continuity."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock

from PIL import Image

from truyen_ai import design_library, image_review, style_reference, visual_locks
from truyen_ai.store import Store, StoryError, character_key, digest, json_text, write_json
from truyen_ai.workflow import ChapterRun
from truyen_ai.studio_flow import IMAGE_ACTIONS, load_flow, save_flow


MONKEY = character_key("Tôn Ngộ Không")
BUDDHA = character_key("Như Lai")


def cast(name, props="", outfit=""):
    return {"name": name, "props": props, "outfit": outfit}


def scene(shot, people):
    return {"title": "Tại chùa", "location": "Đại Lôi Âm Tự", "timeline": "hien-tai",
            "cast": people, "shot": shot,
            "lines": [{"text": "Nghe nhắc đến Kim Cô Bổng.", "speaker": "Người kể", "listener": "Bạn đọc"}]}


class VisualLockTests(TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.store = Store(self.root)
        self.store.add_story("tay-du", "Tây Du")
        self.run1 = self.chapter(1)
        design_library.save_profile(self.run1, BUDDHA, {"aliases": ["Như Lai (phân thân)"]}, 0)
        design_library.save_profile(self.run1, MONKEY, {
            "equipment": "Vòng kim cô có hai đầu xoắn lớn đối xứng. Như Ý Kim Cô Bổng có đai vàng.",
        }, 0)
        self.board("equipment", "orange")
        self.board("weapon", "yellow")

    def chapter(self, number):
        self.store.add_chapter("tay-du", number, f"Chương {number}", "Ngộ Không quỳ dưới chân Như Lai.")
        run = ChapterRun(self.store, "tay-du", number)
        script = {"sections": [{"segment_id": "d001", "scenes": [
            scene("Tôn Ngộ Không quỳ dưới chân Như Lai. Vòng kim cô vừa rời khỏi đầu.",
                  [cast("Tôn Ngộ Không", "Vòng kim cô vừa được tháo khỏi đầu"),
                   cast("Như Lai (phân thân)", outfit="Áo nhạt màu hơn")]),
            scene("Như Lai cúi nhìn Ngộ Không. Bổng chỉ được nhắc trong lời thoại.",
                  [cast("Như Lai"), cast("Tôn Ngộ Không")]),
            scene("Tôn Ngộ Không cầm Như Ý Kim Cô Bổng.", [cast("Tôn Ngộ Không")]),
        ]}]}
        write_json(run.path / "script.json", script)
        write_json(run.path / "approved.json", {"script": script, "script_hash": digest(json_text(script))})
        write_json(run.path / "segments.json", {"source_hash": digest(run.source()), "segments": [run.source()]})
        return run

    def picture(self, color):
        path = self.root / (color + ".png")
        Image.new("RGB", (160, 90), color).save(path)
        return path

    def board(self, name, color):
        revision = design_library.profiles(self.run1)[MONKEY]["version"]
        design_library.upload_board(self.run1, MONKEY, name, self.picture(color), revision)

    def ready(self):
        plan = self.run1.prepare(local_prompts=True)
        self.assertEqual({MONKEY, BUDDHA}, set(plan["references"]))
        self.assertEqual({MONKEY, BUDDHA}, set(design_library.chapter_cast(self.run1)))
        for tag, color in (("ref-" + MONKEY, "red"), ("ref-" + BUDDHA, "blue"),
                           (next(iter(plan["background_jobs"])), "gray")):
            self.run1.import_image(tag, self.picture(color), "fixture")
            self.run1.approve_image(tag)

    def request(self, tag):
        plan = self.run1.plan()
        return self.run1.image_request(plan, self.run1.job(plan, tag))

    def test_only_visible_props_approved_characters_and_current_style_are_attached(self):
        style_reference.set_style_reference(self.run1, self.picture("purple"))
        self.run1.prepare(local_prompts=True)
        sample = self.request("ref-" + MONKEY)
        self.assertEqual(["style"], [ref["role"] for ref in sample["references"]])
        self.assertIn("Đã có ảnh riêng cho phụ kiện", sample["prompt"])
        self.ready()
        shot = self.request("s001")
        self.assertEqual(["character", "character", "equipment", "background", "style"],
                         [ref["role"] for ref in shot["references"]])
        self.assertEqual(["Tôn Ngộ Không", "Như Lai"], [ref["name"] for ref in shot["references"][:2]])
        for value in ("Mẫu 5", "cùng nhận diện với mẫu Như Lai", "Áo nhạt màu hơn", "hai đầu xoắn"):
            self.assertIn(value, shot["prompt"])
        self.assertNotIn("có đai vàng", shot["prompt"])
        self.assertEqual([], self.run1.shot_brief("s002")["selectedEquipment"])
        self.assertEqual(["weapon:" + MONKEY], self.run1.shot_brief("s003")["selectedEquipment"])

    def test_style_character_receives_identity_while_other_roles_receive_only_style(self):
        style_reference.set_style_reference(self.run1, self.picture("orange"), character=MONKEY)
        self.run1.prepare(local_prompts=True)
        own = self.request("ref-" + MONKEY)
        other = self.request("ref-" + BUDDHA)
        self.assertEqual(["character"], [ref["role"] for ref in own["references"]])
        self.assertIn("chính nhân vật này", own["prompt"])
        self.assertEqual(["style"], [ref["role"] for ref in other["references"]])
        self.assertNotIn("chính nhân vật này", other["prompt"])
        with self.assertRaises(StoryError):
            style_reference.set_style_reference(self.run1, self.picture("red"), character="unknown")

    def test_default_review_model_for_each_step_with_explicit_override(self):
        flow = load_flow(self.root, "2")
        nodes = {node["action"]: node for node in flow["nodes"]}
        preset = ("cx/gpt-6.3-astra", "xhigh")
        for action in IMAGE_ACTIONS:
            settings = nodes[action]["settings"]
            self.assertEqual(preset, (settings["auditModel"], settings["auditEffort"]))
        for action in ("review", "approve-script"):
            settings = nodes[action]["settings"]
            self.assertEqual(preset, (settings["model"], settings["effort"]))
        nodes["approve-sets"]["settings"].update(auditModel="custom", auditEffort="medium")
        save_flow(self.root, "2", flow)
        changed = next(node for node in load_flow(self.root, "2")["nodes"] if node["action"] == "approve-sets")
        self.assertEqual("custom", changed["settings"]["auditModel"])
        self.assertEqual("medium", changed["settings"]["auditEffort"])

    def test_manual_override_and_missing_file_gate(self):
        self.ready()
        for selected in ([], None):
            brief = self.run1.shot_brief("s001")
            self.run1.save_shot_brief("s001", brief["revision"], shot=brief["shot"], panel="wide",
                                      landmarks=[], recall_id="", recall_mode="", use_design=True, equipment=selected)
            self.assertEqual(selected is None, self.run1.shot_brief("s001")["automaticEquipment"])
            self.assertEqual(selected is None, "equipment" in [ref["role"] for ref in self.request("s001")["references"]])
        self.store.asset(design_library.profiles(self.run1)[MONKEY]["boards"]["equipment"]).unlink()
        plan = self.run1.plan()
        self.assertEqual("Chờ mẫu", self.run1.job_status(plan, self.run1.job(plan, "s001")))
        self.assertEqual("Chờ ảnh", self.run1.job_status(plan, self.run1.job(plan, "s003")))

    def test_new_style_keeps_old_approvals_separate(self):
        self.ready()
        old = self.run1.approved_references()
        style_reference.set_style_reference(self.run1, self.picture("purple"))
        with self.assertRaisesRegex(StoryError, "Phong cách"):
            self.run1.plan()
        plan = self.run1.prepare(local_prompts=True)
        self.assertEqual(2, len(self.run1.missing_references(plan)))
        self.assertFalse(next(iter(plan["background_jobs"].values()))["approved"])
        self.assertFalse(self.run1.approved_references())
        tag = "ref-" + MONKEY
        self.run1.import_image(tag, self.picture("cyan"), "fixture")
        self.run1.approve_image(tag)
        self.assertEqual({MONKEY}, set(self.run1.approved_references()))
        style_reference.set_style_reference(self.run1, None)
        self.assertEqual(old, self.run1.approved_references())

    def test_alias_changes_after_planning_require_fresh_character_matching(self):
        self.run1.prepare(local_prompts=True)
        design_library.save_profile(self.run1, BUDDHA, {"aliases": []}, 1)
        with self.assertRaisesRegex(StoryError, "Tên gọi nhân vật"):
            self.run1.plan()
        plan = self.run1.prepare(local_prompts=True)
        self.assertIn(character_key("Như Lai (phân thân)"), plan["references"])

    def test_updated_board_invalidates_only_affected_frames_across_chapters(self):
        self.ready()
        run2 = self.chapter(2)
        run2.prepare(local_prompts=True)
        for run in (self.run1, run2):
            for tag in ("s001", "s002"):
                run.import_image(tag, self.picture("green"), "fixture")
                run.approve_image(tag)
        self.board("equipment", "pink")
        for run in (self.run1, run2):
            plan = run.plan()
            self.assertEqual("Cần tạo lại", run.job_status(plan, run.job(plan, "s001")))
            self.assertEqual("Đã duyệt", run.job_status(plan, run.job(plan, "s002")))
        self.run1.import_image("ref-" + MONKEY, self.picture("cyan"), "fixture")
        self.assertEqual("Đã duyệt", run2.job_status(run2.plan(), run2.job(run2.plan(), "s002")))
        self.run1.approve_image("ref-" + MONKEY)
        plan = run2.plan()
        self.assertEqual("Cần tạo lại", run2.job_status(plan, run2.job(plan, "s002")))

    def test_visual_audit_sees_real_images_and_cannot_auto_accept_identity_or_accessory_drift(self):
        self.ready()
        self.run1.import_image("s001", self.picture("green"), "fixture")
        plan = self.run1.plan()
        item = self.run1.job(plan, "s001")
        worker = Mock()
        worker.codex_turn.return_value = {"text": json.dumps({
            "issues": [{"code": code, "message": "Sai mẫu.", "severity": "warning", "impact": 1, "box": None}
                       for code in ("identity", "accessory")],
            "notes": [], "prompt": "", "edit_instruction_en": "", "suspect_asset_id": "", "repair_scope": "NONE",
        })}
        image_review.inspect(self.run1, plan, item, None, worker, {}, 30, (160, 90), scored=True)
        self.assertEqual([self.store.asset(item["file"]), *self.run1.reference_paths(plan, item)],
                         worker.codex_turn.call_args.kwargs["images"])
        quality = image_review.summary(self.run1, plan, item, (160, 90), impact_limit=9)
        self.assertEqual([10, 10], [issue["impact"] for issue in quality["issues"]])

    def test_approval_preserves_audit_inputs_and_draft_frames_are_not_references(self):
        self.run1.prepare(local_prompts=True)
        tag = "ref-" + MONKEY
        for color in ("red", "cyan"):
            self.run1.import_image(tag, self.picture(color), "fixture")
            plan = self.run1.plan()
            before = image_review.review_input(self.run1, plan, self.run1.job(plan, tag))
            self.run1.approve_image(tag)
            plan = self.run1.plan()
            after = image_review.review_input(self.run1, plan, self.run1.job(plan, tag))
            self.assertEqual(before[-1], after[-1])
        self.ready()
        self.run1.import_image("s001", self.picture("green"), "fixture")
        self.assertNotIn("previous", [ref["role"] for ref in self.request("s002")["references"]])
        self.run1.approve_image("s001")
        self.assertIn("previous", [ref["role"] for ref in self.request("s002")["references"]])

    def test_environment_prompt_and_continuity_do_not_repeat_opening_action(self):
        plan = self.run1.prepare(local_prompts=True)
        tag = next(iter(plan["background_jobs"]))
        background = self.request(tag)
        for word in ("Ngộ Không", "Như Lai", "kim cô", "rõ mặt", "vừa rời", "Dữ kiện mở cảnh"):
            self.assertNotIn(word, background["prompt"])
        self.assertIn("Đại Lôi Âm Tự", background["prompt"])
        self.assertIn("POSITIVE PROMPT", background["prompt"])
        self.assertIn("NEGATIVE PROMPT", background["prompt"])
        self.run1.save_landmarks(tag, background["revision"], "Bệ sen | Bên phải sàn, cao một bậc.")
        for step in ("s001", "s002", "s003"):
            request = self.request(step)
            self.assertIn("Bệ sen", request["keep"])
            self.assertNotIn("vừa rời khỏi đầu", request["keep"])
        self.assertIn("vừa rời khỏi đầu", self.request("s001")["prompt"])
        self.assertNotIn("vừa rời khỏi đầu", self.request("s002")["prompt"])

    def test_old_generated_prompt_discards_cast_but_keeps_spatial_and_custom_text(self):
        plan = self.run1.prepare(local_prompts=True)
        job = next(iter(plan["background_jobs"].values()))
        job["prompt"] = (
            "Toàn cảnh thiết lập tại Đại Lôi Âm Tự. Hai cột sơn đỏ.\n\n"
            "Dữ kiện mở cảnh. Lấy chi tiết kiến trúc, thiên nhiên, ánh sáng và vật cố định. "
            "Áp dụng trạng thái của biến thể nếu đã nêu.\n"
            "Ngộ Không quỳ dưới chân Như Lai.\n\n"
            "Một ảnh không gian hoàn chỉnh, nền rõ và có chiều sâu. Bỏ nhân vật, chữ và nhãn.\n"
            "Một bệ thấp bên phải."
        )
        full = self.run1.image_request(plan, job)["prompt"]
        self.assertNotIn("Ngộ Không", full)
        self.assertIn("Hai cột sơn đỏ", full)
        self.assertIn("Một bệ thấp bên phải", full)
        self.assertIn("Ngộ Không", job["prompt"])

    def test_legacy_auto_camera_cannot_override_authored_angle(self):
        plan = self.run1.prepare(local_prompts=True)
        scene = plan["scenes"][1]
        scene.update(shot="Cận mặt nhìn chính diện.", camera_cue="Trung rộng từ sau vai.")
        item = self.run1.job(plan, "s002")
        item["prompt"] = scene["shot"] + "\nNhịp góc máy gợi ý. " + scene["camera_cue"]
        request = self.run1.image_request(plan, item)
        self.assertIn("Cận mặt nhìn chính diện", request["prompt"])
        self.assertNotIn("Trung rộng từ sau vai", request["prompt"])
        self.assertNotIn("Nhịp góc máy gợi ý", request["prompt"])

    def test_clean_style_crop_is_scoped_to_sets_and_resets_with_new_style(self):
        style_reference.set_style_reference(self.run1, self.picture("purple"), character=MONKEY)
        plan = self.run1.prepare(local_prompts=True)
        tag = next(iter(plan["background_jobs"]))
        sample = self.request("ref-" + MONKEY)
        shot = self.request("s002")
        full = self.request(tag)
        with self.assertRaises(StoryError):
            style_reference.set_background_crop(self.run1, (0, 0, 200, 90))
        style_reference.set_background_crop(self.run1, (0, 0, 112, 90))
        crop = self.request(tag)
        self.assertNotEqual(full["revision"], crop["revision"])
        with Image.open(self.store.asset(crop["references"][0]["file"])) as image:
            self.assertEqual(image.size, (112, 90))
        self.assertEqual(sample, self.request("ref-" + MONKEY))
        self.assertEqual(shot, self.request("s002"))
        style_reference.set_style_reference(self.run1, self.picture("yellow"))
        self.assertEqual(style_reference.load_style(self.run1), style_reference.load_style(self.run1, background=True))

    def test_series_exclusions_are_enforced_at_request_time_for_all_jobs(self):
        from truyen_ai.visual_prompts import save_language_profile
        plan = self.run1.prepare(local_prompts=True)
        save_language_profile(self.store.story_dir("tay-du"), {
            "canonical_negative_en": "watermark", "banned_terms_in_positive": ["3D render"],
        })
        for item in self.run1.image_jobs(plan):
            item["prompt"] = "Tranh mực, 3D render, ánh vàng."
            request = self.run1.image_request(plan, item)
            positive, negative = request["prompt"].split("NEGATIVE PROMPT")
            self.assertIn("Tranh mực", positive)
            self.assertNotIn("3D render", positive)
            self.assertIn("3D render", negative)
            self.assertIn("watermark", negative)
            item["prompt"] = "3D RENDER"
            self.assertTrue(self.run1.image_request(plan, item)["emptyDescription"])

    def test_offscreen_and_ambiguous_props(self):
        profiles = {key: {"boards": {"equipment": "ring", "weapon": "staff"}} for key in ("a", "b")}
        shot = {"shot": "Gậy nằm ngoài khung. Vòng kim cô ở giữa.", "cast": [
            {"name": "A", "character_id": "a", "props": "gậy"}, {"name": "B", "character_id": "b"}]}
        self.assertEqual([], visual_locks.detected_boards(shot, profiles))
        shot["cast"][1]["props"] = "vòng kim cô"
        self.assertEqual(["b"], visual_locks.detected_boards(shot, profiles))
        profiles["b"]["equipment"] = "Vòng kim cô có hai đầu xoắn lớn."
        shot["cast"][1]["props"] = "Mũ đỏ"
        self.assertEqual([], visual_locks.detected_boards(shot, profiles))
