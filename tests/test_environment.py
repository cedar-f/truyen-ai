import unittest

from truyen_ai import environment, director, scene_art
from truyen_ai.image_batches import image_dependencies
from truyen_ai.store import StoryError


class Environments(unittest.TestCase):
    def setUp(self):
        self.source = dict(location="Bến cũ", timeline="nay", scene_id="s")
        self.world = dict(forms=[])
        self.units = [dict(beat=f"b{i}", parent="s") for i in range(3)]
        self.day = dict(id="d", area="bờ", landmarks="cầu gỗ", state="", light="sáng", weather="", reset=False)
        self.sets = [self.day, dict(self.day, id="n", light="đêm", state="lan can sập")]
        self.blocks = [dict(until=u["beat"], setting=k, intent="qua cầu", kind="explore", continuity=True)
                       for u, k in zip(self.units, ("d", "n", "d"))]

    def resolve(self):
        return environment.resolve(dict(sets=self.sets, blocks=self.blocks, styles=[]), self.units,
                                   [self.source], self.world, dict(environments=[]))[0]

    def test_changes_survive_the_next_sunrise(self):
        rows = self.resolve()
        self.assertEqual([r["environment"]["state"] for r in rows], ["", "lan can sập", "lan can sập"])
        scenes = [dict(self.source, **r, layout="", axis="", cast=[], shot="") for r in rows]
        for row in scenes:
            row["scene_id"] = row["beat"]
        groups = scene_art.scene_groups(scenes)
        director.configure_groups(groups, scenes)
        self.assertEqual(len(set(g["variant"] for g in groups.values())), 3)
        self.assertEqual(groups["canh-b2"]["previous"], "b1")
        self.assertIn("lan can sập", scene_art.background_prompt(groups["canh-b2"]))
        deps = image_dependencies(dict(scene_groups=groups), [dict(id=u["beat"]) for u in self.units])
        self.assertEqual(deps["b2"], {"b1"})
        self.assertEqual(deps["b1"], {"b0"})
        snap = environment.snapshot(dict(scenes=scenes), {"b0"})
        self.assertEqual(snap["environments"][0]["state"], "")
        self.sets[0]["reset"] = True
        self.assertEqual(self.resolve()[-1]["environment"]["state"], "")

    def test_no_era_leak_or_missing_beats(self):
        row = self.resolve()[0]
        self.assertNotEqual(environment.variant(dict(self.source, **row)),
                            environment.variant(dict(self.source, **row, timeline="xưa")))
        self.blocks.pop()
        with self.assertRaises(StoryError):
            self.resolve()
        self.blocks[0]["setting"] = "missing"
        with self.assertRaises(StoryError):
            self.resolve()

    def test_fresh_establishing_view_and_cross_chapter_memory(self):
        historical = {**self.source, **self.day, "state":"đường ngập"}
        result, _ = environment.resolve(dict(sets=self.sets, blocks=self.blocks, styles=[]), self.units,
                                        [self.source], self.world, dict(environments=[historical]))
        self.assertEqual(result[0]["environment"]["state"], "đường ngập")
        scenes = [dict(self.source, **row, shot="", cast=[], layout="", axis="", motion={"phase": phase})
                  for row, phase in zip(result, ("pause", "build", "peak"))]
        for row in scenes:
            row["scene_id"] = row["beat"]
        groups = scene_art.scene_groups(scenes)
        self.assertTrue(groups["canh-b1"]["time_cut"])
        self.assertNotIn("previous",groups["canh-b1"])
        self.assertEqual(groups["canh-b2"]["previous"], "b1")

