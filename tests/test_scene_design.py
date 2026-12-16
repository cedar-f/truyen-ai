"""Context, provenance and frame projection without model calls."""
from copy import deepcopy
import unittest

from truyen_ai import scene_design as sd


class Looks(unittest.TestCase):
    def setUp(self):
        self.scenes = [dict(scene_id=t, cast=[dict(name="Mây", props="", outfit="")]) for t in ("s1", "s2")]
        self.world = dict(forms=[dict(id="a", identity="Mây", wardrobe="Áo vàng, trâm bạc",
                                      body="Tóc đen", period="Nay", forbidden="Áo lam")],
                          scenes=[dict(id=t, residents=["a"]) for t in ("s1", "s2")])
        self.result = dict(scenes=[dict(scene=t, context=ctx, intent="Lễ phục")
                                   for t, ctx in (("s1", "private"), ("s2", "ceremony"))],
                           looks=[dict(form="a", scenes=["s1","s2"], accent="Trâm bạc", wardrobe="",
                                       status="visible", source="approved", reason="Theo mẫu")])
        self.data = dict(settings=dict(mode="original"), profiles=[], memory=[], motifs=[])
        self.design = dict(changes=[])
        self.frame = dict(kind="dialogue", cast=[dict(form="a", name="Mây", outfit="Áo vàng", props="")], negative="")

    def contexts(self):
        return sd.resolve(self.world, self.scenes, self.design, self.result, self.data)

    def bind(self, scene="s2"):
        frame = deepcopy(self.frame)
        sd.bind(frame, dict(occasion=self.contexts()[scene]))
        return frame

    def test_dialogue_distinct_occasions_and_manual_override(self):
        self.assertEqual(self.bind()["kind"], "dialogue")
        self.assertIn("Nghi lễ", sd.cues(self.bind(), {})[0])
        self.assertIn("Sinh hoạt riêng", sd.cues(self.bind("s1"), {})[0])
        self.assertIn("Trâm bạc", sd.cues(self.bind(), {})[-1])
        self.assertFalse(sd.cues(self.bind(), dict(custom_prompt=True)))
        self.frame["cast"] = []
        self.assertFalse(sd.cues(self.bind(), {}))

    def test_era_and_temporal_scope(self):
        self.design["changes"].append(dict(scene="s1", form="a", item="Trâm bạc", status="lost", evidence="Đã mất"))
        self.assertEqual(self.contexts()["s1"]["looks"]["a"]["status"], "unknown")
        self.assertEqual(self.contexts()["s2"]["looks"]["a"]["status"], "absent")
        self.world["forms"].append(dict(self.world["forms"][0], id="b", period="Trước"))
        self.world["scenes"][1]["residents"] = ["b"]
        self.assertEqual(self.contexts()["s2"]["looks"]["b"]["status"], "unknown")

    def test_author_script_crop_and_ambiguity(self):
        self.scenes[-1]["cast"][0].update(outfit="Áo hội", props="Đã tháo trâm bạc")
        self.assertEqual(self.bind()["cast"][0]["outfit"], "Áo hội")
        self.assertEqual(self.bind()["occasion"]["looks"]["a"]["status"], "absent")
        self.data["memory"] = [dict(layer="author", subject="Mây", detail="Trâm bạc ngoài khung")]
        self.assertEqual(self.bind()["occasion"]["looks"]["a"]["source"], "author")
        self.assertEqual(self.bind()["occasion"]["looks"]["a"]["status"], "offscreen")
        self.data["memory"].clear()
        self.frame["cast"][0]["props"] = "Trâm bạc khuất"
        self.assertEqual(self.bind("s1")["occasion"]["looks"]["a"]["status"], "offscreen")
        self.result["looks"] *= 2
        self.assertTrue(self.bind()["occasion"]["looks"]["a"]["warning"])

    def test_no_unsubstantiated_claims_or_cross_story_leak(self):
        for source in ("approved", "script", "author", "book", "unknown"):
            self.result["looks"][0].update(source=source, accent="Vương miện pha lê", wardrobe="Áo mới")
            self.assertNotIn("Vương miện", str(sd.cues(self.bind(), {})))
            self.assertEqual(self.bind()["cast"][0]["outfit"], "Áo vàng")
        self.result["looks"][0].update(source="inferred", accent="Nẹp thêu")
        frame = self.bind()
        self.assertIn("Gợi ý", sd.cues(frame, {})[-1])
        self.assertNotIn("Nẹp thêu", str(sd.cues(dict(frame, omit_hints=True), {})))

    def test_unknown_does_not_force_empty_hands(self):
        for text in ("Chưa rõ", "Vật cầm tay trái chưa rõ.", "vật cầm từng cá thể chưa rõ"):
            self.assertEqual(sd.clean_props(text), "")
        self.assertEqual(sd.clean_props("Đai đỏ, vật cầm chưa rõ."), "Đai đỏ")
        self.assertEqual(sd.clean_props("Trâm ngoài khung, trạng thái chưa rõ."), "Trâm ngoài khung, trạng thái chưa rõ.")
        self.assertEqual(sd.clean_props("Tay trống"), "Tay trống")
        self.scenes[1]["cast"][0]["props"] = "Trâm bạc chưa rõ vị trí"
        self.assertEqual(self.bind()["occasion"]["looks"]["a"]["status"], "unknown")

    def test_accessory_reference_tracks_visibility_for_its_owner(self):
        from truyen_ai import visual_locks
        profiles = {"m": dict(name="Mây", boards={"equipment":"sample.png"}, equipment="Trâm bạc", version=1)}
        frame = self.bind()
        frame.update(shot="Cận gương mặt", design_active=True)
        frame["cast"][0].update(character_id="m")
        self.assertEqual(visual_locks.board_references(frame, profiles)[0]["file"], "sample.png")
        for state in ("absent", "offscreen", "unknown"):
            frame["occasion"]["looks"]["a"]["status"] = state
            self.assertFalse(visual_locks.board_references(frame, profiles))
        frame["occasion"]["looks"]["a"].update(status="visible",source="inferred")
        self.assertFalse(visual_locks.board_references(frame, profiles))
        frame["equipment_boards"] = [visual_locks.prop_board_id("m", "equipment")]
        self.assertEqual(visual_locks.board_references(frame, profiles)[0]["file"], "sample.png")
