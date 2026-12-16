"""Regression tests for the studio-v8 frame repair patch. Offline only."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from PIL import Image
import test_v8
import test_director_preview as preview
from truyen_ai import frame_history as history, frame_policy as policy, production, style_reference, image_review
from truyen_ai.store import Store, StoryError


class Policy(unittest.TestCase):
    def test_roles_belong_to_a_beat(self):
        scene=dict(cast=[dict(name="An"),dict(name="Lan"),dict(name="Khách",body="Tập thể đứng quanh bàn"),
                        dict(name="Người qua đường")],lines=[dict(speaker="An",text="Xin chào")])
        self.assertEqual([p["role"] for p in policy.roles(scene)],["chính","phụ","quần chúng","nền"])
        scene["lines"][0]["speaker"]="Lan"
        self.assertEqual([p["role"] for p in policy.roles(scene)],["phụ","chính","quần chúng","nền"])
        self.assertTrue(policy.brief(scene,{})["grouped"])

    def test_minor_staging_is_not_a_counting_gate(self):
        scene=dict(cast=[dict(name="Đoàn người")],lines=[])
        issue=dict(code="staging",origin="artistic",root="crowd",message="Lệch khe giữa hai hàng",severity="error",impact=10)
        def check(row,manual=False):
            out=row.copy()
            policy.classify(out,row,policy.brief(scene,{},manual))
            return out.get("advisory",False)
        self.assertTrue(check(issue))
        self.assertFalse(check(issue,True))
        self.assertFalse(check(dict(issue,origin="story")))
        self.assertFalse(check(dict(issue,message="Nhân vật lạ xuất hiện")))
        for code in ("anatomy","accessory","identity","event"):
            self.assertFalse(check(dict(issue,code=code)))

    def test_different_codes_same_crowd_and_other_repeating_defects(self):
        rows = [[dict(cause="identity",evidence="Thiếu 3 người ở vòng sau")],
                [dict(cause="acting",evidence="Hai cánh nhìn sai hướng"),dict(cause="staging",evidence="Khe đội hình")],
                [dict(cause="staging",evidence="Quần chúng không đúng khoảng cách")]]
        item=dict(directorHistory=[dict(findings=r) for r in rows[:2]])
        self.assertTrue(production.stagnating(item,rows[-1]))
        self.assertFalse(production.stagnating(item,[dict(rows[-1][0],impact=6)]))
        self.assertEqual(policy.root(dict(code="identity",message="Nhân vật lạ trong đám đông")),"identity")
        improving = [dict(findings=[dict(cause="anatomy",impact=v)]) for v in range(10,4,-1)]
        self.assertFalse(production.stagnating(dict(directorHistory=improving),[dict(cause="anatomy",impact=4)]))

    def test_neutral_palette_is_cached_and_does_not_replace_source(self):
        with TemporaryDirectory() as temp:
            store=Store(Path(temp))
            run=SimpleNamespace(store=store,story_id="test")
            src=store.data/"test.png"
            Image.linear_gradient("L").convert("RGB").save(src)
            data=src.read_bytes()
            raw=dict(file=store.relative(src),version="first",identity="subject")
            target=style_reference.swatches(run,raw)
            self.assertEqual(target,style_reference.swatches(run,raw))
            self.assertNotIn("identity",target)
            self.assertNotEqual(raw["file"],target["file"])
            self.assertEqual(src.read_bytes(),data)
            with Image.open(store.asset(target["file"])) as im:
                self.assertEqual(im.size,(512,512))


class Recovery(unittest.TestCase):
    def setUp(self):
        harness=test_v8.Production()
        self.addCleanup(harness.doCleanups)
        harness.setUp()
        self.fx=harness.fx

    def stuck(self):
        fx=self.fx
        original=fx.provider.turn
        answers=[preview.decision("Qua vai"),preview.decision("Gần hơn")]
        fx.provider.decisions=answers.copy()
        def handler(prompt,options,**kw):
            reply=original(prompt,options,**kw)
            if kw["schema"]==image_review.FRAME_BODY_SCHEMA:
                review=json.loads(reply["text"])
                issue=dict(code="acting" if fx.provider.calls else "staging",root="crowd",origin="story",
                    message="Cả đoàn làm sai hành động",severity="error",impact=10,box=None)
                review.update(issues=[issue]*(1+len(fx.provider.calls)),prompt="Sửa nhóm",repair_scope="FULL_REGEN")
                reply["text"]=json.dumps(review)
            return reply
        fx.provider.turn=handler
        job=fx.wait("waiting")
        self.assertIn("So sánh phiên bản",job["message"])
        self.assertEqual(len(fx.provider.calls),2)
        self.assertIn("Giản lược",fx.provider.calls[-1][1])
        return job

    def test_loop_stops_and_choices_are_durable(self):
        fx=self.fx
        job=self.stuck()
        tag="s001-b01"
        run=fx.run
        count=len(fx.provider.draws)
        resumed=fx.wait("waiting",resumeJob=job["id"])
        self.assertIn("So sánh phiên bản",resumed["message"])
        self.assertEqual(count,len(fx.provider.draws))
        p=run.plan()
        rows=history.table(run,p,tag)
        self.assertGreaterEqual(len(rows),5)
        self.assertTrue(all(r["source"]=="QA" and r["issues"] for r in rows))
        body=dict(id=tag,revision=run.image_plan_hash(p),file=rows[-1]["file"])
        for invalid in [dict(body,revision="expired"),dict(body,file="../elsewhere.png")]:
            with self.assertRaises(StoryError):
                history.choose(run,invalid)
        history.choose(run,body)
        item=run.job(run.plan(),tag)
        self.assertEqual(item["file"],body["file"])
        self.assertEqual(item["sealed_by"],"viewer")
        self.assertTrue(item["approved"])
        with self.assertRaises(StoryError):
            history.choose(run,dict(body,revision=run.image_plan_hash(run.plan())))
        reader=fx.wait("waiting",resumeJob=resumed["id"])
        self.assertTrue(reader["readerReady"])
        self.assertEqual(count,len(fx.provider.draws))
        self.assertFalse(fx.synth.called)

    def test_manual_image_skips_qa_and_stays_locked(self):
        fx=self.fx
        paused=self.stuck()
        run=fx.run
        p=run.plan()
        tag="s001-b01"
        shot=run.job(p,tag)
        rev=run.image_request(p,shot)["revision"]
        with self.assertRaises(StoryError):
            fx.studio.approve_image(run,tag,rev)
        with self.assertRaises(StoryError):
            fx.studio.approve_image(run,tag,"outdated",manual=True)
        count=len(fx.provider.draws)
        fx.studio.approve_image(run,tag,rev,manual=True)
        saved=run.job(run.plan(),tag)
        self.assertEqual(saved["sealed_by"],"viewer")
        self.assertEqual(saved["director_lock"],shot["file"])
        self.assertTrue(fx.wait("waiting",resumeJob=paused["id"])["readerReady"])
        self.assertEqual(count,len(fx.provider.draws))

    def test_compare_and_lock_in_browser(self):
        self.browser_approval(compare=True)

    def test_manual_image_in_browser(self):
        self.browser_approval(compare=False)

    def browser_approval(self, compare):
        from importlib.util import find_spec
        if not find_spec("playwright"):
            self.skipTest("Requires local browser")
        from playwright.sync_api import sync_playwright, expect
        from threading import Thread
        from truyen_ai.web import StudioHTTP
        self.stuck()
        fx=self.fx
        fx.studio.router_config=SimpleNamespace(enabled=True,has_key=True,url="")
        server=StudioHTTP(fx.studio,0)
        Thread(target=server.serve_forever,daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with sync_playwright() as pw:
            browser=pw.chromium.launch(channel="msedge",headless=True)
            try:
                page=browser.new_page()
                page.set_default_timeout(9000)
                errors=[]
                page.on("pageerror",lambda e:errors.append(str(e)))
                for path in ("account","gemini/account"):
                    page.route("**/api/"+path,lambda route:route.fulfill(json={"state":"signed-out"}))
                page.goto(server.url,wait_until="domcontentloaded")
                loc=page.locator
                loc('[data-action="scope"][data-value="3"]').first.click()
                loc('.flow3-tabs [data-value="frames"]').click()
                if not compare:
                    filename=fx.run.job(fx.run.plan(),"s001-b01")["file"]
                    with page.expect_response(lambda r:r.url.endswith("/api/frame-select")) as selected:
                        loc('[data-action="manual-image"]').first.click()
                    self.assertTrue(selected.value.ok,selected.value.text())
                    expect(loc('[data-action="manual-image"]')).to_have_count(0)
                    saved=fx.run.job(fx.run.plan(),"s001-b01")
                    self.assertEqual((saved["director_lock"],saved["sealed_by"]),(filename,"viewer"))
                    self.assertFalse(errors)
                    return
                loc('[data-action="frame-versions"]').click()
                form=loc('[data-form="frame-select"]')
                choice=form.locator('input[name=file]').last
                choice.check()
                filename=choice.input_value()
                with page.expect_response(lambda r:r.url.endswith("/api/frame-select")) as selected:
                    form.locator('[type=submit]').click()
                self.assertTrue(selected.value.ok,selected.value.text())
                expect(form).to_be_hidden(timeout=8000)
                expect(loc('[data-action="frame-versions"]')).to_have_count(0)
                shot=fx.run.job(fx.run.plan(),"s001-b01")
                self.assertEqual(shot["director_lock"],filename)
                self.assertEqual(shot["sealed_by"],"viewer")
                self.assertFalse(errors)
            finally:
                browser.close()
