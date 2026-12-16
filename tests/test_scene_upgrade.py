"""Resume safety for in-progress storyboards using a disposable story."""
from copy import deepcopy
import unittest
from unittest.mock import Mock

from truyen_ai import director, scene_upgrade, sequence_review
from truyen_ai.store import StoryError, read_json, write_json


class Upgrade(unittest.TestCase):
    def setUp(self):
        from test_workflow import WorkflowTests
        fixture = WorkflowTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        run = self.run = fixture.run1
        run.draft()
        run.approve()
        approved = run.approved()
        units = director.beats(run, run.scenes(approved))
        form = dict(id="A", identity="Mây", period="Nay", body="Cao", wardrobe="Áo xanh", forbidden="Áo đỏ")
        world = dict(forms=[form], scenes=[dict(id="s001", residents=["A"], layout="sông", axis="trái",
                                                transition="vào", state="bến đò")])
        frame = dict(id=units[0]["beat"], visible=[dict(form="A", props="Vật cầm chưa rõ", blocking="bên phải")],
                     offscreen=[], camera="toàn cảnh", action="đứng", change="vào", avoid="cổ vặn")
        spec = dict(version=7, edition="7.3", density="normal", script_hash=approved["script_hash"],
                    units=units, world=world, frames=[frame], checks=[])
        self.old = run.prepare(local_prompts=True, direction=spec)
        self.tag = frame["id"]
        self.agent = Mock()
        self.agent.request.return_value = dict(scenes=[dict(scene="s001",context="journey",intent="Qua sông")],
                        looks=[dict(form="A",scenes=["s001"],wardrobe="",accent="Áo xanh",status="visible",
                                    source="approved",reason="Theo mẫu")])
        self.job = Mock()

    def test_only_automatic_unrendered_targets_and_one_migration(self):
        run = self.run
        before = deepcopy(self.old)
        for fields in (dict(file="picture.png"), dict(custom_prompt=True), dict(prompt="Khung do người vẽ chỉnh"),
                       dict(director_lock="locked.png"), dict(approved=True)):
            plan = deepcopy(before)
            run.job(plan,self.tag).update(fields)
            self.assertFalse(scene_upgrade.targets(run,plan))
        self.assertEqual(scene_upgrade.migrate(run,self.old,self.agent,self.job), 1)
        updated = run.plan()
        self.assertEqual(self.old,before)
        self.assertEqual(updated["direction"]["edition"],"7.4")
        self.assertEqual(updated["references"],before["references"])
        self.assertEqual(updated["scene_groups"],before["scene_groups"])
        self.assertEqual(sequence_review.verify_coverage(run,updated),sequence_review.verify_coverage(run,before))
        self.assertEqual(read_json(next((run.path/"versions").glob("pre-v7.4-*/image-jobs.json"))),before)
        req = run.image_request(updated,run.job(updated,self.tag))
        self.assertIn("Hoàn cảnh · Lên đường", req["prompt"])
        self.assertNotIn("Vật cầm chưa rõ", req["prompt"])
        self.assertFalse(req["compiler"].get("fallback"))
        self.assertIsNone(scene_upgrade.candidate(run,updated,self.agent))
        self.agent.request.assert_called_once()

    def test_concurrent_edit_and_finished_chapter(self):
        changed = deepcopy(self.old)
        self.run.job(changed,self.tag)["custom_prompt"] = True
        write_json(self.run.path/"image-jobs.json",changed)
        with self.assertRaises(StoryError):
            scene_upgrade.migrate(self.run,self.old,self.agent,self.job)
        self.assertEqual(self.run.plan(),changed)
        for path in ("published.json","studio/candidate.json"):
            write_json(self.run.path/path,{})
            self.assertFalse(scene_upgrade.eligible(self.run,self.old))
            (self.run.path/path).unlink()
