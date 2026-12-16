"""Studio v7 migration, local browser and preview regressions. All models are fakes."""
import json
from importlib.util import find_spec
from threading import Event, Thread
import unittest
from unittest.mock import patch

import test_director_preview as preview
from truyen_ai import character_design, director, world_bible, world_migration, scene_design
from truyen_ai.store import read_json, StoryError
from truyen_ai.web import StudioHTTP


class DesignProvider(preview.Provider):
    def turn(self,prompt,options,*,schema=None,emit,**kwargs):
        from truyen_ai import continuity, production
        if schema==continuity.PREFLIGHT:
            return dict(text=json.dumps(dict(summary="OK",links=[],problems=[])))
        if schema==production.DECISION:
            return dict(text=json.dumps(dict(evidence="Cô đợi đò",notes=[],issues=[])))
        if schema==world_bible.SCHEMA:
            return dict(text=json.dumps(dict(facts=[dict(subject="Mây",detail="Cô đợi đò.",source="s001",
                        kind="character",known_by=[],period="nay",status="explicit")])))
        if schema==character_design.DESIGN:
            return dict(text=json.dumps(dict(forms=[dict(form="A",signature="Áo xanh",accessory="Khăn",
                    effects="Nắng",avoid="Tóc tím",confidence="story")],changes=[],issues=[])))
        if schema==scene_design.SCHEMA:
            return dict(text=json.dumps(dict(scenes=[dict(scene="s001",context="journey",intent="Chờ đò")],
                        looks=[dict(form="A",scenes=["s001"],wardrobe="",accent="Khăn",status="visible",
                                    source="approved",reason="Theo mẫu")])))
        if schema==director.WORLD:
            assert 'Cô đợi đò.' in prompt
        if schema==director.BOARD:
            assert 'Khăn' in prompt
        return super().turn(prompt,options,schema=schema,emit=emit,**kwargs)


class Migration(unittest.TestCase):
    def setUp(self):
        self.fixture=preview.DirectorPreviewTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.studio=self.fixture.studio
        self.run=self.fixture.run

    def test_memory_to_unpublished_video_preserves_script(self):
        self.studio.provider=self.fixture.provider=DesignProvider()
        from types import SimpleNamespace
        self.studio.router_config=SimpleNamespace(enabled=True)
        self.fixture.wait(stopAtReader=False)
        self.fixture.assert_preview()
        self.assertEqual(self.run.plan()["direction"]["version"],7)
        self.assertEqual(world_bible.dashboard(self.run)["docs"],1)
        self.assertIn("Áo xanh",self.run.plan()["scenes"][0]["world_cues"][0])
        self.assertEqual(self.run.plan()["scenes"][0]["occasion"]["context"], "journey")
        self.assertIn("Mây · Chỉ khi lọt hình · Khăn", self.fixture.provider.draws[-1])
        self.assertTrue(list((world_bible.folder(self.run)/"art").glob("*.json")))

    def test_world_focused_preview_rechecks_chain_without_redrawing(self):
        from truyen_ai import sequence_review, image_review
        from truyen_ai.store import write_json
        self.fixture.wait()
        p=self.run.plan()
        target=self.run.job(p,p["scenes"][0]["scene_id"])
        standard=image_review.review_input(self.run,p,target)[-1]
        before=list(self.fixture.provider.draws)
        p["sequence_policy"]="world_bible"
        write_json(self.run.path/"image-jobs.json",p)
        self.assertNotEqual(standard,image_review.review_input(self.run,p,target)[-1])
        world_bible.author_fact(self.run,dict(subject="Mây",kind="design",detail="Đeo hoa tai bạc.",
                                               start=1,reveal=1,known_by=[]))
        with patch.object(self.fixture.provider,"turn",wraps=self.fixture.provider.turn) as calls:
            self.fixture.wait()
        reviews=[x.args[0] for x in calls.call_args_list if x.kwargs.get("schema")==sequence_review.REVIEW]
        self.assertEqual(len(reviews),1)
        self.assertIn("Đeo hoa tai bạc",reviews[0])
        self.assertIn(sequence_review.FOCUS,reviews[0])
        self.assertEqual(self.fixture.provider.draws,before)
        self.fixture.assert_preview()
        target["frame_composition"]="plain"
        self.assertIn("giày dép",image_review.narrative_checks(self.run,p,target))
        target["custom_prompt"]=True
        self.assertNotIn("giày dép",image_review.narrative_checks(self.run,p,target))

    def test_inherited_defect_edit_is_bounded_and_never_edits_a_sheet(self):
        from truyen_ai.image_review import derivative_region
        item=dict(kind="shot",directorHistory=[dict(mode="restage")])
        issue=dict(code="identity",box=[283,309,312,419])
        quality=dict(repairScope="FIX_BASE_ASSET",issues=[issue],scored=True)
        self.assertEqual(derivative_region(item,quality),(271,297,324,431))
        for safe in (dict(kind="reference"),dict(custom_prompt=True),dict(directorHistory=[]),
                     dict(image_repair={"auto_attempts":1})):
            self.assertIsNone(derivative_region(dict(item,**safe),quality))
        for refused in (dict(code="background"),dict(box=None),dict(box=[0,0,999,999])):
            self.assertIsNone(derivative_region(item,dict(quality,issues=[dict(issue,**refused)])))

    def test_migration_copies_plan_and_rejects_stale_inspection(self):
        self.fixture.wait()
        old=self.run.plan()
        tag=old["scenes"][0]["scene_id"]
        revision=self.run.image_plan_hash(old)
        report=dict(revision=revision,checked=1,issues=[self.fixture.finding])
        from truyen_ai.studio_jobs import StudioJob
        job=StudioJob(self.run.story_id,1,"bible","1","",self.studio.jobs.lock)
        def migrate():
            return world_migration.migrate(self.run,job,self.studio.provider,{},self.studio.image_batches,10,
                                           inspection=report)
        reply=dict(preview.decision(),destination="NEW",axis="trái",
                   set=dict(mode="hoi-tuong",timeline="truoc",location="Cầu đá",layout="cây cổ thụ"))
        with patch.object(world_migration.director_repair,"propose",return_value=reply):
            result=migrate()
            self.assertEqual(result["changed"],[tag])
            with self.assertRaises(StoryError):
                migrate()
        new=self.run.plan()
        self.assertEqual(old,read_json(self.run.path/"versions"/("pre-v7-"+revision[:16])/"image-jobs.json"))
        self.assertEqual(old["scenes"][0]["lines"],new["scenes"][0]["lines"])
        self.assertEqual(self.run.job(old,tag)["file"],self.run.job(new,tag)["file"])
        self.assertFalse(self.run.job(new,tag)["approved"])
        self.assertEqual(new["scenes"][0]["location"],"Cầu đá")
        self.assertEqual(len(self.run.pending_images(new)),2)

    def test_unapproved_look_substitution_rejected_even_if_offscreen(self):
        self.fixture.wait()
        plan=self.run.plan()
        tag=plan["scenes"][0]["scene_id"]
        reply=preview.decision()
        reply["frames"][0].update(offscreen=["unknown"],visible=[])
        with self.assertRaises(StoryError):
            world_migration.director_repair.revise(self.run,plan,tag,[self.fixture.finding],reply)

    def test_plain_composition_does_not_change_existing_review_input(self):
        self.fixture.wait()
        plan=self.run.plan()
        tag=plan["scenes"][0]["scene_id"]
        item=self.run.job(plan,tag)
        item.pop("frame_composition",None)
        self.assertIn("cắt để ghép trang",self.run.image_request(plan,item,for_review=True)["prompt"])
        item["frame_composition"]="plain"
        self.assertIn("không cắt ghép trang",self.run.image_request(plan,item,for_review=True)["prompt"])

    def test_last_reframe_limited_to_repeated_establishing_errors(self):
        from truyen_ai import director_repair
        self.fixture.wait()
        plan=self.run.plan()
        scene=plan["scenes"][0]
        tag=scene["scene_id"]
        item=self.run.job(plan,tag)
        history=item["directorHistory"]=[dict(findings=[dict(cause="staging")]) for _ in range(2)]
        def lock():
            return director_repair.locked_reason(self.run,plan,item)
        self.assertIn("hết 2",lock())
        scene.update(cast=[],offscreen=[])
        self.assertFalse(lock())
        item["custom_prompt"]="Giữ bố cục riêng"
        self.assertIn("Prompt riêng",lock())
        item.pop("custom_prompt")
        history.append(dict(findings=[dict(cause="staging")]))
        self.assertIn("hết 3",lock())

    def test_sequence_uses_later_matching_cast_only_for_shared_staging_error(self):
        from copy import deepcopy
        from truyen_ai import director_repair as repair
        from truyen_ai.store import write_json
        self.fixture.wait()
        plan=self.run.plan()
        plan["world_migration"]=dict(version=7)
        scene=plan["scenes"][0]
        tag=scene["scene_id"]
        item=self.run.job(plan,tag)
        item["directorHistory"]=[dict(mode="restage",findings=[self.fixture.finding])]
        locked,wide="s001-b02","s001-b03"
        for key in (locked,wide):
            row=deepcopy(scene)
            row["scene_id"]=key
            plan["scenes"].append(row)
            plan["scene_groups"][item["group"]]["shots"].append(key)
            j=dict(item,id=key,custom_prompt=key==locked,directorHistory=[])
            plan["jobs"].append(j)
        plan["scenes"][1]["cast"]=[]
        issues=[dict(self.fixture.finding,frame=k,evidence=f"Lệch giữa {tag} và {wide}.") for k in (locked,wide)]
        path=self.run.path/"studio"/"sequence-review.json"
        write_json(path,dict(revision=self.run.image_plan_hash(plan),issues=issues))
        anchors=repair.alignments(self.run,plan)
        self.assertEqual(list(anchors),[tag])
        self.assertEqual(anchors[tag]["id"],wide)
        item["continuity_anchor"]=dict(id=wide,file=item["file"])
        request=self.run.image_request(plan,item)
        self.assertEqual(request["references"][0]["role"],"continuity")
        write_json(path,dict(revision=self.run.image_plan_hash(plan),issues=issues))
        self.assertFalse(repair.alignments(self.run,plan))
        item.pop("continuity_anchor")
        self.assertFalse(repair.alignments(self.run,plan))
        item["custom_prompt"]=True
        write_json(path,dict(revision=self.run.image_plan_hash(plan),issues=issues))
        self.assertFalse(repair.alignments(self.run,plan))

    def test_relocate_first_frame_preserves_remaining_chain(self):
        self.fixture.wait()
        plan=self.run.plan()
        tag=plan["scenes"][0]["scene_id"]
        item=self.run.job(plan,tag)
        old=item["group"]
        group=plan["scene_groups"][old]
        group["shots"].extend(["next","last"])
        plan["jobs"].extend([dict(item,id="next"),dict(item,id="last")])
        plan["scene_groups"]["other"]=dict(group,id="other",shots=["other"],location="Cầu")
        world_migration.relocate(self.run,plan,tag,dict(destination="other",axis="trái",decision="đổi nơi"))
        self.assertEqual(group["shots"],["next","last"])
        self.assertEqual(plan["scene_groups"][item["group"]]["location"],"Cầu")

    def test_coverage_insert_keeps_both_prompts_and_partitions_the_prior_line(self):
        from copy import deepcopy
        from truyen_ai import director_repair as repair
        self.fixture.wait()
        plan=self.run.plan()
        plan["world_migration"]=dict(version=7)
        first=plan["scenes"][0]
        first["duration"]=first["lines"][0]["seconds"]=4
        item=self.run.job(plan,first["scene_id"])
        other=deepcopy(first)
        tag=other["scene_id"]="s001-b02"
        other["lines"][0].update(beat=tag,id="s001-l02",text="Cô rời bến.")
        plan["scenes"].append(other)
        target=dict(item,id=tag,custom_prompt=True)
        plan["jobs"].append(target)
        plan["scene_groups"][item["group"]]["shots"].append(tag)
        before=[(j["file"],j["prompt"]) for j in (item,target)]
        issue=[dict(self.fixture.finding,frame=tag,cause="coverage")]
        self.assertFalse(repair.insert_anchor(self.run,plan,target,[self.fixture.finding]))
        answer=dict(preview.decision(tag=tag),mode="insert",split_after=4,axis="trái",
                    set=dict(location="Biển",timeline="nay",mode="hien-tai",layout="mặt biển"))
        original=[dict(lines=deepcopy(first["lines"]+other["lines"]))]
        with patch.object(self.run,"scenes",return_value=original):
            with self.assertRaises(StoryError):
                repair.insert_coverage(self.run,deepcopy(plan),tag,issue,dict(answer,split_after=1))
            new=repair.insert_coverage(self.run,plan,tag,issue,answer)
            self.assertEqual(new, tag+"-insert")
            self.assertEqual(repair.sequence_review.verify_coverage(self.run,plan)["frames"],3)
        self.assertEqual(before,[(j["file"],j["prompt"]) for j in (item,target)])
        self.assertFalse(repair.insert_anchor(self.run,plan,target,issue))
        self.assertFalse(self.run.job(plan,new)["approved"])
        self.assertEqual(plan["scenes"][-1]["lines"][0]["id"],"s001-l02")
        self.assertEqual(first["lines"][0]["end"],other["lines"][0]["start"])

    @unittest.skipUnless(find_spec("playwright"),"Optional Edge test")
    def test_world_dialog_add_and_search(self):
        from playwright.sync_api import sync_playwright
        server=StudioHTTP(self.studio,0)
        original=self.studio.view
        release=Event()
        def slow_view(*args):
            value=original(*args)
            release.wait(8)
            return value
        self.studio.view=slow_view
        Thread(target=server.serve_forever,daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with sync_playwright() as pw:
            browser=pw.chromium.launch(channel="msedge",headless=True)
            page=browser.new_page()
            page.set_default_timeout(8500)
            errors=[]
            page.on("pageerror",lambda e:errors.append(str(e)))
            for path in ("account","gemini/account"):
                page.route("**/api/"+path,lambda route:route.fulfill(json={"state":"signed-out"}))
            with page.expect_response(lambda response: "/api/view?" in response.url) as view:
                page.goto(server.url,wait_until="domcontentloaded")
                page.locator('[data-action="world-bible"]').click()
                page.get_by_text("Thêm thiết lập tác giả").click()
                release.set()
            self.assertTrue(view.value.ok)
            page.locator('input[name="subject"]').fill("Mây")
            page.locator('textarea[name="detail"]').fill("Đeo hoa tai bạc.")
            page.get_by_text("Lưu và khóa").click()
            page.locator(".wb-row").first.wait_for()
            page.locator('input[name="q"]').fill("Mây")
            page.get_by_role("button",name="Tra cứu").click()
            self.assertIn("Đeo hoa tai bạc",page.locator(".wb-list").inner_text())
            self.assertFalse(errors)
            browser.close()
