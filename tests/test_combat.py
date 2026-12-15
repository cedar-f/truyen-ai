"""Offline checks for ability evidence, isolation and choreography."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock
from PIL import Image

from truyen_ai import combat, director, environment, image_review, sequence_review, world_bible
from truyen_ai.contracts import validate
from truyen_ai.store import StoryError
import test_director_preview as draft


def profile(form="A", source="b1"):
    return dict(form=form, style="Nhẹ như sương", palette="Xanh", signature="Vệt nước", state="Đang giấu sức",
                limits="Chỉ tác động cục bộ", ceiling=3, skills=[
                    dict(id="mist", name="Sương", source=source, quote="gọi sương", effect="Sương bạc")])


def cue(beat="b1"):
    return dict(beat=beat, kind="power", advantage="Mây", turn="Sương che bờ sông", skills=["mist"],
                vfx=dict(body="Áo bay", energy="Dải sương", motion="Xoáy", impact="Mặt nước lõm",
                         surroundings="Mây đổi hướng", residue="Đọng sương"))


def program(beat="b1"):
    return dict(profiles=[profile(source=beat)], encounters=[
        dict(title="Bờ sông", goal="Vượt sông", outcome="Mây tan", level=3, beats=[cue(beat)])])


class Evidence(unittest.TestCase):
    units = [dict(parent="s1", beat="b1", text="Mây gọi sương", seconds=5),
             dict(parent="s2", beat="b2", text="Gió gọi sương", seconds=6)]
    world = dict(forms=[dict(id="A", identity="Mây", period="Nay"),dict(id="B", identity="Gió", period="Xưa")],
                 scenes=[dict(id="s1", residents=["A"], state="Mây"), dict(id="s2", residents=["B"], state="Gió")])

    def resolve(self, result, records=None, **opts):
        validate(result, combat.SCHEMA, "combat")
        return combat.resolve(result, self.units, self.world, records or {}, dict(combat.DEFAULT, **opts))

    def test_scale_and_scoped_ownership(self):
        profiles, cues = self.resolve(program(), scale="2")
        self.assertEqual(cues["b1"]["level"], 2)
        self.assertEqual(cues["b1"]["skills"][0]["owner"], "Mây")
        self.assertEqual(profiles["A"]["skills"][0]["status"], "script")
        limited = program()
        limited["profiles"][0]["ceiling"] = 1
        self.assertEqual(self.resolve(limited,spectacle="extreme")[1]["b1"]["level"],1)
        for key in ("b2","unknown"):
            result=program()
            result["encounters"][0]["beats"].append(cue(key))
            with self.assertRaises(combat.PlanError):
                self.resolve(result)
        with self.assertRaises(combat.PlanError):
            self.resolve(program(),focus=["s2"])

    def test_no_late_unverified_or_misattributed_power(self):
        for src in ("b2","suggestion","missing","book","other"):
            result=program()
            result["profiles"][0]["skills"][0]["source"]=src
            with self.assertRaises(combat.PlanError):
                self.resolve(result, {"book":dict(text="gọi sương",layer="book"),
                                      "other":dict(text="gọi sương",kind="ability",subject="Gió",layer="author")})
        result=program()
        result["profiles"][0]["skills"][0]["quote"]="sai"
        with self.assertRaises(combat.PlanError):
            self.resolve(result)
        result["profiles"][0]["skills"][0]["source"]="suggestion"
        result["encounters"][0]["beats"][0]["skills"]=[]
        profiles,cues=self.resolve(result)
        self.assertEqual(profiles["A"]["skills"][0]["status"],"suggestion")
        self.assertNotIn("mist",str(cues))

    def test_locked_fact_and_literal_mode(self):
        result=program()
        result["profiles"][0]["skills"][0]["source"]="f1"
        records={"f1":dict(text="Mây gọi sương",subject="Mây",kind="ability",layer="author")}
        self.assertEqual(self.resolve(result, records)[1]["b1"]["skills"][0]["status"],"author")
        with self.assertRaises(combat.PlanError):
            self.resolve(result,records,creativity="faithful")

    def test_residue_never_appears_early_or_crosses_a_time_cut(self):
        from truyen_ai import action_direction
        first = dict(combat=cue(), continuous=True, environment={"area":"Sông"})
        next_beat = dict(continuous=True, environment={"area":"Sông"}, intent="Lặng", direction="Cận",
                         phase="pause", kind="thought", presentation="page")
        rows = [first, dict(first), next_beat]
        combat.carry_residue(rows)
        self.assertNotIn("residue",rows[1])
        self.assertIn("Đọng sương",action_direction.brief({"motion":action_direction.cue(next_beat)}))
        for change in (dict(continuous=False),dict(environment_reset=True),dict(environment={"area":"Khu khác"})):
            current=dict(continuous=True,environment={"area":"Sông"})
            current.update(change)
            combat.carry_residue([first,current])
            self.assertNotIn("residue",current)


class Options(unittest.TestCase):
    def setUp(self):
        self.fx=draft.DirectorPreviewTests()
        self.fx.setUp()
        self.addCleanup(self.fx.doCleanups)
        self.run=self.fx.run

    def test_chapter_only_config_and_author_ability(self):
        revision=self.run.approved()["script_hash"]
        opts=combat.configure(self.run, revision, dict(focus=["s001"],spectacle="epic"))
        self.assertEqual(opts,combat.settings(self.run,revision))
        self.assertEqual(combat.settings(self.run,"new"),combat.DEFAULT)
        for bad in (dict(scale="7"),dict(focus=["unknown"]),dict(mode="nonsense")):
            with self.assertRaises(StoryError):
                combat.configure(self.run,revision,bad)
        with self.assertRaises(StoryError):
            combat.configure(self.run,"old",{})
        world_bible.author_fact(self.run,dict(kind="ability",subject="Mây",detail="gọi sương",start=1))
        world_bible.author_fact(self.run,dict(kind="ability",subject="Mây",detail="bí mật",start=1,reveal=2))
        facts=combat.evidence(self.run,Evidence.world)
        self.assertEqual([r["text"] for r in facts.values()],["gọi sương"])

    def test_no_call_when_disabled_and_only_one_retry_for_bad_plan(self):
        agent=Mock(instructions="")
        units=Evidence.units
        disabled=dict(combat.DEFAULT,mode="off")
        self.assertEqual(combat.plan(self.run,agent,[],Evidence.world,units,disabled),({},units))
        agent.request.assert_not_called()
        def reply(role, *args, check):
            response=program()
            if role=="combat":
                response["profiles"][0]["skills"][0]["source"]="future"
            check(response)
            return response
        agent.request.side_effect=reply
        profiles,rows=combat.plan(self.run,agent,[],Evidence.world,units,combat.DEFAULT)
        self.assertEqual(agent.request.call_count,2)
        self.assertIn("combat",rows[0])
        self.assertNotIn("combat",rows[1])
        agent.request.side_effect=StoryError("network")
        with self.assertRaisesRegex(StoryError,"network"):
            combat.plan(self.run,agent,[],Evidence.world,units,combat.DEFAULT)
        self.assertEqual(agent.request.call_count,3)


class CombatProvider(draft.Provider):
    def turn(self, prompt, options, *, schema=None, emit, **kwargs):
        if schema == combat.SCHEMA:
            result = program("s001-b01")
            result["profiles"][0]["skills"][0]["quote"] = "ngồi bên bờ"
            return {"text":json.dumps(result)}
        if schema == environment.SCRIPT:
            self.env_prompt = prompt
        if schema == director.BOARD:
            self.board_prompt = prompt
        if schema == director.BOARD_REVIEW:
            self.board_check = prompt
            if getattr(self, "omit", False):
                return {"text":json.dumps(dict(corrections=[], assessment="Bỏ hiệu ứng lệch nhịp",
                                                omit_hints=["s001-b01", "outside"]))}
        if schema == image_review.SCORED_REVIEW_SCHEMA:
            self.last_qa = prompt
        if schema == sequence_review.ACTION_REVIEW:
            return {"text":json.dumps(dict(issues=[], scores=dict.fromkeys(sequence_review.WEIGHTS, 8),
                                           weakest="", evidence="", fix=""))}
        if schema == sequence_review.COMBAT_REVIEW:
            self.fight_prompt=prompt
            return {"text":json.dumps(dict(issues=[], scores=dict.fromkeys(sequence_review.COMBAT_WEIGHTS, 8),
                                           weakest="", evidence="", fix=""))}
        return super().turn(prompt,options,schema=schema,emit=emit,**kwargs)


class CombatFlow(unittest.TestCase):
    def test_plan_to_visual_prompt_and_approval(self):
        fx=draft.DirectorPreviewTests()
        fx.setUp()
        self.addCleanup(fx.doCleanups)
        provider=fx.studio.provider=fx.provider=CombatProvider()
        combat.configure(fx.run,fx.original["script_hash"],dict(spectacle="epic",effects="high",focus=["s001"]))
        fx.wait()
        view=fx.assert_preview()
        plan=fx.run.plan()
        self.assertEqual(plan["direction"]["edition"],"7.3")
        self.assertEqual(plan["direction"]["abilities"]["A"]["name"],"Mây")
        self.assertEqual(plan["scenes"][0]["motion"]["kind"],"power")
        self.assertIn("Vệt nước",provider.env_prompt)
        self.assertIn("Vệt nước",provider.board_prompt)
        self.assertIn('"in_frame"',provider.board_check)
        self.assertIn("Mặt nước lõm",provider.board_check)
        self.assertIn("Sương bạc",provider.draws[-1])
        self.assertIn("Mặt nước lõm",provider.draws[-1])
        self.assertIn("Mây đổi hướng",provider.draws[-1])
        self.assertIn("Sương",provider.last_qa)
        self.assertEqual(len(combat.snapshot(plan,{"s001-b01"})),1)
        self.assertFalse(combat.snapshot(plan,set()))
        self.assertEqual(combat.frame_avoid("Không dùng thần thông. Không chữ.",cue()),"Không chữ.")
        self.assertEqual(combat.frame_avoid("Không dùng thần thông.",None),"Không dùng thần thông.")
        self.assertEqual(world_bible.dashboard(fx.run)["abilities"]["A"]["skills"][0]["status"],"script")
        self.assertEqual(view["sequenceReview"]["frames"],1)
        self.assertEqual(view["sequenceReview"]["ratings"][0]["total"],8)
        self.assertIn("Bờ sông",provider.fight_prompt)
        self.assertIn("Đối chiếu chủ thể",provider.last_qa)

    def test_veto_applies_to_drawing_and_reviewer_but_keeps_world_record(self):
        fx = draft.DirectorPreviewTests()
        fx.setUp()
        self.addCleanup(fx.doCleanups)
        provider = fx.provider = fx.studio.provider = CombatProvider()
        provider.omit = True
        fx.wait()
        fx.assert_preview()
        plan = fx.run.plan()
        self.assertEqual(plan["direction"]["checks"][0]["omit_hints"], ["s001-b01"])
        self.assertEqual(plan["scenes"][0]["combat"]["vfx"]["impact"], "Mặt nước lõm")
        self.assertIn("Mặt nước lõm", provider.board_check)
        self.assertNotIn("Mặt nước lõm", provider.draws[-1])
        self.assertIn(plan["scenes"][0]["shot"], provider.draws[-1])
        item = fx.run.job(plan, "s001-b01")
        self.assertEqual(fx.run.image_request(plan, item, for_review=True)["prompt"], provider.draws[-1])

    def test_low_variety_cannot_be_hidden_by_high_total(self):
        rows=[dict(id="cu1",motion=dict(kind="power"),combat=dict(title="Mưa",encounter="cu1"))]
        result=dict(scores=dict.fromkeys(sequence_review.COMBAT_WEIGHTS,10),issues=[],
                    weakest="cu1",evidence="Trùng bố cục",fix="Thay đổi cỡ cảnh")
        result["scores"]["variety"]=4
        checked=sequence_review.assess(result,rows,encounter=True)
        self.assertEqual(checked["rating"]["total"],9.4)
        self.assertEqual(checked["issues"][0]["frame"],"cu1")
        with self.assertRaises(StoryError):
            sequence_review.assess(dict(result,weakest="other"),rows,encounter=True)

    def test_long_encounter_keeps_order_and_cleans_up_review_sheets(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"frame.png"
            Image.new("RGB",(320,180),"blue").save(path)
            run=Mock()
            run.store.asset.return_value=path
            rows=[dict(id=str(i),file=str(path),motion=dict(kind="combat"),
                       combat=dict(encounter="a" if i%2 else "b")) for i in range(25)]
            groups=sequence_review.encounter_groups(rows)
            self.assertEqual(groups,[rows[::2],rows[1::2]])
            with sequence_review.review_images(run,groups[0]) as files:
                self.assertEqual(len(files),4)
                self.assertTrue(all(p.is_file() for p in files))
            self.assertFalse(any(p.exists() for p in files))
            self.assertTrue(path.exists())
