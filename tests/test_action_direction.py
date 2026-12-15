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
                    if speed == "normal":
                        self.assertGreater(len(parts), 1)
        self.assertEqual(len(action_direction.pace([dict(base, kind="thought")])), 1)

    def test_no_subsecond_flashes_even_when_voice_is_fast(self):
        for count in range(3, 39):
            for duration in (1.6, 2, 3, 3.9, 4, 4.57, 6, 7.14, 8.8):
                for density in ("intense", "normal", "compact"):
                    for kind in environment.ACTIVE:
                        row = dict(unit(" ".join(["từ"]*count), duration), kind=kind)
                        parts = action_direction.pace([row], density)
                        self.assertTrue(all(p["seconds"] >= min(2, duration) for p in parts))
                        self.assertAlmostEqual(sum(p["seconds"] for p in parts),duration,places=4)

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

    def test_thinning_preserves_peak_and_original_speech(self):
        self.fx.wait()
        run = self.run
        before = run.plan()
        scene = before["scenes"][0]
        original = scene["lines"][0]
        text = original["text"]
        parts = []
        phases = ["build", "rush", "peak", "echo"]
        for index, phase in enumerate(phases):
            tag = "s001-b01" if not index else f"s001-b01-a0{index+1}"
            parts.append(dict(original, beat=tag, text=" ".join(text.split()[index*2:index*2+2]), full_text=text,
                              seconds=1.25, start=index/4, end=(index+1)/4, kind="combat", intent="Đổi vị trí",
                              section="b", phase=phase, direction=action_direction.PHASE[phase],
                              presentation="full", environment=scene["environment"], continuous=bool(index),
                              performance={}))
        spec = dict(edition="7.1", units=parts, frames=[draft.shot(tag=u["beat"]) for u in parts],
                    density="intense", script_hash=before["script_hash"], checks=[], world=before["direction"]["world"])
        plan = range_direction.replace(run, before, "s001-b01", "s001-b01", spec)
        updated = range_direction.condense(run, plan)
        self.assertEqual(range_direction.selection(updated), ["s001-b01","s001-b01-a03"])
        self.assertEqual([s["duration"] for s in updated["scenes"]], [2.5,2.5])
        self.assertEqual(sequence_review.verify_coverage(run,updated)["lines"],1)
        self.assertEqual(len(plan["scenes"]),4)

    def test_never_split_short_motion_again_during_qa(self):
        from truyen_ai.director_repair import can_split
        short = dict(lines=[dict(text="một hai ba bốn năm sáu")], duration=3.9, motion=dict(kind="combat"))
        self.assertFalse(can_split(short))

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

