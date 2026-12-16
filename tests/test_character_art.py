from copy import deepcopy
from unittest import TestCase
from unittest.mock import Mock

from truyen_ai import character_art as art, character_upgrade as upgrade
from truyen_ai import prompt_compiler, scene_design, visual_locks
from truyen_ai.store import StoryError


def part(name, area="head", state="required", origin="approved"):
    return dict(name=name, visual="màu ngọc", area=area, state=state,
                source=origin, origin=origin, confidence="Theo mẫu")


class CharacterDirection(TestCase):
    def setUp(self):
        self.look = dict(outfit="Áo dài xanh", role="Sứ giả", reason="Vào triều", conflicts=[],
                         parts=[part("Trâm bạc"), part("Đai lưng","waist"), part("Khuyên tai")])
        self.setting = dict(character_art={"a":self.look})
        self.scene = dict(scene_id="s1-b01", timeline="nay", camera="Cận mặt", shot="Cận mặt",
                          cast=[dict(form="a",name="Mây",props="",character_id="m",blocking="nhìn thẳng")])

    def test_crop_is_local_and_does_not_change_the_sheet(self):
        art.bind(self.scene,self.setting)
        pos = "\n".join(scene_design.cues(self.scene,{}))
        self.assertIn("Trâm bạc",pos)
        self.assertIn("Khuyên tai",pos)
        self.assertNotIn("Đai lưng",pos)
        self.assertIn("Đai lưng",art.cues(self.scene,{},negative=True)[0])
        self.assertEqual(self.look["parts"][1]["state"],"required")
        self.assertEqual(art.cues(self.scene,dict(custom_prompt=True)),[])

    def test_transfer_persists_only_in_same_period(self):
        actor = self.scene["cast"][0]
        actor["props"] = "Đã trao trâm bạc"
        memory = {}
        art.bind(self.scene,self.setting,memory)
        actor["props"] = ""
        art.bind(self.scene,self.setting,memory)
        self.assertEqual(self.scene["character_art"]["a"]["parts"][0]["state"],"transferred")
        self.scene["timeline"] = "xưa"
        art.bind(self.scene,self.setting,memory)
        self.assertEqual(self.scene["character_art"]["a"]["parts"][0]["state"],"required")

    def test_author_and_occlusion(self):
        self.look["parts"][0]["origin"]="author"
        self.scene["cast"][0]["props"]="Đã mất trâm bạc, khuyên tai bị che"
        art.bind(self.scene,self.setting)
        parts = self.scene["character_art"]["a"]["parts"]
        self.assertEqual([p["state"] for p in parts],["required","offscreen","occluded"])

    def test_foreign_and_duplicate_source(self):
        block = [dict(form="a",scenes=["s1"],sources=dict(approved={},s1={}))]
        look = dict(self.look, scenes=["s1"],change="")
        rows = [dict(form="a",looks=[look])]
        art.validate_sheets(rows,block)
        for source in ("s2","book","author"):
            look["parts"][0]["source"]=source
            with self.assertRaises(StoryError):
                art.validate_sheets(rows,block)
        look["parts"][0]["source"]="approved"
        with self.assertRaises(StoryError):
            art.validate_sheets(rows+rows,block)
        look["scenes"]=[]
        with self.assertRaises(StoryError):
            art.validate_sheets(rows,block)

    def test_same_board_can_contain_two_details(self):
        self.scene.update(design_active=True)
        self.scene["cast"][0].update(props="Khuyên tai ngoài khung")
        profiles = {"m":dict(name="Mây",equipment="Trâm bạc",boards=dict(equipment="a.png"),version=1)}
        art.bind(self.scene,self.setting)
        self.assertEqual(visual_locks.board_references(self.scene,profiles)[0]["file"],"a.png")
        self.scene["equipment_boards"]=[]
        self.assertFalse(visual_locks.board_references(self.scene,profiles))

    def test_compiler_rejects_missing_exclusion_mixed_roles_or_repeated_parts(self):
        art.bind(self.scene,self.setting)
        job = dict(prompt="Cận mặt")
        frame = prompt_compiler.compile_frame(self.scene,job,job["prompt"])
        self.assertTrue(frame.exclusions)
        pos = "Chỉ dẫn hình ảnh\nCận mặt\nMây · Áo dài xanh\n"+"\n".join(art.cues(self.scene,job))
        def check(negative):
            return frame.check(self.scene,job,"Cận mặt",pos,negative,"","","",{},style="",design=[])
        self.assertTrue(check(""))
        self.assertFalse(check(frame.negative("")))
        self.scene["cast"][0]["name"] = "Người khác"
        with self.assertRaises(StoryError):
            art.cues(self.scene,job)
        self.scene["cast"][0]["name"] = "Mây"
        self.scene["character_art"]["a"]["parts"].append(part("Trâm bạc",state="lost"))
        with self.assertRaises(StoryError):
            art.cues(self.scene,job)

    def test_audit_does_not_promote_suggestions_to_facts(self):
        model = dict(body="Tóc nâu",wardrobe="Áo dài",identity="Mây",forbidden="",period="hiện tại")
        row = dict(form="a", scenes=["s1"], sources=dict(approved=dict(model=model,design={}),
                   book={},art="",s1=dict(actor={},lines="")))
        look = dict(self.look,scenes=["s1"],change="",
                    parts=[part("Khăn",origin="book"),part("Dây",state="lost",origin="art")])
        sheet = art.resolve(row,dict(looks=[look]),"Đã đối chiếu")
        self.assertEqual([x["state"] for x in sheet["looks"]["s1"]["parts"]],["default","unknown"])

    def test_review_requires_all_ids_evidence_and_right_owner(self):
        frames = {"f1":dict(roles={"a":self.look})}
        row = dict(id="f1",decision="replace",form="a",detail="Trâm bạc",evidence="thiếu",fix="bổ sung")
        upgrade.validate_review(dict(frames=[row]),frames)
        for bad in ([], [row,row], [dict(row,evidence="")], [dict(row,form="b")], [dict(row,detail="khác")]):
            with self.assertRaises(StoryError):
                upgrade.validate_review(dict(frames=bad),frames)

    def test_one_lock_overrides_book_suggestion_on_adjacent_shot(self):
        views, checks = {}, {}
        self.look["parts"][0].update(source="book",origin="book",state="default")
        for tag in ("A","B"):
            views[tag] = {"a":deepcopy(self.look)}
            checks[tag] = dict(id=tag,form="a",detail="Trâm bạc",decision="replace")
        plan = dict(scenes=[dict(self.scene,scene_id=k) for k in checks])
        run = Mock()
        run.job.return_value = {}
        agent = Mock()
        upgrade.reconcile(run,plan,agent,views,checks,{"A"})
        self.assertIn("held",checks["B"])
        agent.request.assert_not_called()
