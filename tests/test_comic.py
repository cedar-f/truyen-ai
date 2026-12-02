import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageChops

from truyen_ai.comic import balloon_style, frame_manifest, page_groups
from truyen_ai.scene_art import vary_narration_camera
from truyen_ai.store import character_key


def scene(tag, mode="hien-tai", location="Sân đá", shot="Cận mặt lúc đang nói"):
    return {
        "scene_id": tag, "narrative_mode": mode, "timeline": "ke-chuyen", "location": location, "shot": shot,
        "cast": [{"name": "Ngộ Không", "character_id": character_key("Ngộ Không")}],
        "lines": [{"speaker": "Ngộ Không", "kind": "thoai", "emotion": "tu-nhien", "text": "Ta vẫn ở đây."}],
    }


class ComicTest(unittest.TestCase):
    def test_pages_respect_cut_and_narrative_mode(self):
        scenes = [scene(tag) for tag in ("a", "b", "c", "d")]
        scenes.extend([scene("e", "suy-nghi"), scene("f", location="Cổng đá")])
        jobs = [{"id": item["scene_id"], "kind": "shot", "group": "terrace"} for item in scenes]
        pages = page_groups({"jobs": jobs, "scenes": scenes})
        self.assertEqual([[item["scene_id"] for item in page] for page in pages],
                         [["a", "b"], ["c", "d"], ["e"], ["f"]])

    def test_balloons_distinguish_dialogue_inner_voice_and_emphasis(self):
        present = scene("a")
        line = present["lines"][0]
        self.assertEqual(balloon_style(present, line), "speech")
        self.assertEqual(balloon_style(present, line, "Ngộ Không nói khẽ."), "quiet")
        self.assertEqual(balloon_style(present, {**line, "text": "Ta phi!"}), "loud")
        self.assertIsNone(balloon_style(present, {**line, "kind": "binh"}))
        self.assertIsNone(balloon_style(present, {**line, "kind": "ke"}))
        thought = scene("b", "suy-nghi", shot="Giọng chuyển sang độc thoại nội tâm.")
        self.assertEqual(balloon_style(thought, {**line, "kind": "ke"}), "thought")

    def test_frames_preserve_voice_boundary_and_scene_tail(self):
        item = scene("a")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            source = path / "art.png"
            Image.new("RGB", (640, 360), "#123456").save(source)
            manifest = frame_manifest(path / "frames", [item], item, {"a": source}, (1280, 720),
                                      [(250, 2150, item["lines"][0])], 12, 1000, 24, show_balloons=True)
            tags = manifest.read_text(encoding="ascii").splitlines()
        timings = [round(float(line.split()[1]) * 24) for line in tags if line.startswith("duration ")]
        self.assertEqual(timings, [1, 6, 5])

    def test_balloon_never_reaches_art_and_page_keeps_its_space(self):
        speaking = scene("a", "suy-nghi", shot="Giọng chuyển sang độc thoại nội tâm.")
        listening = scene("b", "suy-nghi")
        line = speaking["lines"][0]
        line["text"] = " ".join(["Ta vẫn nhớ rõ từng gương mặt ở Hoa Quả Sơn."] * 12)
        listening["lines"][0]["kind"] = "ke"
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            sources = {tag: root / f"{tag}.png" for tag in "ab"}
            for tag, color in zip(sources, ("#224466", "#775533")):
                Image.new("RGB", (640, 360), color).save(sources[tag])
            page = [speaking, listening]
            size = (1280, 720)
            frame_manifest(root / "spoken", page, speaking, sources, size, [(0, 35000, line)],
                           40, 1000, 24, show_balloons=True)
            frame_manifest(root / "quiet", page, listening, sources, size,
                           [(0, 35000, listening["lines"][0])], 40, 1000, 24, show_balloons=True)
            with Image.open(root / "spoken" / "base.jpg") as base, Image.open(root / "quiet" / "base.jpg") as quiet:
                paper = Image.new("RGB", size, base.getpixel((0, size[1] - 1)))
                art_bottom = ImageChops.difference(base, paper).getbbox()[3]
                self.assertEqual(ImageChops.difference(quiet, paper).getbbox()[3], art_bottom)
                stills = list((root / "spoken").glob("turn-*.jpg"))
                self.assertGreater(len(stills), 1)
                for still in stills:
                    with Image.open(still) as frame:
                        self.assertGreaterEqual(ImageChops.difference(base, frame).getbbox()[1], art_bottom)

    def test_default_export_uses_full_art_without_balloons(self):
        item = scene("a")
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "art.png"
            Image.new("RGB", (640, 360), "#123456").save(source)
            manifest = frame_manifest(root / "frames", [item], item, {"a": source}, (1280, 720),
                                      [(0, 2150, item["lines"][0])], 12, 1000, 24)
            self.assertFalse(list(manifest.parent.glob("turn-*.jpg")))
            with Image.open(manifest.parent / "base.jpg") as base:
                self.assertEqual(base.getpixel((640, 360)), base.getpixel((640, 719)))

    def test_camera_variations_keep_the_script_direction(self):
        scenes = [scene("a"), scene("b"), scene("c", shot="Đặc tả bàn tay nhặt chiếc nhẫn.")]
        vary_narration_camera(scenes, dict.fromkeys("abc", "terrace"))
        self.assertNotEqual(scenes[0]["camera_cue"], scenes[1]["camera_cue"])
        self.assertEqual(scenes[1]["shot"], "Cận mặt lúc đang nói")
        self.assertNotIn("camera_cue", scenes[2])
