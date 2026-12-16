import unittest
from types import SimpleNamespace
from unittest.mock import patch
from truyen_ai import continuity as c
from truyen_ai.store import StoryError
from truyen_ai.image_batches import image_dependencies


def chapter():
    return dict(jobs=[dict(kind="shot", id=t, group=t, approved=True, file=t+".png") for t in "abc"],
                scene_groups={t:dict(id=t,shots=[t],background="base") for t in "abc"},
                scenes=[dict(scene_id=t,location=place,timeline=era,cast=[dict(name="A")])
                        for t,place,era in zip("abc","aba","121")])


@patch("truyen_ai.continuity.history",return_value=[])
class Graph(unittest.TestCase):
    def test_return_and_order(self,history):
        p = chapter()
        c.build(SimpleNamespace(number=3),p)
        self.assertEqual(image_dependencies(p,p["jobs"]),dict(a=set(),b=set(),c={"a"}))
        self.assertEqual(c.links(p,"c")[0]["file"],"a.png")
        p["jobs"][0]["approved"]=False
        self.assertFalse(c.links(p,"c")[0]["file"])

    def test_prior_period(self,history):
        history.return_value = [dict(chapter=1,place="a",era="1",id="z",key="1/z",file="old.png",people=["A"])]
        p = chapter()
        c.build(SimpleNamespace(number=4),p)
        self.assertEqual(c.links(p,"a")[0]["file"],"old.png")
        self.assertFalse(c.links(p,"b"))
        self.assertFalse(image_dependencies(p,p["jobs"])["a"])

    def test_forward_reference(self,history):
        with self.assertRaises(StoryError):
            c.build(SimpleNamespace(number=3),chapter(),dict(links=[
                dict(target="a",source="c",keep="axis",change="")]))

import json
import test_director_preview as preview
from truyen_ai import production


class Production(unittest.TestCase):
    def setUp(self):
        self.fx = fx = preview.DirectorPreviewTests()
        fx.setUp()
        self.addCleanup(fx.doCleanups)
        fx.studio.router_config = SimpleNamespace(enabled=True)
        fx.studio._build_bible = lambda *a,**kw: None
        self.calls = []
        original = fx.provider.turn
        def handle(prompt,options,**kw):
            if kw["schema"]==c.PREFLIGHT:
                return {"text":json.dumps(dict(links=[],summary="OK",problems=[]))}
            if kw["schema"]==production.DECISION:
                self.calls.append(len(fx.provider.draws))
                return {"text":json.dumps(dict(evidence="Đúng diễn biến",notes=[],issues=[]))}
            return original(prompt,options,**kw)
        fx.provider.turn = handle

    def test_pause_then_continue(self):
        fx = self.fx
        job=fx.wait("waiting")
        self.assertTrue(job.get("readerReady"),job["message"])
        self.assertEqual((job["step"],job["stepAction"],job["stepTitle"]), ("reader","reader","Đọc truyện"))
        self.assertNotIn("chain",fx.provider.checks)
        self.assertEqual(fx.synth.call_count,0)
        self.assertEqual(self.calls,[len(fx.provider.draws)])
        self.assertTrue(fx.run.job(fx.run.plan(),"s001-b01")["director_lock"])
        fx.wait(resumeJob=job["id"])
        self.assertEqual(self.calls,[len(fx.provider.draws)])
        fx.assert_preview()
        self.assertNotIn("chain",fx.provider.checks)

    def test_direct_preview_never_calls_optional_report(self):
        fx=self.fx
        with patch.object(fx.studio, "_sequence_check", side_effect=AssertionError("No report requested")):
            fx.wait(stopAtReader=False)
        self.assertFalse(fx.assert_preview()["sequenceReview"])
        fx.synth.assert_called_once()

    def test_stagnation_stops_only_without_progress(self):
        a = dict(cause="acting",impact=10)
        item=dict(directorHistory=[dict(findings=[a]),dict(findings=[a])])
        self.assertTrue(production.stagnating(item,[a]))
        self.assertFalse(production.stagnating(item,[dict(a,impact=7)]))
        b = dict(cause="background",impact=8)
        item=dict(directorHistory=[dict(findings=[i]) for i in (a,b,a,b)])
        self.assertTrue(production.stagnating(item,[a]))
        self.assertFalse(production.stagnating(item,[dict(a,impact=9)]))

    def test_reader_reversible_edit_and_video(self):
        from truyen_ai import reader
        from PIL import Image
        from io import BytesIO
        fx=self.fx
        job=fx.wait("waiting")
        run=fx.run
        original=run.plan()
        old=run.image_plan_hash(original)
        tag=original["scenes"][0]["scene_id"]
        frame=run.job(original,tag)
        buf=BytesIO()
        Image.new("RGB",(450,300),"blue").save(buf,format="PNG")
        body=dict(action="insert",id=tag,cut=1,revision=old)
        saved=reader.apply(run,body,buf.getvalue())
        self.assertEqual(2,len(reader.timeline(run.plan())))
        self.assertEqual(frame,run.job(run.plan(),tag))
        with self.assertRaises(StoryError):
            reader.apply(run,body,buf.getvalue())
        reader.apply(run,dict(action="delete",id=saved["id"],revision=saved["revision"]))
        self.assertEqual(1,len(reader.timeline(run.plan())))
        result=reader.apply(run,dict(action="undo",revision=run.image_plan_hash(run.plan())))
        self.assertEqual(result["revision"],saved["revision"])
        fx.wait(resumeJob=job["id"])
        view=fx.assert_preview()
        self.assertEqual(len(view["reader"]["frames"]),2)
        self.assertTrue(all(r["exact"] for r in view["reader"]["frames"]))
        self.assertEqual(fx.synth.call_count,1)
        reply=reader.apply(run,dict(action="undo",revision=saved["revision"]))
        self.assertEqual(old,reply["revision"])
        other=reader.apply(run,dict(action="replace",id=tag,revision=old),buf.getvalue())
        self.assertNotEqual(reader.timeline(run.plan())[0]["file"],frame["file"])
        with self.assertRaises(StoryError):
            reader.apply(run,dict(action="delete",id=tag,revision=other["revision"]))
        with self.assertRaises(StoryError):
            reader.apply(run,dict(action="replace",id=tag,revision=other["revision"],file="../x.png"))
        self.assertEqual(fx.synth.call_count,1)

    def test_ai_candidate_keeps_sealed_image(self):
        from truyen_ai import reader
        fx=self.fx
        fx.wait("waiting")
        run=fx.run
        plan=run.plan()
        row=reader.timeline(plan)[0]
        request=dict(action="replace",id=row["id"],revision=run.image_plan_hash(plan),
                     instruction="Giữ bờ sông, thêm gợn nước",patch=True)
        done=fx.fx.wait_job(reader.suggest(fx.studio,run,request))
        self.assertEqual(done["state"],"done",done["message"])
        self.assertEqual(plan,run.plan())
        self.assertIn(done["value"]["variant"],reader.versions(run,row["base"]))
        reader.apply(run,dict(request,file=done["value"]["variant"],anchor=True))
        self.assertEqual(c.timeline(run.plan(),1)[0]["file"],done["value"]["variant"])

    def test_editor_ui(self):
        from importlib.util import find_spec
        if not find_spec("playwright"):
            self.skipTest("Requires local browser")
        from playwright.sync_api import sync_playwright, expect
        from threading import Thread
        from truyen_ai.web import StudioHTTP
        from truyen_ai import reader
        fx=self.fx
        fx.wait("waiting")
        fx.studio.router_config=SimpleNamespace(enabled=True,has_key=True,url="")
        original=fx.run.plan()
        row=reader.timeline(original)[0]
        server=StudioHTTP(fx.studio,0)
        Thread(target=server.serve_forever,daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with sync_playwright() as pw:
            browser=pw.chromium.launch(channel="msedge",headless=True)
            try:
                page=browser.new_page()
                page.set_default_timeout(7000)
                errors=[]
                page.on("pageerror",lambda e:errors.append(str(e)))
                for path in ("account","gemini/account"):
                    page.route("**/api/"+path,lambda route:route.fulfill(json={"state":"signed-out"}))
                page.goto(server.url,wait_until="domcontentloaded")
                loc=page.locator
                loc('[data-action="scope"][data-value="3"]').first.click()
                expect(loc('#reader-choice')).to_be_visible()
                expect(loc('#director-progress [data-action="flow3-preview"]')).to_have_text("Tiếp tục")
                expect(loc('.director-rail [aria-current="step"]')).to_contain_text("Đọc truyện")
                loc('[data-action="sequence-report"]').click()
                expect(loc('#reader-report')).to_contain_text("Đã kiểm tra 1 khung")
                expect(loc('#director-progress [data-action="flow3-preview"]')).to_be_enabled()
                loc('[data-action="reader-edit"][data-value^="insert"]').click()
                loc('[data-form="reader-editor"] [name=file]').set_input_files(str(fx.run.store.asset(row["file"])))
                loc('button[value="upload"]').click()
                expect(loc("#reader-choice option")).to_have_count(2)
                loc('[data-action="reader-edit"][data-value^="delete"]').click()
                loc('button[value="delete"]').click()
                expect(loc("#reader-choice option")).to_have_count(1)
                loc('[data-action="reader-undo"]').click()
                expect(loc("#reader-choice option")).to_have_count(2)
                loc('[data-action="reader-undo"]').click()
                expect(loc("#reader-choice option")).to_have_count(1)
                self.assertEqual(original,fx.run.plan())
                self.assertFalse(errors)
                self.assertEqual(fx.synth.call_count,0)
            finally:
                browser.close()

    def test_after_qa_resume_without_redrawing_or_rechecking(self):
        fx=self.fx
        with patch.object(production,"check",side_effect=StoryError("Mất kết nối Director")):
            paused=fx.wait("error")
        self.assertIn("Mất kết nối Director",paused["message"])
        plan=fx.run.plan()
        self.assertEqual(fx.run.pending_images(plan),["s001-b01"])
        self.assertFalse(fx.run.job(plan,"s001-b01")["approved"])
        before=list(fx.provider.draws)
        with patch.object(fx.studio,"_audit_image",side_effect=AssertionError("QA đã lưu")):
            waiting=fx.wait("waiting",resumeJob=paused["id"])
        self.assertTrue(waiting["readerReady"])
        self.assertEqual(fx.provider.draws,before)
        self.assertEqual(len(self.calls),1)

    def test_report_is_advisory_even_with_a_network_failure(self):
        fx=self.fx
        with patch.object(fx.studio,"_sequence_check",side_effect=StoryError("Lỗi kết nối")):
            job=fx.wait("waiting")
            self.assertTrue(job["readerReady"])
            self.assertFalse(fx.studio.view(fx.fx.story,1)["sequenceReview"])
            report=fx.fx.wait_job(fx.studio.start_sequence_report(fx.run,fx.run.image_plan_hash(fx.run.plan())))
            self.assertEqual(report["state"], "error")
            self.assertIn("Lỗi kết nối",report["message"])
            self.assertEqual(fx.studio.view(fx.fx.story,1)["flowJob"]["id"],job["id"])
            fx.wait(resumeJob=job["id"])
        fx.assert_preview()
        self.assertEqual(len(self.calls),1)

    def test_optional_report_overlaps_voice_and_never_repairs(self):
        from threading import Event
        fx=self.fx
        started,release=Event(),Event()
        paused=fx.wait("waiting")
        run=fx.run
        original=run.plan()
        rev=run.image_plan_hash(original)
        fx.provider.sequence=[[fx.finding]]
        check=fx.studio._sequence_check
        def wait_for_voice(*args):
            started.set()
            if not release.wait(30):
                raise AssertionError("Voice blocked by report")
            return check(*args)
        with patch.object(fx.studio,"_sequence_check",side_effect=wait_for_voice):
            with self.assertRaises(StoryError):
                fx.studio.start_sequence_report(run,"stale")
            job=fx.studio.start_sequence_report(run,rev)
            try:
                self.assertTrue(started.wait(4))
                with self.assertRaises(StoryError):
                    fx.studio.start_sequence_report(run,rev)
                fx.wait(resumeJob=paused["id"])
                fx.synth.assert_called_once()
                self.assertIsNone(fx.studio.jobs.get(job["id"])["ended"])
            finally:
                release.set()
            done=fx.fx.wait_job(job)
        self.assertEqual(done["state"],"done",done["message"])
        self.assertEqual(done["value"]["completed"],1)
        self.assertEqual(done["value"]["total"],1)
        result=fx.assert_preview()["sequenceReview"]
        self.assertTrue(result["readerTimeline"])
        self.assertEqual(result["suggestions"][0]["frame"],fx.finding["frame"])
        self.assertEqual(original,run.plan())
        self.assertFalse(fx.provider.calls)

    def test_edit_during_report_discards_stale_results_and_reuses_cache(self):
        from threading import Event
        from truyen_ai import reader, sequence_review
        fx=self.fx
        fx.wait("waiting")
        run=fx.run
        plan=run.plan()
        old=run.image_plan_hash(plan)
        started,release=Event(),Event()
        turn=fx.provider.turn
        def delay(prompt,options,**kwargs):
            if kwargs["schema"]==sequence_review.REVIEW:
                started.set()
                release.wait(20)
            return turn(prompt,options,**kwargs)
        fx.provider.turn=delay
        job=fx.studio.start_sequence_report(run,old)
        try:
            self.assertTrue(started.wait(5))
            row=reader.timeline(plan)[0]
            with fx.studio.jobs.while_idle(run.story_id,all_jobs=True,allow_report=True):
                reader.apply(run,dict(action="insert",id=row["id"],cut=1,revision=old,file=row["file"]))
        finally:
            release.set()
        self.assertEqual(fx.fx.wait_job(job)["state"],"error")
        self.assertFalse(sequence_review.report(run,run.plan()))
        current=run.image_plan_hash(run.plan())
        done=fx.fx.wait_job(fx.studio.start_sequence_report(run,current))
        self.assertEqual(done["state"],"done",done["message"])
        self.assertEqual(sequence_review.report(run,run.plan())["frames"],2)
        reader.apply(run,dict(action="undo",revision=current))
        self.assertFalse(sequence_review.report(run,run.plan()))
        done=fx.fx.wait_job(fx.studio.start_sequence_report(run,old))
        self.assertEqual(done["state"],"done",done["message"])
        self.assertEqual(fx.provider.checks.count("chain"),2)
        self.assertFalse(fx.synth.called)

    def test_cancel_report_keeps_reader_checkpoint(self):
        from threading import Event
        from truyen_ai import sequence_review
        fx=self.fx
        paused=fx.wait("waiting")
        run=fx.run
        ready=Event()
        turn=fx.provider.turn
        def delay(prompt,options,**kwargs):
            if kwargs["schema"]==sequence_review.REVIEW:
                ready.set()
                kwargs["cancel"].wait(10)
            return turn(prompt,options,**kwargs)
        fx.provider.turn=delay
        task=fx.studio.start_sequence_report(run,run.image_plan_hash(run.plan()))
        self.assertTrue(ready.wait(5))
        fx.studio.jobs.control(run.story_id,1,task["id"],"cancel")
        self.assertEqual(fx.fx.wait_job(task)["state"],"cancelled")
        self.assertFalse(sequence_review.report(run,run.plan()))
        self.assertEqual(fx.studio.jobs.latest(run.story_id,"flow",1)["id"],paused["id"])
        self.assertFalse(fx.synth.called)
