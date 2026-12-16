"""Offline tests of evidence, partial upgrades and the reference chain."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import Mock, patch

import test_director_preview as preview
from truyen_ai import location_bible as places, location_upgrade, environment, image_review, world_bible
from truyen_ai.store import StoryError, write_json, read_json


class Places(TestCase):
    def test_source_and_key_validation(self):
        sample = dict(key="x",path=["Sông","Bến"],conflict="",
                      **{k:dict(text="Bến đá", evidence="s1") for k in places.FIELDS})
        rows = [dict(key="x",sources={"s1":{}})]
        places.validate_profiles([sample],rows)
        for invalid in ([], [sample,sample], [dict(sample,key="other")], [dict(sample,path=[])],
                        [dict(sample,identity=dict(text="Sai",evidence="s2"))]):
            with self.assertRaises(StoryError):
                places.validate_profiles(invalid, rows)

    def test_background_cache_by_period_anchors_and_lock(self):
        env = dict(area="Vườn", landmarks="Cổng gỗ", light="Ngày", weather="Mưa",state="",
                   place=dict(key="x",path=["Vườn"],lock="",anchors="Cổng gỗ",avoid="Vực núi"))
        scene = dict(location="Vườn", timeline="t", environment=env)
        old = environment.variant(scene)
        for changed in (dict(env,landmarks="Cổng đá"),dict(env,place=dict(env["place"],lock="Tường vàng")),
                        dict(env,state="Ngói vỡ")):
            self.assertNotEqual(old,environment.variant(dict(scene,environment=changed)))
        self.assertEqual(old,environment.variant(dict(scene,camera="Cận")))
        self.assertNotEqual(old,environment.variant(dict(scene,timeline="Trước")))
        self.assertNotIn("Vực núi",environment.describe(env))
        self.assertIn("Vực núi",places.negative(env))

    def test_spans_are_replaced_once_and_narration_survives(self):
        row = dict(shot="Đá cạnh bờ",camera="Đá",negative="cũ",cast=[dict(blocking="bờ")],
                   lines=[dict(text="Đá cạnh bờ")])
        edits = [dict(old="Đá",new="bờ đá"),dict(old="bờ",new="cổng")]
        location_upgrade.revise_scene(row,edits,dict(area="Vườn"))
        self.assertEqual(row["shot"],"bờ đá cạnh cổng")
        self.assertEqual(row["cast"][0]["blocking"],"cổng")
        self.assertEqual(row["lines"][0]["text"],"Đá cạnh bờ")


class Production(TestCase):
    def setUp(self):
        self.fx = preview.DirectorPreviewTests()
        self.fx.setUp()
        self.addCleanup(self.fx.doCleanups)
        self.run = self.fx.run

    def test_location_view_lock_and_scored_background(self):
        self.fx.wait()
        view = self.fx.assert_preview()
        self.assertEqual(len(view["places"]),1)
        bg = next(i for i in view["images"] if i["kind"]=="background")
        self.assertEqual(bg["quality"]["locationScore"],90)
        self.assertIn("Địa danh",bg["detailedPrompt"])
        item = world_bible.dashboard(self.run)["visuals"]["places"][0]
        self.assertEqual(item["frames"],["s001-b01"])
        self.assertTrue(item["backgrounds"][0]["approved"])
        before = self.run.plan()
        places.set_lock(self.run,item["key"],"Cổng đỏ","")
        with self.assertRaises(StoryError):
            places.set_lock(self.run,item["key"],"Cổng khác","")
        self.assertEqual(before,self.run.plan())
        self.assertFalse(location_upgrade.eligible(self.run,before))
        tags = places.inputs(self.run,self.run.scenes(self.run.approved()),before["direction"]["world"])
        self.assertEqual(tags[0]["sources"]["lock"]["text"],"Cổng đỏ")

    def test_high_score_cannot_hide_wrong_location(self):
        self.fx.wait()
        plan = self.run.plan()
        bg = next(i for i in self.run.image_jobs(plan) if i["kind"]=="background")
        job = Mock()
        import json
        job.codex_turn.return_value = dict(text=json.dumps(dict(scores=dict.fromkeys(image_review.PLACE_WEIGHTS,10),
            mismatch="Thiếu cổng bến",issues=[],notes=[],prompt="",suspect_asset_id="",
            edit_instruction_en="",repair_scope="NONE")))
        report = image_review.inspect(self.run,plan,bg,self.fx.provider,job,{},30,(1280,720),scored=True)
        self.assertEqual(report["location_score"],100)
        self.assertEqual(report["issues"][0]["impact"],10)
        self.assertEqual(report["repair_scope"],"FULL_REGEN")

    def test_migrate_only_selected_group_with_reusable_original(self):
        self.fx.wait()
        run = self.run
        (run.path/"studio/candidate.json").unlink()
        before = run.plan()
        before["direction"]["edition"]="7.4"
        shot=run.job(before,"s001-b01")
        shot["approved"]=False
        write_json(run.path/"image-jobs.json",before)
        self.assertTrue(location_upgrade.eligible(run,before))
        data = deepcopy(before["direction"]["world"]["places"])
        site = next(iter(data.values()))
        site["review"]["decision"]="replace"
        site["fields"]["anchors"]["text"]="Bến đá đỏ"
        locked = deepcopy(before)
        run.job(locked,shot["id"])["director_lock"]=shot["file"]
        selected, held = location_upgrade.select(run,locked,data)
        self.assertFalse(selected)
        self.assertEqual(len(held),1)
        proposal = dict(area="Sông",landmarks="Bến đá đỏ",light="Ngày",weather="Mưa",state="",edits=[])
        with patch.object(places,"plan",return_value=data),patch.object(location_upgrade,"restage",return_value=proposal):
            report=location_upgrade.migrate(run,before,Mock(),Mock())
        self.assertEqual(report["changed"],["s001-b01"])
        after = run.plan()
        item = run.job(after,shot["id"])
        self.assertEqual(item["replace_background_of"],shot["file"])
        self.assertFalse(item["file"])
        self.assertEqual(before["references"],after["references"])
        self.assertEqual(run.job_status(after,item),"Chờ bối cảnh")
        self.assertEqual(read_json(next((run.path/"versions").glob("pre-v7.5-*/image-jobs.json"))),before)
        self.assertFalse(location_upgrade.eligible(run,after))
