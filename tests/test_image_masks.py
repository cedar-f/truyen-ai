"""Regression tests for the edge between a generated patch and its source."""
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from PIL import Image

from truyen_ai.image_masks import repair_crop, stitch_crop


class RepairEdgesTest(TestCase):
    def test_full_width_strip_starts_softly_and_reaches_both_edges(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "source.png"
            Image.new("RGB", (880, 600), "black").save(path)
            crop = repair_crop(path, [0, 750, 1000, 1000])
            patch = BytesIO()
            Image.new("RGB", crop[1].size, "white").save(patch, "PNG")
            with Image.open(BytesIO(stitch_crop(crop, patch.getvalue()))) as result:
                for x in [0, 320, 879]:
                    band = [result.getpixel((x, y))[0] for y in range(449, 501)]
                    self.assertEqual(0, band[0])
                    self.assertLess(band[1], 20)
                    self.assertEqual(255, band[-1])
                    self.assertEqual(sorted(band), band)

    def test_small_edits_remain_visible_only_inside_the_mask(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "source.png"
            Image.new("RGBA", (100, 100), (0, 0, 0, 100)).save(path)
            crop = repair_crop(path, [490, 490, 510, 510])
            patch = BytesIO()
            Image.new("RGB", crop[1].size, "white").save(patch, "PNG")
            with Image.open(BytesIO(stitch_crop(crop, patch.getvalue()))) as result:
                self.assertEqual((0, 0, 0, 100), result.getpixel((48, 49)))
                self.assertGreater(result.getpixel((49, 49))[0], 180)
                self.assertEqual(100, result.getpixel((49, 49))[3])
