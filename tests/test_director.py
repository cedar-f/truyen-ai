import unittest

from truyen_ai.director import portions, validate_frames
from truyen_ai.store import StoryError


class DirectorTest(unittest.TestCase):
    def test_breaks_preserve_all_words_and_audio(self):
        for n in range(1, 126):
            line = " ".join(str(i) + ("," if i % 5 == 0 else "") for i in range(n))
            for seconds in (2, 9, 34, 80, 500):
                parts = list(portions(line, seconds))
                self.assertEqual(" ".join(s for s, _, _ in parts), line)
                self.assertEqual(parts[0][1], 0)
                self.assertEqual(parts[-1][2], 1)
                self.assertEqual([p[2] for p in parts[:-1]], [p[1] for p in parts[1:]])
                self.assertTrue(all(a < b for _, a, b in parts))

    def test_resident_must_be_accounted_for(self):
        world = dict(forms=[dict(id="A"), dict(id="B")], scenes=[dict(id="s", residents=["A", "B"])])
        units = [dict(beat="b", parent="s")]
        frame = dict(id="b", visible=[dict(form="A")], offscreen=[], action="walk", camera="wide", change="enter")
        for bad in ([], ["A","B"], ["X","B"]):
            with self.assertRaises(StoryError):
                validate_frames([dict(frame, offscreen=bad)], units, world)
        validate_frames([dict(frame, offscreen=["B"])], units, world)
        with self.assertRaises(StoryError):
            validate_frames([], units, world)
