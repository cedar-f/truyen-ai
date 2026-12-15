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
        world = dict(forms=[form], scenes=[dict(id="s001", residents=["past"], layout="sông", axis="trái", transition="vào")])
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
