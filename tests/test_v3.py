"""Behavioral checks for v3 features that require no provider credentials."""
import json
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
from PIL import Image

from truyen_ai.prompt_library import image_prompt_file, prompt
from truyen_ai.image_masks import repair_crop, stitch_crop
from truyen_ai.store import Store, StoryError, digest, write_json
from truyen_ai.workflow import ChapterRun


class ImageMaskTests(unittest.TestCase):
    def test_repair_stitch_preserves_original_pixels_outside_the_mask(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "original.png"
            original = Image.new("RGB", (150, 90), "#dfbb70")
            original.save(path)
            crop = repair_crop(path, (200, 200, 600, 600))
            patch_image = BytesIO()
            Image.new("RGB", (88, 67), "#1e4a60").save(patch_image, "PNG")
            with Image.open(BytesIO(stitch_crop(crop, patch_image.getvalue()))) as result:
                self.assertEqual(original.size, result.size)
                self.assertNotEqual(original.getpixel((60, 36)), result.getpixel((60, 36)))
                for y in range(90):
                    for x in range(150):
                        if not (30 <= x < 90 and 18 <= y < 54):
                            self.assertEqual(original.getpixel((x, y)), result.getpixel((x, y)))

class PromptFilesTests(unittest.TestCase):
    def test_export_keeps_local_edits_and_is_scoped_to_script_revision(self):
        with tempfile.TemporaryDirectory() as folder:
            store = Store(Path(folder))
            store.add_story("story", "Truyện", "Manhua")
            store.add_chapter("story", 2, "Chương 2", "Chương 2")
            run = ChapterRun(store, "story", 2)
            script_hash = digest("draft")
            job = run.new_job("s001", "shot", "Cảnh", "Prompt mặc định", [])
            write_json(run.path / "approved.json", {"script_hash": script_hash})
            write_json(run.path / "image-jobs.json", {
                "script_hash": script_hash, "style": "Manhua", "jobs": [job],
            })

            paths = run.export_prompt_files()
            self.assertEqual([image_prompt_file(run.path, script_hash, "s001")], paths)
            paths[0].write_text("Chỉ dẫn đã sửa", encoding="utf-8")
            run.export_prompt_files()

            self.assertEqual("Chỉ dẫn đã sửa", run.image_prompt(run.plan(), job))
            self.assertEqual("Prompt mặc định", run.image_prompt({"script_hash": digest("next")}, job))
            self.assertIn("vai thử", prompt("visual-reference-local", name="vai thử", style=""))


class ContinuityTests(unittest.TestCase):
    def test_approved_narrative_is_available_before_export(self):
        from truyen_ai.store import json_text

        with tempfile.TemporaryDirectory() as folder:
            store = Store(Path(folder))
            store.add_story("story", "Truyện")
            store.add_chapter("story", 1, "Chương 1", "Chương 1")
            store.add_chapter("story", 2, "Chương 2", "Chương 2")
            run = ChapterRun(store, "story", 1)
            run._chunk_source(1600, 4)
            script = {"sections": [{"segment_id": "d001", "scenes": [{
                "title": "Bến", "timeline": "hien-tai", "location": "Bến", "shot": "Mây cầm đèn.",
                "lines": [{"speaker": "Mây", "listener": "", "text": "Tôi đã đến bến."}],
                "cast": [{"name": "Mây", "outfit": "Áo đỏ", "props": "Đèn"}],
            }]}]}
            revision = digest(json_text(script))
            write_json(run.path / "script.json", script)
            write_json(run.path / "review.json", {"script_hash": revision, "sections": [{
                "segment_id": "d001", "issues": [], "events": ["Mây đến bến."],
                "open_threads": [], "revealed": [],
            }]})

            run.approve()
            continuity = store.continuity("story", 2, "Mây")
            self.assertEqual("Áo đỏ", continuity["relevant_states"][0]["outfit"])
            self.assertEqual("Mây đến bến.", continuity["reports"][0]["events"][0]["text"])
            self.assertFalse((run.path / "published.json").is_file())

            write_json(run.path / "script.json", {"sections": []})
            self.assertEqual([], store.continuity("story", 2)["reports"])


class GroupedReadTests(unittest.TestCase):
    def test_grouped_read_publishes_by_segment_and_rejects_missing_ids(self):
        class Reader:
            def __init__(self, invalid):
                self.calls = []
                self.invalid = invalid

            def run(self, role, key, payload, check):
                self.calls.append((role, key))
                rows = [{
                    "segment_id": base["segment_id"],
                    "facts": {"events": [], "speakers": [], "uncertainties": []},
                } for base in payload["segments"]]
                result = {"sections": rows[:-1] if self.invalid else rows}
                check(result)
                return result

        with tempfile.TemporaryDirectory() as folder:
            store = Store(Path(folder))
            store.add_story("story", "Truyện")
            store.add_chapter("story", 1, "Chương 1", "\n\n".join("Mây " * 29 + str(n) for n in range(9)))
            invalid = ChapterRun(store, "story", 1, runner=Reader(True))
            with self.assertRaises(StoryError):
                invalid.read_source(120, grouped=True)
            self.assertFalse((invalid.path / "reading.json").is_file())

            reader = Reader(False)
            run = ChapterRun(store, "story", 1, runner=reader)
            seen = []
            output = run.read_source(120, grouped=True, on_section=lambda part, total: seen.append(part["segment_id"]))
            self.assertEqual([("read-batch", "d001-d008"), ("read-batch", "d009-d009")], reader.calls)
            self.assertEqual([part["segment_id"] for part in output["sections"]], seen)
