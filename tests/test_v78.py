import json
import unittest
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch
from types import SimpleNamespace

from truyen_ai import action_direction, store, prompt_compiler


class SafePlan(unittest.TestCase):
    def test_windows_transient_reader_and_permanent_denial(self):
        error = PermissionError(13, "sharing")
        with patch.object(store.sys, "platform", "win32"), patch.object(store.time, "sleep"):
            with patch.object(Path, "read_text", side_effect=[error, '{"saved":true}']):
                self.assertTrue(store.read_json(Path("plan"))["saved"])
            with patch.object(Path, "read_text", side_effect=error) as read:
                with self.assertRaises(PermissionError):
                    store.read_json(Path("plan"))
                self.assertEqual(read.call_count, 8)
            with patch.object(Path, "read_text", return_value="{") as read:
                with self.assertRaises(json.JSONDecodeError):
                    store.read_json(Path("plan"))
                self.assertEqual(read.call_count, 1)

    def test_bible_remembers_only_art_matching_the_approved_script(self):
        from truyen_ai.studio import Studio, world_bible
        with tempfile.TemporaryDirectory() as d:
            app = Mock()
            app.store.chapters.return_value = [{"number": 3}]
            app.store.story_dir.return_value = Path(d)
            path = Path(d) / "003"
            path.mkdir()
            app.store.chapter_dir.return_value = path
            run = SimpleNamespace(number=3, story_id="story", path=path, store=app.store)
            app.chapter.return_value = run
            plan = {"script_hash": "current"}
            store.write_json(path / "image-jobs.json", plan)
            with patch.object(world_bible, "build_many"), patch.object(world_bible, "remember_art") as remember:
                store.write_json(path / "approved.json", {"script_hash": "old"})
                Studio._build_bible(app, run, Mock())
                remember.assert_not_called()
                store.write_json(path / "approved.json", {"script_hash": "current"})
                Studio._build_bible(app, run, Mock())
                remember.assert_called_once_with(run, plan)

    def test_reset_only_first_subbeat(self):
        u = dict(seconds=9, text="Một cơn gió dữ cuốn trôi tất cả đất đá trên đường", kind="combat",
                 start=0, end=9, continuous=False, environment_reset=True, section="x", beat="one")
        rows = action_direction.pace([u])
        self.assertGreater(len(rows), 1)
        for index, row in enumerate(rows):
            frame = prompt_compiler.compile_frame(row, {"prompt":"x"}, "x")
            self.assertEqual(frame.cut, index == 0)
            self.assertGreaterEqual(row["seconds"], 2)
        self.assertAlmostEqual(sum(row["seconds"] for row in rows), 9, places=5)

from truyen_ai import anatomy, event_direction, image_review, script_quality, view_fallback, spatial
from PIL import Image


class VisualQA(unittest.TestCase):
    def setUp(self):
        self.scene = dict(cast=[{"name":"An"}], kind="combat", shot="Giao tranh")
        self.row = dict(actor="1",evidence="Nhìn thấy đường nối từ vai tới tay",**dict.fromkeys(anatomy.PARTS,"ok"))
        self.report = dict(bodies=[self.row],issues=[],notes=[],prompt="",repair_scope="NONE",
                           edit_instruction_en="",suspect_asset_id="")

    def test_even_an_empty_issue_list_cannot_pass_a_broken_neck(self):
        self.row["neck"]="error"
        anatomy.enforce(self.report,self.scene,[self.row])
        self.assertEqual(self.report["repair_scope"],"FULL_REGEN")
        self.assertEqual(self.report["issues"][0]["impact"],10)
        self.assertIn("cổ",self.report["prompt"])

    def test_malformed_or_duplicate_review_is_not_approval(self):
        for rows in ([],[self.row,self.row],[dict(self.row,actor="z")],[dict(self.row,evidence=" ")]):
            with self.assertRaises(store.StoryError):
                anatomy.bodies(dict(bodies=rows),self.scene)

    def test_hidden_hand_is_not_an_error(self):
        self.row["hands"]="hidden"
        anatomy.enforce(self.report,self.scene,[self.row])
        self.assertFalse(self.report["issues"])

    def test_all_hidden_requires_evidence_from_full_image(self):
        self.row.update(dict.fromkeys(anatomy.PARTS,"hidden"))
        with self.assertRaises(store.StoryError):
            anatomy.enforce(self.report,self.scene,[self.row])
        for state in ("non_anatomical","partial","distant","missing","uncertain"):
            job=Mock()
            job.codex_turn.side_effect=[
                dict(text=json.dumps(self.report)),
                dict(text=json.dumps(dict(subjects=[dict(actor="1",state=state,evidence="Tiền cảnh bên phải")])))]
            def review():
                return anatomy.assess(job,None,{},20,[Path("frame"),Path("ref")],"",image_review.BODY_SCHEMA,
                                      dict(self.scene,kind="dialogue"),"test")
            if state=="uncertain":
                with self.assertRaises(store.StoryError):
                    review()
                continue
            result=review()
            self.assertEqual(job.codex_turn.call_args.kwargs["images"],[Path("frame")])
            self.assertEqual(result["anatomy"][0]["visibility"],state)
            if state=="missing":
                self.assertEqual(result["issues"][0]["code"],"identity")
                self.assertEqual(result["repair_scope"],"FULL_REGEN")
                self.assertFalse(anatomy.visibility_verified(result["anatomy"][0],[]))
            else:
                self.assertEqual(result["issues"],[])

    def test_visibility_cannot_be_inferred_from_missing_or_repeated_rows(self):
        self.row.update(dict.fromkeys(anatomy.PARTS,"hidden"))
        judge = dict(actor="1",state="partial",evidence="Góc trái")
        for subjects in ([],[judge,judge],[dict(judge,actor="3")],[dict(judge,evidence=" ")]):
            with self.assertRaises(store.StoryError):
                anatomy.check_visibility(self.report,self.scene,[self.row],lambda _:dict(subjects=subjects))

    def test_staging_only_dispute_preserves_locks_and_critical_faults(self):
        with tempfile.TemporaryDirectory() as d:
            run=SimpleNamespace(path=Path(d))
            item=dict(id="x",group="g",kind="shot",directorHistory=[{}],file="a",body_qa=1,
                      image_repair={"auto_attempts":image_review.MAX_REPAIRS})
            plan=dict(scenes=[dict(scene_id="x")],direction=True,scene_groups={"g":{}},script_hash="a"*64)
            q=dict(scored=True,checked=True,issues=[dict(code="staging")],anatomy=[self.row])
            needs=image_review.needs_staging_review
            self.assertTrue(needs(run,plan,item,q))
            for update in (dict(custom_prompt="a"),dict(director_lock="a"),dict(approved=True),
                           dict(layout_file="x"),dict(directorHistory=[]),dict(image_repair={})):
                self.assertFalse(needs(run,plan,dict(item,**update),q))
            for update in (dict(stagingReviewed=True),dict(issues=[*q["issues"],dict(code="event")]),
                           dict(anatomy=[dict(self.row,neck="error")]),dict(repairScope="FIX_BASE_ASSET")):
                self.assertFalse(needs(run,plan,item,dict(q,**update)))
            plan["scenes"][0]["shot_override"]="Góc nhìn tác giả"
            self.assertFalse(needs(run,plan,item,q))

    def test_staging_requires_positive_evidence_for_every_criterion(self):
        reply={k:dict(status="consistent",evidence="Có mốc nhìn thấy") for k in image_review.STAGING_CRITERIA}
        reply["verdict"]="artistic_choice"
        self.assertTrue(image_review.staging_choice(reply))
        self.assertFalse(image_review.staging_choice(dict(reply,verdict="blocking")))
        for k in image_review.STAGING_CRITERIA:
            for change in (dict(status="conflict"),dict(status="uncertain"),dict(evidence=" ")):
                self.assertFalse(image_review.staging_choice({**reply,k:dict(reply[k],**change)}))

    def test_full_check_and_temporary_crops_are_independent(self):
        job = Mock()
        seen = []
        def turn(provider, prompt, options, *,schema,images,**kwargs):
            self.assertTrue(all(f.is_file() for f in images))
            seen.append(images)
            if schema==anatomy.SECOND:
                self.assertNotIn("Phương án lỗi",prompt)
                return dict(text=json.dumps(dict(bodies=[dict(self.row,left_arm="error",evidence="Tay trái lệch vai")])))
            return dict(text=json.dumps(self.report))
        job.codex_turn.side_effect=turn
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"scene.png"
            Image.new("RGB",(900,500)).save(p)
            self.scene["shot"]="Vật lộn"
            result=anatomy.assess(job,None,{},15,[p],"Phương án lỗi",image_review.BODY_SCHEMA,self.scene,"v")
            self.assertEqual([len(a) for a in seen],[5,5])
            self.assertTrue(result["second_opinion"])
            self.assertEqual(result["issues"][0]["code"],"anatomy")
            self.assertIn("Tay trái lệch vai", result["issues"][0]["message"])
            self.assertNotIn(self.row["evidence"], result["prompt"])
            self.assertTrue(p.is_file())
            self.assertFalse(any(q.exists() for q in seen[0][1:]))

    def test_ambiguous_cannot_pass_silently(self):
        self.row["shoulders"]="uncertain"
        with self.assertRaises(store.StoryError):
            anatomy.enforce(self.report,self.scene,[self.row])

    def test_severe_local_error_is_never_advisory(self):
        self.report["issues"]=[dict(code="anatomy",impact=1,severity="warning",box=None,message="sai")]
        anatomy.enforce(self.report,self.scene,[self.row])
        self.assertEqual(self.report["issues"][0]["severity"],"error")

    def test_ordinary_scene_is_one_turn(self):
        job=Mock()
        job.codex_turn.return_value=dict(text=json.dumps(self.report))
        scene=dict(self.scene,kind="dialogue",shot="Hai người trò chuyện")
        result=anatomy.assess(job,None,{},15,[Path("unused")],"",image_review.BODY_SCHEMA,scene,"v")
        self.assertEqual(result["crop_count"],0)
        self.assertEqual(job.codex_turn.call_count,1)


class EventPlan(unittest.TestCase):
    def test_grounding(self):
        units=[dict(beat="b",text="bầu trời nứt vỡ")]
        event = dict(beat="b",scale=5,quote="nứt vỡ",meaning="Vỡ",anchor="núi",
                     response="Mây tách",cause="Đá rơi",framing="Ngang",avoid="nhầm với mây")
        self.assertEqual(event_direction.validate([event],units)["b"],event)
        for bad in ([],[event,event],[dict(event,quote="nứt đất")],[dict(event,anchor="")]):
            with self.assertRaises(spatial.Invalid):
                event_direction.validate(bad,units)

    def test_change_of_light_does_not_sever_a_continuous_event(self):
        from truyen_ai import environment
        rows = [dict(scene_id=k, combat=dict(encounter="same"), continuous=True, timeline="day",
                     motion=dict(phase=v), environment=dict(light=k))
                for k,v in [("b1","pause"),("b2","build")]]
        groups={k:dict(shots=[k]) for k in ("b1","b2")}
        environment.connect(groups,rows)
        self.assertEqual(groups["b2"]["previous"],"b1")
        self.assertTrue(rows[1]["continuous"])

    def test_event_limits_and_veto(self):
        event=dict(type="tu bổ",scale=5,anchor="mốc núi",cause="Vá",response="liền trời",trace="vết liền")
        s=dict(event=event,motion=dict(phase="build"))
        self.assertNotIn("liền trời",event_direction.brief(s))
        s["motion"]["phase"]="peak"
        self.assertIn("liền trời",event_direction.brief(s))
        s["omit_hints"]=True
        self.assertNotIn("liền trời",event_direction.brief(s))

    def test_source_ambiguity_requires_decision(self):
        issue=dict(scene=1,field="lines.1.text",message="Chủ ý khác nghĩa",rule_id="SOURCE_FACT_MISMATCH",
                   evidence_source="BOOK_EXCERPT",evidence_quote="đón lấy viên đá",fix_hint="xác nhận")
        payload=dict(source="vô ý",source_comparison=[dict(text="đón lấy viên đá")],reading_notes={},
                     address_matrix_vi={},continuity={},segment_id="d",scenes=[dict(lines=[dict(text="vô ý")])])
        result=script_quality.findings([issue],payload)[0]
        self.assertTrue(result["evidence_verified"])
        self.assertTrue(result["manual_reason"])

    def test_alternate_camera_must_keep_cast_and_frame_ids(self):
        frame=dict(id="b",blocking=[dict(form="cat",pose="Ngồi")],action="x",camera="y",change="z")
        data=[dict(id="b",cast=[dict(form="cat")])]
        view_fallback.validate([frame],data)
        for bad in ([],[dict(frame,blocking=[])],[dict(frame,id="another")]):
            with self.assertRaises(spatial.Invalid):
                view_fallback.validate(bad,data)
