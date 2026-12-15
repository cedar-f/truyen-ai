"""Offline checks for ability evidence, isolation and choreography."""
from copy import deepcopy
import unittest
from unittest.mock import Mock

from truyen_ai import combat, world_bible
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

