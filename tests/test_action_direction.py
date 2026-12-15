from copy import deepcopy
import unittest

import test_director_preview as draft
from truyen_ai import environment, action_direction, sequence_review, range_direction
from truyen_ai.store import StoryError, read_json


def unit(text, seconds=6):
    env = dict(area="Bờ đá", landmarks="thác", light="chiều", weather="", state="đá sứt")
    return dict(text=text, seconds=seconds, start=0, end=1, beat="s001-b01", parent="s001", id="l",
                section="s001-b01", continuous=False, kind="combat", environment=env,
                intent="thay đổi vị trí", performance={})


class Pacing(unittest.TestCase):
    def test_motion_slices_keep_text_audio_and_rest(self):
        base = unit(" ".join(str(i) for i in range(24)))
        for kind in environment.KINDS:
            for speed in ("normal", "compact", "intense"):
                parts = action_direction.pace([dict(base, kind=kind, start=.23, end=.72)], speed)
                self.assertEqual(" ".join(p["text"] for p in parts), base["text"])
                self.assertEqual(parts[0]["start"], .23)
                self.assertEqual(parts[-1]["end"], .72)
                self.assertEqual([p["end"] for p in parts[:-1]], [p["start"] for p in parts[1:]])
                self.assertAlmostEqual(sum(p["seconds"] for p in parts), base["seconds"], places=4)
                if kind in environment.ACTIVE:
                    self.assertIn("peak", [p["phase"] for p in parts])
                    self.assertGreater(len(parts), 1)
        self.assertEqual(len(action_direction.pace([dict(base, kind="thought")])), 1)

    def test_visual_scores_require_visible_evidence(self):
        rows = [dict(id="x", motion=dict(kind="combat"))]
        result = dict(scores=dict.fromkeys(sequence_review.WEIGHTS,4), issues=[], weakest="x",
                      evidence="hai ảnh giống nhau", fix="thể hiện khoảng cách mới")
        self.assertEqual(sequence_review.assess(result, rows)["issues"][0]["frame"], "x")
        with self.assertRaises(StoryError):
            sequence_review.assess(dict(result, weakest="other"), rows)
        self.assertFalse(sequence_review.assess(dict(result,scores=dict.fromkeys(result["scores"],9)), rows)["issues"])


class Range(unittest.TestCase):
    def setUp(self):
        fixture = draft.DirectorPreviewTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.fx, self.run = fixture, fixture.run

    def test_restage_only_selected_then_render_using_real_ffmpeg(self):
        self.fx.wait()
        run = self.run
        old = run.plan()
        scene = old["scenes"][0]
        tag = scene["scene_id"]
        unit0 = dict(scene["lines"][0], **{k:v for k,v in unit("x").items() if k not in ("text", "id")})
        parts = action_direction.pace([unit0])
        self.assertEqual(len(parts), 2)
        direction = dict(edition="7.1", density="normal", script_hash=old["script_hash"], units=parts, checks=[],
                         world=old["direction"]["world"], frames=[draft.shot(tag=u["beat"]) for u in parts])
        locked = deepcopy(old)
        run.job(locked, tag)["custom_prompt"] = True
        with self.assertRaises(StoryError):
            range_direction.replace(run, locked, tag, tag, direction)
        new = range_direction.replace(run, old, tag, tag, direction)
        self.assertEqual(new["references"], old["references"])
        self.assertEqual(range_direction.selection(new), [p["beat"] for p in parts])
        self.assertEqual(len(range_direction.pending(run,new)), 3)
        range_direction.commit(run, old, new)
        with self.assertRaises(StoryError):
            range_direction.commit(run, old, new)
        self.assertEqual(old,read_json(next((run.path/"versions").glob("pre-7.1-*/image-jobs.json"))))
        self.assertIn("Mốc cố định", run.image_request(new,run.job(new,tag))["prompt"])
        self.assertIn(action_direction.NEGATIVE, run.image_request(new,run.job(new,tag))["prompt"])
        original = self.fx.studio.provider.turn
        def turn(prompt,options,*,schema=None,**kwargs):
            if schema == sequence_review.ACTION_REVIEW:
                import json
                return dict(text=json.dumps(dict(scores=dict.fromkeys(sequence_review.WEIGHTS, 8),
                                                 weakest="",evidence="",fix="",issues=[])))
            return original(prompt,options,schema=schema,**kwargs)
        self.fx.studio.provider.turn = turn
        job = self.fx.studio.direct_range(run, dict(resume=True, revision=run.image_plan_hash(new)))
        state = self.fx.fx.wait_job(job)
        self.assertEqual(state["state"], "done", state.get("message"))
        report = sequence_review.report(run, run.plan(), range_direction.selection(new))
        self.assertEqual(report["ratings"][0]["total"],8)
        self.assertFalse(sequence_review.report(run,run.plan()))
        self.fx.wait()
        self.fx.assert_preview()

