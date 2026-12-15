import tempfile
import unittest
import wave
from pathlib import Path

from PIL import Image

from truyen_ai.media import RATE, export_vbee, ffmpeg, import_audio, import_vbee, load_audio, render, synthesize
from truyen_ai.store import Store, StoryError, read_json, write_json
from truyen_ai.voices import VBEE_ORIGIN
from truyen_ai.workflow import ChapterRun, split_source


class LocalAgentFixture:
    def run(self, role, unit, payload, check=None):
        if role == "read":
            return {"events": [], "speakers": [], "uncertainties": []}
        if role == "write":
            return {"scenes": [{
                "title": "Mở đầu", "timeline": "hien-tai", "location": "Bến sông",
                "shot": "Mây nhìn ra bến sông", "cast": [{"name": "Mây", "outfit": "", "props": ""}],
                "lines": [{"speaker": "Mây", "listener": "Lời kể", "text": "Tôi chờ bên bờ."}],
            }]}
        if role == "review":
            return {"issues": [], "events": ["Mây chờ thuyền."], "open_threads": ["Thuyền chưa sang."],
                    "revealed": ["Biết nơi Mây chờ."]}
        if role == "art":
            return {"shots": [{"scene_id": s["scene_id"], "prompt": s["shot"]} for s in payload["scenes"]],
                    "references": [{"character_id": c["character_id"], "prompt": c["name"]}
                                   for c in payload["new_characters"]]}
        if role == "scene-art":
            return {"openings": [{"shot": s["id"], "variant": "", "layout": "Một cây liễu bên cầu gỗ.",
                                  "staging": "Mây nhìn xuống mặt sông."}
                                 for s in payload["scenes"][:1] if payload["starts_new_location_block"]]}
        raise AssertionError(role)


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.store = Store(self.root, self.root / "data")
        self.store.add_story("ben-song", "Bến sông")
        self.store.add_chapter("ben-song", 1, "Chờ thuyền", "Mây chờ bên bờ.")
        self.run1 = self.chapter("ben-song", 1)
        self.image1 = self.root / "test.png"
        Image.new("RGB", (120, 90), "#246557").save(self.image1)
        self.voice = self.root / "test.wav"
        with wave.open(str(self.voice), "wb") as stream:
            stream.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
            stream.writeframes(b"\0" * (RATE // 2))

    def chapter(self, story, number):
        return ChapterRun(self.store, story, number, runner=LocalAgentFixture())

    def test_chunking_preserves_vietnamese_text(self):
        text = "Tiếng bước chân vang nhẹ. " * 35 + "\n\n" + "Đ ngắn khác."
        chunks = split_source(text, 132)
        self.assertGreater(len(chunks), 1)
        self.assertTrue(all(0 < len(value) <= 132 for value in chunks))
        self.assertEqual("".join(text.split()), "".join("".join(chunks).split()))

    def test_series_terms_apply_before_preview_and_save_without_changing_the_source(self):
        from truyen_ai.visual_prompts import save_language_profile
        folder = self.store.story_dir("ben-song")
        save_language_profile(folder, {"script_terms_vi": {"bên bờ": "bên bến cũ", "bờ": "bến"}})
        self.run1.read_source()
        previews = []
        script = self.run1.write_script(on_section=lambda part, total: previews.append(part["scenes"][0]["lines"][0]["text"]))
        self.assertEqual(previews, ["Tôi chờ bên bến cũ."])
        scene = script["sections"][0]["scenes"][0]
        scene.update(title="BÊN   BỜ", shot="Nhìn về bờ.", timeline="bờ")
        scene["lines"][0].update(text="Bên bờ!", tts_text_vi="Bên bờ.")
        save_language_profile(folder, {"pronunciation_vi": {}})
        self.assertTrue(self.run1.save_script(script))
        saved = self.run1.script()["sections"][0]["scenes"][0]
        self.assertEqual(saved["title"], "bên bến cũ")
        self.assertEqual(saved["shot"], "Nhìn về bến.")
        self.assertEqual(saved["timeline"], "bờ")
        self.assertEqual(saved["lines"][0]["text"], "bên bến cũ!")
        self.assertEqual(saved["lines"][0]["tts_text_vi"], "bên bến cũ.")
        self.assertFalse(self.run1.save_script(script))
        self.assertEqual(self.run1.source().strip(), "Mây chờ bên bờ.")

    def test_series_terms_boundaries_and_isolation(self):
        from truyen_ai.visual_prompts import ScriptTerms, save_language_profile
        import unicodedata
        name = "Hỏa Nhãn Kim Tinh"
        folder = self.store.story_dir("ben-song")
        save_language_profile(folder, {"script_terms_vi": {"mắt lửa": name, "đôi mắt lửa": name}})
        self.store.add_chapter("ben-song", 2, "Hẹn", "Đôi mắt lửa.")
        terms = self.chapter("ben-song", 2).script_terms()
        self.assertEqual(terms(unicodedata.normalize("NFD", "Đôi MẮT lửa, mắt\nlửa.")), f"{name}, {name}.")
        self.assertEqual(terms("mắt lửaX, xMắt lửa"), "mắt lửaX, xMắt lửa")
        self.assertEqual(ScriptTerms({})("Đôi mắt lửa"), "Đôi mắt lửa")
        with self.assertRaises(StoryError):
            save_language_profile(folder, {"script_terms_vi": {"đèn": "đèn đỏ"}})
        self.assertEqual(self.run1.script_terms()("mắt lửa"), name)

    def test_changed_script_requires_fresh_review(self):
        self.run1.draft()
        path = self.run1.path / "script.json"
        changed = read_json(path)
        changed["sections"][0]["scenes"][0]["lines"][0]["text"] = "Tôi bước đến bờ."
        write_json(path, changed)
        with self.assertRaisesRegex(StoryError, "kiểm định lại"):
            self.run1.approve()
        self.run1.review()
        self.run1.approve()
        self.assertEqual(self.run1.scenes(self.run1.approved())[0]["lines"][0]["text"], "Tôi bước đến bờ.")

    def test_review_has_the_script_context_at_section_boundaries(self):
        self.store.add_chapter("ben-song", 2, "Trở về", "Mây nhớ chuyến trước. " * 4 + "\n\n" + "Mây tỉnh lại bên bờ. " * 4)
        run = self.chapter("ben-song", 2)
        run.draft(limit=120)
        script = run.script()
        first, second = (part["scenes"][0] for part in script["sections"])
        first.update(narrative_mode="hoi-tuong", shot="Mây nhớ lại chuyến đò trước.")
        second.update(narrative_mode="hien-tai", shot="Cắt từ hồi tưởng về Mây bên bờ.")
        run.save_script(script)
        received = {}

        class TransitionReview(LocalAgentFixture):
            def run(self, role, unit, payload, check=None):
                received[unit] = payload
                result = super().run(role, unit, payload, check)
                if unit == "d001" and "Cắt từ hồi tưởng" not in (payload.get("next_scene") or {}).get("shot", ""):
                    result["issues"].append({"scene": 1, "impact": 5, "severity": "warning", "message": "Thiếu điểm cắt."})
                return result

        run.runner = TransitionReview()
        report = run.review()
        self.assertEqual([], report["sections"][0]["issues"])
        self.assertEqual([first], received["d001"]["scenes"])
        self.assertEqual([second], received["d002"]["scenes"])
        self.assertEqual(("d002", "hien-tai"), (received["d001"]["next_scene"]["segment_id"],
                                                received["d001"]["next_scene"]["narrative_mode"]))
        self.assertEqual("hoi-tuong", received["d002"]["previous_scene"]["narrative_mode"])

    def test_import_render_and_reuse_only_within_story(self):
        self.run1.draft()
        file = self.run1.path / "script.json"
        present = read_json(file)
        present["sections"][0]["scenes"][0]["cast"][0]["outfit"] = "Áo màu chàm"
        write_json(file, present)
        self.run1.review()
        self.run1.approve()
        plan = self.run1.prepare()
        ref = next(j for j in plan["jobs"] if j["kind"] == "reference")
        background, = plan["background_jobs"].values()
        self.assertIn("cây liễu", background["prompt"])
        with self.assertRaisesRegex(StoryError, "Duyệt mẫu nhân vật"):
            self.run1.import_image("s001", self.image1, "fixture")
        for tag in (ref["id"], background["id"], "s001"):
            self.run1.import_image(tag, self.image1, "fixture")
            self.run1.approve_image(tag)
        bundle = self.run1.export_job("s001")
        request = read_json(bundle / "job.json")
        self.assertEqual(request["job_id"], "s001")
        self.assertEqual(request["references"][0]["version"], 1)
        self.assertTrue((bundle / request["references"][0]["file"]).is_file())
        import_audio(self.run1, "s001-l01", self.voice)
        output = render(self.run1, log=lambda _: None)
        self.assertTrue(self.store.asset(output["video"]).stat().st_size > 0)
        self.assertIn("Tôi chờ bên bờ.", self.store.asset(output["subtitles"]).read_text(encoding="utf-8"))
        self.assertEqual("Đã xuất video", self.run1.status())

        self.store.add_chapter("ben-song", 2, "Qua sông", "Mây thấy thuyền.")
        second = self.chapter("ben-song", 2)
        second.draft()
        second.approve()
        following = second.prepare()
        self.assertEqual([j["kind"] for j in following["jobs"]], ["shot"])
        self.assertEqual(request["references"][1]["file"],
                         Path(following["background_jobs"][background["id"]]["file"]).name)
        self.assertTrue(following["background_jobs"][background["id"]]["approved"])
        self.assertEqual(following["scenes"][0]["cast"][0]["outfit"], "Áo màu chàm")
        self.assertEqual(self.store.continuity("ben-song", 2, "Mây")["reports"][0]["chapter"], 1)

        self.store.add_story("mua-he", "Mùa hè")
        self.store.add_chapter("mua-he", 1, "Đầu truyện", "Mây chờ ở đây.")
        another = self.chapter("mua-he", 1)
        another.draft()
        another.approve()
        other_plan = another.prepare()
        self.assertIn("reference", [j["kind"] for j in other_plan["jobs"]])
        self.assertFalse(other_plan["background_jobs"][background["id"]]["approved"])

    def test_vbee_bundle_rejects_audio_after_script_changes(self):
        self.run1.draft()
        self.run1.approve()
        folder = export_vbee(self.run1)
        self.assertEqual((folder / "s001-l01.txt").read_text(encoding="utf-8").strip(), "Tôi chờ bên bờ.")
        (folder / "s001-l01.wav").write_bytes(self.voice.read_bytes())
        self.assertEqual(import_vbee(self.run1, folder), 1)
        self.assertEqual(load_audio(self.run1)["s001-l01"]["origin"], VBEE_ORIGIN)
        self.assertEqual(synthesize(self.run1), 0)

        path = self.run1.path / "script.json"
        changed = read_json(path)
        changed["sections"][0]["scenes"][0]["lines"][0]["text"] = "Tôi đi qua bờ."
        write_json(path, changed)
        self.run1.review()
        self.run1.approve()
        with self.assertRaisesRegex(StoryError, "xuất bộ tệp mới"):
            import_vbee(self.run1, folder)

    def test_scene_labels_can_be_hidden_selectively_or_together(self):
        self.run1.draft()
        path = self.run1.path / "script.json"
        edited = read_json(path)
        scenes = edited["sections"][0]["scenes"]
        scenes[0]["narrative_mode"] = "hien-tai"
        scenes.extend({**scenes[0], "narrative_mode": mode} for mode in ("hoi-tuong", "suy-nghi"))
        write_json(path, edited)
        self.run1.review()
        self.run1.approve()
        plan = self.run1.prepare(local_prompts=True)
        self.assertIn("Hồi tưởng", self.run1.job(plan, "s002")["prompt"])
        for job in self.run1.image_jobs(plan):
            self.run1.import_image(job["id"], self.image1, "fixture")
            self.run1.approve_image(job["id"])
        for job in ("s001", "s002", "s003"):
            import_audio(self.run1, f"{job}-l01", self.voice)
        labeled = render(self.run1, log=lambda _: None)
        without_thought = render(self.run1, log=lambda _: None, hide_thought_labels=True)
        without_labels = render(self.run1, log=lambda _: None, hide_scene_labels=True)
        variants = (labeled, without_thought, without_labels)
        self.assertEqual(len({item["video"] for item in variants}), 3)
        self.assertEqual(len({item["audio_hash"] for item in variants}), 1)

        frame = self.root / "rendered.png"
        for result, expected in (
            (labeled, (True, True, True)),
            (without_thought, (True, True, False)),
            (without_labels, (False, False, False)),
        ):
            for second, has_label in enumerate(expected):
                ffmpeg("-ss", second, "-i", self.store.asset(result["video"]), "-frames:v", "1", frame)
                with Image.open(frame) as image:
                    # Read the label outline where the source image has dark padding.
                    red, _, _ = image.getpixel((86, 25))
                self.assertEqual(red > 100, has_label)
