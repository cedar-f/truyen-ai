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
        self.assertEqual(fx.synth.call_count,0)
        self.assertEqual(self.calls,[len(fx.provider.draws)])
        self.assertTrue(fx.run.job(fx.run.plan(),"s001-b01")["director_lock"])
        fx.wait(resumeJob=job["id"])
        self.assertEqual(self.calls,[len(fx.provider.draws)])
        fx.assert_preview()

    def test_stagnation_stops_only_without_progress(self):
        a = dict(cause="acting",impact=10)
        item=dict(directorHistory=[dict(findings=[a]),dict(findings=[a])])
        self.assertTrue(production.stagnating(item,[a]))
        self.assertFalse(production.stagnating(item,[dict(a,impact=7)]))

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
