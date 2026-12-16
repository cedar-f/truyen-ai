from copy import deepcopy
from unittest import TestCase
from unittest.mock import Mock, patch

import test_director_preview as preview
from truyen_ai import environment, image_batches, image_review, location_upgrade, spatial, spatial_upgrade
from truyen_ai.store import StoryError, read_json, write_json


def space(**changes):
    row = dict.fromkeys(spatial.SPACE["properties"],"")
    row.update(scenes=["s001"],zone="Sảnh",use="Đón khách",scale="Rộng",
               focus="Bục cuối sảnh",axis="Cửa đối diện bục",reason="Lễ khai mạc",evidence="s001",
               avoid="Bục ở lối đi",condition="Bục đang dựng")
    row.update(changes)
    return row


class Layout(TestCase):
    def test_validate_unique_zones_and_sources(self):
        block = [dict(key="a",script={"s001":{},"s002":{}})]
        second = space(scenes=["s002"],evidence="art")
        spatial.validate([dict(key="a",zones=[space(),second])],block)
        for z in ([space()], [space(),space()], [space(axis=""),second],
                  [space(evidence="s002"),second],[space(),second,second]):
            with self.assertRaises(StoryError):
                spatial.validate([dict(key="a",zones=z)],block)

    def test_camera_projection_does_not_add_cast_or_facts(self):
        value = spatial.projection(space(owner="Chủ nhà",rank="Khách quý",reason="Nguồn sau"))
        self.assertNotIn("owner",value)
        self.assertNotIn("reason",value)
        self.assertIn("Cửa đối diện bục",spatial.describe(value))

    def test_new_zone_forces_separate_room_in_shared_interval(self):
        rows = [dict(id="a",place={},space=space()),dict(id="b",place={},space=space(zone="Bếp"))]
        env = dict(area="Nhà",landmarks="Bàn",light="",state="",weather="")
        units = [dict(parent=k,environment=env,continuous=True) for k in "aab"]
        spatial.bind_units(units,dict(scenes=rows))
        self.assertTrue(units[1]["continuous"])
        self.assertFalse(units[2]["continuous"])
        self.assertTrue(units[2]["environment_reset"])
        self.assertNotIn("space",env)
        self.assertEqual(units[1]["environment"]["space"]["zone"],"Sảnh")

    def test_current_condition_takes_precedence_over_opening(self):
        env = dict(place=dict(key="x",path=["Sảnh"],history="Đang thi công",lock=""),
                   space=space(),area="Sảnh",landmarks="Cửa",weather="",light="",state="Đã hoàn thành")
        brief = environment.describe(env)
        self.assertNotIn("đang dựng",brief)
        self.assertNotIn("Đang thi công",brief)
        self.assertIn("Đã hoàn thành",brief)
        guide = image_review.place_checks({},dict(kind="background",environment=env),True)
        self.assertIn("Đã hoàn thành",guide)
        self.assertNotIn("đang dựng",guide)
        self.assertIn("condition",env["space"])

    def test_camera_is_not_part_of_primary_set_identity(self):
        env = dict(area="Nhà",landmarks="Bàn",light="",state="",weather="",space=space())
        scene = dict(location="Đường",timeline="Sáng",environment=env)
        self.assertEqual(environment.variant(scene),environment.variant(dict(scene,camera="Góc thấp")))
        self.assertNotEqual(environment.variant(scene),environment.variant(
            dict(scene,environment=dict(env,space=space(axis="Cổng hông")))))

    def test_short_scene_needs_no_extra_view_request(self):
        agent = Mock()
        self.assertEqual(spatial.views(agent,{"a":dict(frames={"A":"Gần","B":"Xa"})}),{})
        agent.request.assert_not_called()

    def test_invalid_view_never_binds_to_unrelated_frame(self):
        agent = Mock()
        def turn(*args,check,**kwargs):
            value = dict(views=[dict(view="side",camera="Ngang",shots=["X"],reason="Cần góc bên")])
            check(value)
            return value
        agent.request.side_effect=turn
        with self.assertRaises(spatial.Invalid):
            spatial.views(agent,{"g":dict(frames=dict.fromkeys("ABC","Toàn cảnh"))})

    def test_dependent_view_waits_for_approved_master(self):
        group = dict(background="m",view_map={"a":"v"},shots=["a","b"])
        items = [dict(id="m"),dict(id="v",base_id="m"),dict(id="a",group="g"),dict(id="b",group="g")]
        deps = image_batches.image_dependencies(dict(scene_groups={"g":group}),items)
        self.assertEqual(deps,{"m":set(),"v":{"m"},"a":{"m","v"},"b":{"m","a"}})

    def test_locked_successor_prevents_cross_group_replacement(self):
        p = dict(scenes=[dict(scene_id=k,source_scene_id="s001") for k in "ab"],
                 scene_groups={"a":dict(background="one",shots=["a"]),
                               "b":dict(background="two",shots=["b"],previous="a")})
        result = {"s":dict(sets={k:dict(decision="replace") for k in ("one","two")},spaces=[space()])}
        self.assertEqual(spatial_upgrade.selected(p,result,{"two"}),(set(),["one","two"]))


class Studio(TestCase):
    def setUp(self):
        self.fx = preview.DirectorPreviewTests()
        self.fx.setUp()
        self.addCleanup(self.fx.doCleanups)
        self.fx.wait()
        self.run = self.fx.run

    def test_change_and_reuse_view_with_exact_master(self):
        plan = self.run.plan()
        group = next(iter(plan["scene_groups"].values()))
        master = self.run.job(plan,group["background"])
        tag = group["shots"][0]
        selections = {tag:dict(view="side",camera="Từ bên phải",reason="Thấy sân")}
        spatial.bind_views(self.run,plan,selections,{})
        side = self.run.job(plan,group["view_map"][tag])
        self.assertEqual(self.run.job_status(plan,side),"Chờ ảnh")
        self.assertEqual(self.run.job_status(plan,self.run.job(plan,tag)),"Chờ bối cảnh")
        self.assertIn(master["file"],[r["file"] for r in self.run.image_request(plan,side)["references"]])
        side.update(approved=True,file=master["file"],view_source=master["file"],version=1)
        self.assertEqual(self.run.job_status(plan,side),"Đã duyệt")
        master["approved"]=False
        self.assertEqual(self.run.job_status(plan,side),"Chờ bối cảnh")
        master["approved"]=True
        side["view_source"]="stale.png"
        self.assertEqual(self.run.job_status(plan,side),"Cần tạo lại")

    def test_unfinished_migration_guard_and_snapshot(self):
        run = self.run
        before = run.plan()
        before["direction"]["edition"]="7.6"
        tag = before["scenes"][0]["scene_id"]
        item = run.job(before,tag)
        item["approved"]=False
        self.assertFalse(spatial_upgrade.eligible(run,before))
        (run.path/"studio/candidate.json").unlink()
        write_json(run.path/"image-jobs.json",before)
        self.assertTrue(spatial_upgrade.eligible(run,before))
        site = next(iter(before["direction"]["world"]["places"]))
        bg = next(iter(before["scene_groups"].values()))["background"]
        result = {site:dict(spaces=[space()],sets={bg:dict(decision="replace")},lock="",spatial_review="Đổi")}
        locked=deepcopy(before)
        run.job(locked,tag)["director_lock"]=item["file"]
        self.assertIn(bg,spatial_upgrade.protection(run,locked))
        with patch.object(spatial,"plan",return_value=result),patch.object(location_upgrade,"restage",
                return_value=dict(area="Sảnh",landmarks="Bục",light="Sáng",weather="",edits=[])):
            report = spatial_upgrade.migrate(run,before,Mock(),Mock())
        after=run.plan()
        self.assertEqual(report["changed"],[tag])
        self.assertEqual(run.job(after,tag)["replace_background_of"],item["file"])
        self.assertEqual(run.job_status(after,run.job(after,tag)),"Chờ bối cảnh")
        self.assertEqual(read_json(next((run.path/"versions").glob("pre-v7.7-*/image-jobs.json"))),before)
        self.assertFalse(spatial_upgrade.eligible(run,after))
