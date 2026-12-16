"""Production rehearsal with synthetic images/voice and a real local MP4, never 9Router."""
from io import BytesIO
import json
from threading import Event
import unittest
from unittest.mock import patch
import wave

from PIL import Image
import test_studio
from test_workflow import LocalAgentFixture
from truyen_ai import combat, director, director_repair, environment, image_review, media, sequence_review, scene_design, character_art, spatial
from truyen_ai.model_suggestions import QA_MODEL, QA_EFFORT
from truyen_ai.store import StoryError
from truyen_ai.studio import Studio


def shot(camera="Toàn cảnh", tag="s001-b01"):
    return dict(id=tag, visible=[dict(form="A", props="Không", blocking="nhìn trái")], offscreen=[],
                camera=camera, action="Mây nhìn về bờ sông", change="Mây ngồi xuống", avoid="sai trục")


def decision(camera="Cận từ sau vai", tag="s001-b01"):
    return dict(reason="Khó nhìn hướng cổ", decision="Đổi hướng máy", mode="restage",
                frames=[shot(camera, tag)], split_after=0)


class Provider(test_studio.SampleCodex):
    name = "9router"

    def __init__(self):
        super().__init__()
        self.sequence = []
        self.bad = 0
        self.decisions = []
        self.draws = []
        self.checks = []
        self.calls = []
        self.on_generate = None

    def status(self, **kwargs):
        return {"state": "connected"}

    def account(self, **kwargs):
        return self.status()

    def generate_image(self, prompt, options, references, **kwargs):
        self.draws.append(prompt)
        if self.on_generate:
            self.on_generate()
        output = BytesIO()
        Image.new("RGB", (1280, 720), (10, len(self.draws), 230)).save(output, format="PNG")
        return {"image": output.getvalue()}

    def turn(self, prompt, options, *, schema=None, emit, **kwargs):
        if schema == director.WORLD:
            result = dict(forms=[dict(id="A", identity="Mây", period="Nay", body="cao",
                                      wardrobe="áo xanh", forbidden="áo đỏ")],
                          scenes=[dict(id="s001", layout="bến", axis="trái", transition="vào",
                                       residents=["A"], state="ngồi")])
        elif schema == scene_design.SCHEMA:
            result = dict(scenes=[dict(scene="s001", context="journey", intent="Bến đò")], looks=[])
        elif "sheets" in (schema or {}).get("properties",{}):
            roles = json.loads(prompt.removeprefix(character_art.GUIDE))["roles"]
            result = dict(sheets=[dict(form=r["form"], looks=[dict(scenes=r["scenes"], role="Khách",
                          outfit="áo xanh", reason="Đang đi", change="", parts=[])]) for r in roles])
        elif schema == character_art.AUDIT:
            roles = json.loads(prompt.removeprefix(character_art.CHECK+character_art.GUIDE))["roles"]
            result = dict(reviews=[dict(form=r["form"], note="Đạt") for r in roles], corrections=[])
        elif schema == spatial.DESIGN:
            data = json.loads(prompt.removeprefix(spatial.GUIDE))
            result = dict(sites=[dict(key=r["key"],zones=[dict(dict.fromkeys(spatial.SPACE["properties"],"Bờ sông"),
                          scenes=list(r["script"]),evidence="art")]) for r in data["locations"]])
        elif schema == spatial.AUDIT:
            data = json.loads(prompt.removeprefix(spatial.REVIEW+spatial.GUIDE))
            result = dict(reviews=[dict(key=r["key"],note="Đúng") for r in data["locations"]],
                          corrections=[],sets=[dict(id=k,decision="keep",observed="Bến",reason="Đúng")
                                               for k in data["images"]])
        elif schema == spatial.VIEW:
            result = dict(views=[])
        elif "places" in (schema or {}).get("properties",{}):
            from truyen_ai import location_bible as places
            tag = json.loads(prompt.removeprefix(places.GUIDE))["sites"][0]["key"]
            result = dict(places=[dict(key=tag,path=["Bến đò"],conflict="",
                          **{k:dict(text="Bờ sông",evidence="art") for k in places.FIELDS})])
        elif "reviews" in (schema or {}).get("properties",{}):
            from truyen_ai import location_bible as places
            tag = json.loads(prompt.removeprefix(places.AUDIT))["sites"][0]["key"]
            result = dict(reviews=[dict(key=tag,decision="keep", reason="Hợp lý")],corrections=[])
        elif "events" in (schema or {}).get("properties", {}) and "quote" in str(schema):
            result = dict(events=[dict(beat="s001-b01", scale=2, type="khác", quote="ngồi bên bờ",
                 meaning="Mây", anchor="Bờ", cause="Gió", response="Gợn sóng", trace="", framing="Toàn",avoid="")])
        elif schema == combat.SCHEMA:
            result = dict(profiles=[], encounters=[])
        elif schema == environment.SCRIPT:
            result = dict(sets=[dict(id="bank", area="bến", landmarks="sông", light="ngày",
                                     weather="", state="", reset=False)], styles=[],
                          blocks=[dict(until="s001-b01", kind="dialogue", setting="bank",
                                       continuity=False, intent="ngồi đợi")])
        elif schema == director.BOARD:
            result = {"frames": [shot()]}
        elif schema == director.BOARD_REVIEW:
            result = dict(corrections=[], assessment="Đạt", omit_hints=[])
        elif schema == director.CHECK:
            result = dict(corrections=[], assessment="Đạt")
        elif schema == sequence_review.REVIEW:
            self.checks.append("chain")
            result = dict(issues=self.sequence.pop(0) if self.sequence else [])
        elif schema == director_repair.PLAN:
            self.calls.append((options, prompt, kwargs["images"]))
            result = self.decisions.pop(0)
        elif schema == image_review.PLACE_SCHEMA:
            self.checks.append("image")
            result = dict(issues=[], notes=[], prompt="", edit_instruction_en="", suspect_asset_id="",
                          repair_scope="NONE",scores=dict.fromkeys(image_review.PLACE_WEIGHTS,9), mismatch="")
        elif schema in (image_review.BODY_SCHEMA,image_review.FRAME_BODY_SCHEMA):
            from truyen_ai import anatomy
            data = self.turn(prompt,options,schema=image_review.SCORED_REVIEW_SCHEMA,emit=emit,**kwargs)
            result = json.loads(data["text"])
            who, _ = json.JSONDecoder().raw_decode(prompt.split(anatomy.CHECK)[-1])
            result["bodies"] = [dict(actor=key,evidence="Trục vai đúng",**dict.fromkeys(anatomy.PARTS,"ok"))
                                for key in who]
            if schema==image_review.FRAME_BODY_SCHEMA:
                for issue in result["issues"]:
                    issue.update(root="pose",origin="technical")
        elif schema == image_review.FRAME_SCHEMA:
            data=self.turn(prompt,options,schema=image_review.SCORED_REVIEW_SCHEMA,emit=emit,**kwargs)
            result=json.loads(data["text"])
            for issue in result["issues"]:
                issue.update(root="pose",origin="technical")
        elif schema == image_review.SCORED_REVIEW_SCHEMA:
            self.checks.append("image")
            if self.bad and "Mã việc s001-b01" in prompt and not self.calls:
                self.bad -= 1
                result = dict(issues=[dict(code="acting", message="Cổ vặn", severity="error", impact=10, box=None)],
                              notes=[], prompt="Sửa cổ", edit_instruction_en="", suspect_asset_id="",
                              repair_scope="FULL_REGEN")
            else:
                return super().turn(prompt, options, schema=schema, emit=emit, **kwargs)
        else:
            raise AssertionError(f"Unexpected request: {schema}")
        return {"text": json.dumps(result)}


class OffscreenProvider(Provider):
    """A listener is in the script but has never been drawn or given a sample."""
    def turn(self, prompt, options, *, schema=None, emit, **kwargs):
        reply = super().turn(prompt, options, schema=schema, emit=emit, **kwargs)
        if schema not in (director.WORLD, director.BOARD):
            return reply
        data = json.loads(reply["text"])
        if schema == director.WORLD:
            data["forms"].append(dict(id="listener", identity="Người bên kia", period="Nay",
                                      body="Không lộ", wardrobe="Không lộ", forbidden="Không vẽ"))
            data["scenes"][0]["residents"].append("listener")
        else:
            data["frames"][0]["offscreen"].append("listener")
        return {"text": json.dumps(data)}


class DirectorPreviewTests(unittest.TestCase):
    def setUp(self):
        self.fx = test_studio.StudioTests()
        self.fx.setUp()
        self.addCleanup(self.fx.doCleanups)
        self.studio = self.fx.studio
        self.provider = self.studio.provider = Provider()
        self.run = self.fx.chapter
        self.run.runner = LocalAgentFixture()
        self.run.draft()
        script = self.run.script()
        script["sections"][0]["scenes"][0]["lines"][0]["text"] = "Tôi ngồi bên bờ rồi đợi thuyền sang."
        self.run.save_script(script)
        self.run.review()
        self.run.approve()
        self.original = self.run.approved()
        self.finding = dict(frame="s001-b01", cause="staging", severity="error", impact=9,
                            evidence="Sai hướng", fix="Đổi góc")
        self.wav = self.fx.data / "audio.wav"
        with wave.open(str(self.wav), "wb") as fp:
            fp.setparams((1, 2, media.RATE, 0, "NONE", "not compressed"))
            fp.writeframes(bytes(media.RATE))
        voice = patch("truyen_ai.studio.synthesize", side_effect=self.voice)
        self.synth = voice.start()
        self.addCleanup(voice.stop)
        self.body = dict(scope="2", phase="production", autoAll=True, scriptRevision=self.original["script_hash"])

    def voice(self, run, **kwargs):
        media.import_audio(run, "s001-l01", self.wav)

    def start(self, **kwargs):
        return self.studio.start_flow(self.fx.story, 1, dict(self.body, **kwargs))

    def wait(self, expected="done", **kwargs):
        job = self.fx.wait_job(self.start(**kwargs))
        self.assertEqual(job["state"], expected, (job["message"], job["logs"][-5:]))
        return job

    def assert_preview(self):
        view = self.studio.view(self.fx.story, 1)
        self.assertTrue(view["candidateRevision"])
        self.assertFalse((self.run.path / "published.json").exists())
        self.assertEqual(self.run.approved(), self.original)
        if view["serialFrames"]:
            self.assertFalse(view["sequenceReview"].get("issues"))
        else:
            self.assertEqual(view["sequenceReview"]["issues"], [])
        self.assertTrue(all(i["approved"] for i in view["images"]))
        return view

    def test_from_approved_script_to_unpublished_video_without_director_on_clean_path(self):
        with patch.object(self.studio, "_approve_render", side_effect=AssertionError("auto publish")):
            self.assertEqual(self.wait()["stage"], "preview")
            self.assert_preview()
            self.wait()
        self.assertEqual(len(self.provider.draws), 3)
        self.assertFalse(self.provider.calls)
        self.synth.assert_called_once()
        self.assertEqual(self.provider.checks.count("chain"), 1)

    def test_sequence_failure_restage_and_recheck_only_affected_art(self):
        self.provider.sequence = [[self.finding, self.finding]]
        self.provider.decisions = [decision()]
        self.wait()
        view = self.assert_preview()
        self.assertEqual(self.provider.checks[-3:], ["chain", "image", "chain"])
        self.assertEqual(len(self.provider.draws), 4)
        self.assertIn("Cận từ sau vai", self.provider.draws[-1])
        item = next(i for i in view["images"] if i["kind"] == "shot")
        self.assertNotEqual(item["directorHistory"][0]["image"], item["image"])
        self.assertEqual(len(self.provider.calls), 1)
        options, prompt, images = self.provider.calls[0]
        self.assertEqual(options, dict(model=QA_MODEL, effort=QA_EFFORT))
        self.assertIn("Sai hướng", prompt)
        self.assertGreaterEqual(len(images), 3)

    def test_review_exhaustion_escalates_then_qa_runs_again(self):
        self.provider.bad = 8
        self.provider.decisions = [decision()]
        self.wait()
        self.assert_preview()
        self.assertEqual(len(self.provider.calls), 1)
        self.assertEqual(len(self.provider.draws), 6)

    def test_resume_keeps_unsampled_listener_out_of_frame_after_director_omission(self):
        self.provider = self.studio.provider = OffscreenProvider()
        self.provider.bad = 8
        self.provider.decisions = [dict(decision(), mode="hold", frames=[]), decision()]
        job = self.wait("waiting")
        plan = self.run.plan()
        refs = self.run.job(plan, "s001-b01")["references"]
        self.assertEqual(len(refs), 1)
        self.studio = Studio(self.fx.store, self.fx.config, provider=self.provider)
        self.fx.studio = self.studio
        self.addCleanup(self.studio.jobs.shutdown)
        self.wait(resumeJob=job["id"])
        self.assert_preview()
        plan = self.run.plan()
        self.assertEqual(plan["scenes"][0]["offscreen"], ["Người bên kia"])
        self.assertEqual(self.run.job(plan, "s001-b01")["references"], refs)
        self.assertIn("Ngoài khung, không vẽ: Người bên kia", self.run.job(plan, "s001-b01")["negative"])
        brief = json.loads(self.provider.calls[-1][1].removeprefix(director_repair.GUIDE))
        self.assertEqual(brief["offscreen_only"], {"listener": "Người bên kia"})
        self.assertEqual([f["id"] for f in brief["forms"]], ["A"])
        self.assertEqual(self.provider.checks[-2:], ["image", "chain"])

    def test_listener_is_not_a_visible_sample_or_a_substitute_for_missing_cast(self):
        self.provider = self.studio.provider = OffscreenProvider()
        self.wait()
        plan = self.run.plan()
        tag = "s001-b01"
        for form in ("listener", None):
            reply = decision()
            if form:
                reply["frames"][0]["visible"].append(dict(form=form, blocking="đứng", props="Không"))
            else:
                reply["frames"][0]["visible"] = []
            with self.assertRaises(StoryError):
                director_repair.apply(self.run, self.run.image_plan_hash(plan), tag, [self.finding], reply)
            self.assertEqual(self.run.plan(), plan)

    def test_split_preserves_missing_and_explicit_offscreen_roles_once(self):
        self.provider = self.studio.provider = OffscreenProvider()
        self.provider.sequence = [[dict(self.finding, cause="coverage")]]
        self.provider.decisions = [dict(decision(), mode="split", split_after=4,
                                        frames=[shot(), dict(shot("Cận"), offscreen=["listener"])])]
        self.wait()
        self.assert_preview()
        self.assertEqual([s["offscreen"] for s in self.run.plan()["scenes"]], [["Người bên kia"]]*2)

    def test_hold_and_resume_preapproved_sequence_after_restart(self):
        self.provider.sequence = [[self.finding]]
        self.provider.decisions = [dict(decision(), mode="hold", frames=[]), decision()]
        job = self.wait("waiting")
        self.assertIn("s001-b01", job["directorHolds"])
        self.assertFalse((self.run.path / "studio/candidate.json").exists())
        self.studio = Studio(self.fx.store, self.fx.config, provider=self.provider)
        self.fx.studio = self.studio
        self.addCleanup(self.studio.jobs.shutdown)
        self.wait(resumeJob=job["id"])
        self.assert_preview()
        self.assertEqual(len(self.provider.draws), 4)

    def test_pause_drains_inflight_requests_and_resume_reuses_files(self):
        started = Event()
        release = Event()
        def wait_for_save():
            started.set()
            self.assertTrue(release.wait(8))
        self.provider.on_generate = wait_for_save
        running = self.start()
        try:
            self.assertTrue(started.wait(8))
            self.studio.jobs.control(self.fx.story, 1, running["id"], "pause")
        finally:
            release.set()
        job = self.fx.wait_job(running)
        self.assertEqual(job["state"], "paused", job["message"])
        self.assertTrue(any(i["file"] for i in self.run.image_jobs(self.run.plan())))
        self.provider.on_generate = None
        self.wait(resumeJob=job["id"])
        self.assert_preview()
        self.assertEqual(len(self.provider.draws), 3)

    def test_split_preserves_timing_references_and_words(self):
        self.provider.sequence = [[dict(self.finding, cause="coverage")]]
        self.provider.decisions = [dict(decision(), mode="split", split_after=4, frames=[shot(), shot("Cận")])]
        self.wait()
        view = self.assert_preview()
        self.assertEqual(view["sequenceReview"]["frames"], 2)
        p = self.run.plan()
        first, second = p["scenes"]
        self.assertEqual(first["lines"][0]["end"], second["lines"][0]["start"])
        self.assertEqual(self.run.job(p, second["scene_id"])["references"], self.run.job(p, first["scene_id"])["references"])
        self.assertEqual(len(self.provider.draws), 5)

    def test_repeated_failures_are_bounded_and_no_publish(self):
        self.provider.sequence = [[self.finding]] * 3
        self.provider.decisions = [decision(), decision("Góc nghiêng")]
        job = self.wait("waiting")
        self.assertIn("hết 2 lượt", job["message"])
        self.wait("waiting", resumeJob=job["id"])
        self.assertEqual(len(self.provider.calls), 2)
        self.assertFalse((self.run.path / "studio/candidate.json").exists())

    def test_invalid_frame_or_stale_review_cannot_modify_plan(self):
        self.provider.sequence = [[self.finding]]
        self.provider.decisions = [decision(tag="other")]
        job = self.wait("waiting")
        self.assertIn("sai khung", job["message"])
        p = self.run.plan()
        with self.assertRaisesRegex(StoryError, "đã đổi"):
            director_repair.apply(self.run, "old", "s001-b01", [self.finding], decision())
        self.assertEqual(p, self.run.plan())
        with self.assertRaises(StoryError):
            self.start(scriptRevision="old")

    def test_locked_brief_and_changed_form_are_protected(self):
        self.provider.sequence = [[self.finding]]
        wrong = decision()
        wrong["frames"][0]["visible"][0]["form"] = "unknown"
        self.provider.decisions = [wrong]
        self.wait("waiting")
        plan = self.run.plan()
        self.assertNotIn("directorHistory", self.run.job(plan, "s001-b01"))
        self.run.edit_image_prompt("s001-b01", "Giữ cận cảnh")
        self.provider.sequence = [[self.finding]]
        result = self.wait("waiting")
        self.assertIn("Prompt riêng", result["message"])
        self.assertEqual(len(self.provider.calls), 1)

    def test_transport_failure_does_not_trigger_redirection_or_retry(self):
        with patch.object(self.provider, "generate_image", side_effect=StoryError("Hết hạn mức")):
            job = self.wait("error")
        self.assertIn("Hết hạn mức", job["message"])
        self.assertFalse(self.provider.calls)
        self.assertFalse((self.run.path / "studio/candidate.json").exists())

    def test_wardrobe_fix_rebinds_known_approved_form_of_same_identity(self):
        from copy import deepcopy
        self.provider.sequence = [[self.finding]]
        self.provider.decisions = [dict(decision(), mode="hold", frames=[])]
        self.wait("waiting")
        plan = self.run.plan()
        world = plan["direction"]["world"]
        world["forms"].append(dict(world["forms"][0], id="past", wardrobe="áo xám", period="Trước kia"))
        extra = deepcopy(plan["scenes"][0])
        extra["scene_id"] = "earlier"
        actor = extra["cast"][0]
        old_key = actor["sample"]
        actor.update(form="past", sample="earlier-look")
        plan["references"]["earlier-look"] = dict(plan["references"][old_key], character_id="earlier-look")
        plan["scenes"].append(extra)
        reply = decision()
        reply["frames"][0]["visible"][0]["form"] = "past"
        item = self.run.job(plan, "s001-b01")
        with self.assertRaises(StoryError):
            director_repair._restage(self.run, plan, item, reply, [self.finding])
        director_repair._restage(self.run, plan, item, reply, [dict(self.finding, cause="wardrobe")])
        self.assertEqual(item["references"], ["earlier-look"])
        self.assertEqual(plan["scenes"][0]["cast"][0]["outfit"], "áo xám")
        self.assertEqual(world["scenes"][0]["residents"], ["A"])
