import unittest

from truyen_ai.director import portions, validate_frames
from truyen_ai.store import StoryError


class DirectorTest(unittest.TestCase):
    def test_breaks_preserve_all_words_and_audio(self):
        for n in range(1, 126):
            line = " ".join(str(i) + ("," if i % 5 == 0 else "") for i in range(n))
            for seconds in (2, 9, 34, 80, 500):
                parts = list(portions(line, seconds))
                self.assertEqual(" ".join(s for s, _, _ in parts), line)
                self.assertEqual(parts[0][1], 0)
                self.assertEqual(parts[-1][2], 1)
                self.assertEqual([p[2] for p in parts[:-1]], [p[1] for p in parts[1:]])
                self.assertTrue(all(a < b for _, a, b in parts))

    def test_resident_must_be_accounted_for(self):
        world = dict(forms=[dict(id="A"), dict(id="B")], scenes=[dict(id="s", residents=["A", "B"])])
        units = [dict(beat="b", parent="s")]
        frame = dict(id="b", visible=[dict(form="A")], offscreen=[], action="walk", camera="wide", change="enter")
        for bad in ([], ["A","B"], ["X","B"]):
            with self.assertRaises(StoryError):
                validate_frames([dict(frame, offscreen=bad)], units, world)
        validate_frames([dict(frame, offscreen=["B"])], units, world)
        with self.assertRaises(StoryError):
            validate_frames([], units, world)

    def test_period_reference_is_a_dependency_without_replacing_identity(self):
        from test_workflow import WorkflowTests
        from truyen_ai.director import beats
        from truyen_ai.image_batches import image_dependencies
        fixture = WorkflowTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        run = fixture.run1
        run.draft()
        run.approve()
        approved = run.approved()
        units = beats(run, run.scenes(approved))
        form = dict(id="past", identity="Mây", period="Trước chiến tranh", body="trẻ",
                    wardrobe="áo xanh", forbidden="áo đỏ")
        world = dict(forms=[form, dict(form, id="now")], scenes=[dict(id="s001", residents=["past"], layout="sông", axis="trái", transition="vào")])
        frame = dict(id=units[0]["beat"], visible=[dict(form="past", props="", blocking="phải")], offscreen=[],
                     camera="toàn cảnh", action="đứng", change="vào", avoid="cổ vặn")
        plan = run.prepare(local_prompts=True, direction=dict(version=6, script_hash=approved["script_hash"],
                           world=world, units=units, frames=[frame], checks=[]))
        graph = image_dependencies(plan, run.image_jobs(plan))
        role = next(j for j in plan["jobs"] if j.get("variant_of"))
        base = "ref-" + role["variant_of"]
        self.assertEqual(graph[role["id"]], {base})
        self.assertIn(role["id"], graph[frame["id"]])
        self.assertEqual(run.job_status(plan, role), "Chờ mẫu")
        for tag in (base, role["id"], *run.active_background_ids(plan), frame["id"]):
            run.import_image(tag, fixture.image1, "fixture")
            run.approve_image(tag)
        plan = run.plan()
        self.assertEqual(len(run.approved_references()), 1)
        self.assertEqual(run.pending_images(plan), [])
        request = run.image_request(plan, run.job(plan, frame["id"]))
        self.assertIn("cổ vặn", request["prompt"])
        self.assertEqual(request["references"][0]["character_id"], role["character_id"])
        brief = run.shot_brief(frame["id"])
        run.save_shot_brief(frame["id"], brief["revision"], shot="Toàn cảnh nhìn ra bờ sông",
                            panel="wide", landmarks=[], recall_id="", recall_mode="", use_design=True)
        changed = run.plan()
        self.assertEqual(run.job_status(changed, run.job(changed, frame["id"])), "Cần tạo lại")
        from PIL import Image
        Image.new("RGB", (140, 90), "#111154").save(fixture.image1)
        run.import_image(base, fixture.image1, "fixture")
        run.approve_image(base)
        updated = run.plan()
        self.assertIn(role["id"], run.missing_references(updated))
        self.assertEqual(run.job_status(updated, run.job(updated, role["id"])), "Cần tạo lại")
        self.assertEqual(run.job_status(updated, run.job(updated, frame["id"])), "Chờ mẫu")

    def test_coverage_rejects_skipped_repeated_and_reordered_speech(self):
        from types import SimpleNamespace
        from truyen_ai.sequence_review import verify_coverage
        source = dict(id="l1", text="Đi qua cầu")
        run = SimpleNamespace(scenes=lambda _: [dict(lines=[source])], approved=lambda: {})
        def check(parts):
            return verify_coverage(run, dict(scenes=[dict(source_scene_id="s", lines=[dict(source, text=t, start=a, end=b)])
                                                     for t, a, b in parts]))
        self.assertEqual(check([("Đi", 0, .3), ("qua cầu", .3, 1)])["frames"], 2)
        for invalid in [[("Đi qua cầu", .1, 1)], [("Đi", 0, .3), ("qua cầu", .2, 1)],
                        [("Đi cầu", 0, 1)], [("qua cầu Đi", 0, 1)]]:
            with self.assertRaises(StoryError):
                check(invalid)

    def test_cut_audio_and_captions(self):
        from truyen_ai.media import slice_voice
        from truyen_ai.narration import caption_blocks
        samples = bytes(range(202))
        self.assertEqual(b"".join(slice_voice(samples, dict(start=i/7, end=(i+1)/7))
                                  for i in range(7)), samples)
        for count in range(10, 60):
            words = "một ngày đẹp trời, tôi bước qua cây cầu. ".split() * 7
            blocks = caption_blocks(" ".join(words[:count]))
            self.assertEqual(" ".join(blocks).split(), words[:count])
            self.assertTrue(all(len(block.split()) > 1 and len(block.splitlines()) <= 2 for block in blocks))

    def test_decoded_mp4_matches_ordered_frames(self):
        import tempfile
        from pathlib import Path
        from types import SimpleNamespace
        from PIL import Image
        from truyen_ai.media import check_exported_frames, ffmpeg, FFmpegExitError
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for i, color in enumerate(("red", "green")):
                Image.new("RGB", (192, 108), color).save(root / f"{i}.png")
            ffmpeg("-framerate", "1", "-i", root / "%d.png", "-r", "24", "-pix_fmt", "yuv420p",
                   "-c:v", "libx264", root / "movie.mp4")
            run = SimpleNamespace(store=SimpleNamespace(asset=lambda file: root / file))
            timeline = [dict(id=i, file=i+".png", middle=int(i)*24+12) for i in ("0", "1")]
            candidate = dict(layout="plain", video="movie.mp4", timeline=timeline)
            check_exported_frames(run, candidate, None)
            timeline[0]["file"] = "1.png"
            with self.assertRaises(FFmpegExitError):
                check_exported_frames(run, candidate, None)

    def test_ready_assets_for_opening_take_priority(self):
        from truyen_ai.image_batches import first_use_order
        plan = dict(scenes=[dict(scene_id="first"), dict(scene_id="last")])
        deps = {"first": {"costume", "set"}, "costume": {"character"}, "last": {"secondSet", "character"}}
        rank = first_use_order(plan, deps)
        self.assertEqual(rank["character"], rank["first"])
        self.assertLess(rank["set"], rank["secondSet"])

    def test_end_to_end_two_shots_one_voice_line(self):
        from contextlib import nullcontext
        from types import SimpleNamespace
        from unittest.mock import Mock
        from PIL import Image
        from test_workflow import WorkflowTests
        from truyen_ai.director import beats
        from truyen_ai.media import import_audio, render, verify_video
        from truyen_ai.sequence_review import inspect, report

        fixture = WorkflowTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        run = fixture.run1
        run.draft()
        run.approve()
        import_audio(run, "s001-l01", fixture.voice)
        approved = run.approved()
        original, = beats(run, run.scenes(approved))
        self.assertTrue(original["measured"])
        parts = [dict(original, text="Tôi chờ", end=.5),
                 dict(original, text="bên bờ.", start=.5, beat="s001-b02")]
        frames = [dict(id=unit["beat"], visible=[], offscreen=[], camera="toàn", action="sóng vỗ",
                       change="nước dâng", avoid="nhà") for unit in parts]
        setting = dict(id="s001", layout="bờ sông", axis="trái", transition="mở", residents=[])
        direction = dict(version=6, units=parts, frames=frames, world=dict(forms=[], scenes=[setting]),
                         script_hash=approved["script_hash"], checks=[])
        plan = run.prepare(local_prompts=True, direction=direction)
        for i, tag in enumerate([*run.active_background_ids(plan), "s001-b01", "s001-b02"]):
            Image.new("RGB", (240, 120), ("green", "red", "blue")[i]).save(fixture.image1)
            run.import_image(tag, fixture.image1, "fixture")
            run.approve_image(tag)
        with self.assertRaisesRegex(StoryError, "liên kết"):
            render(run, layout="plain", publish=False)
        job = SimpleNamespace(checkpoint=lambda: None, cancel=None, log=lambda _: None,
                              codex_turn=Mock(return_value={"text": '{"issues":[]}'}))
        slots = SimpleNamespace(stage=lambda *args: nullcontext())
        for _ in range(2):
            self.assertFalse(inspect(run, None, {}, job, slots, 5))
        job.codex_turn.assert_called_once()
        self.assertEqual(report(run, run.plan())["lines"], 1)
        preview = render(run, layout="plain", publish=False, log=job.log)
        self.assertEqual(preview["line_count"], 1)
        self.assertEqual(preview["scene_count"], 2)
        self.assertFalse((run.path / "published.json").exists())
        verify_video(run, preview, job)
        before = run.plan()
        Image.new("RGB", (240, 120), "yellow").save(fixture.image1)
        run.import_image("s001-b01", fixture.image1, "fixture")
        run.approve_image("s001-b01")
        run.recheck_neighbor(before, "s001-b02")
        current = run.plan()
        shot = run.job(current, "s001-b02")
        self.assertEqual(shot["file"], run.job(before, "s001-b02")["file"])
        self.assertEqual(run.job_status(current, shot), "Chờ duyệt")
        self.assertFalse(report(run, current))
        # Restart after two replacements of the predecessor, with no in-memory original plan.
        run.approve_image("s001-b02")
        for color in ("orange","green"):
            Image.new("RGB",(240,120),color).save(fixture.image1)
            run.import_image("s001-b01",fixture.image1,"fixture")
            run.approve_image("s001-b01")
        run.recheck_neighbor(run.plan(),"s001-b02")
        again=run.plan()
        self.assertEqual(run.job_status(again,run.job(again,"s001-b02")),"Chờ duyệt")
        self.assertEqual(run.job(again,"s001-b02")["file"],shot["file"])

    def test_director_full_redraw_keeps_references_and_excludes_faulty_composition(self):
        from unittest.mock import Mock, patch
        from types import SimpleNamespace
        from truyen_ai.studio import Studio
        from truyen_ai.image_review import narrative_checks
        run = Mock()
        run.image_request.return_value = {"revision": "r"}
        run.scenes.return_value = [dict(scene_id="s", shot="Đứng trên bậc thềm", cast=[])]
        item = dict(id="a", kind="shot", file="old.png", prompt="Tóc đen", custom_prompt=True)
        run.store.asset.return_value = "old.png"
        plan = dict(direction={"version": 6}, scenes=[dict(scene_id="a", source_scene_id="s")])
        studio = SimpleNamespace(_image_inputs=Mock(return_value=({"prompt": "paint"}, ["base.png"])),
                                 _generate_image=Mock())
        quality = dict(repairScope="FULL_REGEN", prompt="Change angle", issues=[])
        self.assertIn("Tóc đen", narrative_checks(run, plan, item))
        self.assertIn("Đứng trên bậc thềm", narrative_checks(run, plan, item))
        with patch("truyen_ai.image_review.guarded_repair", return_value={"guard": {}}):
            Studio._repair_image(studio, run, plan, item, None, {}, (1280, 720), "", quality, "")
        args = studio._generate_image.call_args.args
        self.assertEqual(args[4], ["base.png"])
        self.assertIn("Change angle", args[3]["prompt"])

    def test_size_only_conversion_is_allowed_after_last_paid_repair(self):
        from unittest.mock import Mock, patch
        from truyen_ai.studio import Studio
        run, studio, job = Mock(), Mock(), Mock()
        job.data = {}
        run.plan.return_value = {}
        run.job.return_value = {"id": "a", "kind": "shot", "image_repair": {"auto_attempts": 2}}
        run.job_status.return_value = "Chờ duyệt"
        run.image_request.return_value = {"revision": "r"}
        passed = dict(scored=True, checked=True, issues=[], notes=[], canUpscale=False, repairScope="NONE")
        size = dict(passed, issues=[dict(code="size")], canUpscale=True)
        with patch("truyen_ai.image_review.summary", side_effect=[size, passed]):
            self.assertEqual(Studio._auto_image(studio, run, job, "a", {}, (1920, 1080), "", ""), "")
        studio._resize_image.assert_called_once()
        studio._repair_image.assert_not_called()
        run.approve_image.assert_called_once()

    def test_final_bridge_uses_corrected_frames_and_rejects_edits_outside_cut(self):
        from truyen_ai.director import reconcile
        from types import SimpleNamespace
        scene = dict(scene_id="s", shot="stand", location="garden", timeline="day")
        units = [dict(beat=str(i), parent="s") for i in range(3)]
        world = dict(forms=[], scenes=[dict(id="s", residents=[])])
        rows = [dict(id=u["beat"], visible=[], offscreen=[], action="sit", change="turn", camera="wide")
                for u in units]
        checked = [(rows[:2], {}), (rows[2:], {})]
        def request(*args, check):
            result = dict(assessment="stand", corrections=[dict(rows[index], action="stand")])
            check(result)
            return result
        agent = SimpleNamespace(request=request)
        index = 1
        frames, checks = reconcile(agent, checked, units, world, {"s": scene})
        self.assertEqual(frames[1]["action"], "stand")
        self.assertEqual(checks[0]["corrected"], ["1"])
        index = 0
        with self.assertRaises(StoryError):
            reconcile(agent, checked, units, world, {"s": scene})
