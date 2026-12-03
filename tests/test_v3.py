"""Behavioral checks for v3 features that require no provider credentials."""
import json
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import Mock, patch
from PIL import Image

from truyen_ai import scene_art, visual_prompts
from truyen_ai.prompt_library import image_prompt_file, prompt
from truyen_ai.image_masks import repair_crop, stitch_crop
from truyen_ai.providers.comfy import BatchTuner, Comfy, Frame, graph_for, qwen_graph
from truyen_ai.providers.gpu_profiles import QWEN
from truyen_ai.providers.vast import VastAPI, VastError, VastLimits, ranked_offers, release, utc_now
from truyen_ai.providers.worker import gpu_sample
from truyen_ai.store import Store, StoryError, digest, write_json
from truyen_ai.workflow import ChapterRun


class VastTests(unittest.TestCase):
    def test_destroy_reconciles_only_the_labeled_instance(self):
        class API:
            active = [{"id": 2, "label": "another-project"}, {"id": 7, "label": "truyen-ai-v3-abc"}]

            def instances(self):
                return self.active[:]

            def destroy(self, instance):
                self.active = [row for row in self.active if row["id"] != instance]

        api = API()
        row = {"label": "truyen-ai-v3-abc", "requestedAt": utc_now()}
        with patch("truyen_ai.providers.vast.time.sleep"):
            release(api, row)

        self.assertEqual("destroyed", row["state"])
        self.assertEqual(7, row["instanceId"])
        self.assertEqual([{"id": 2, "label": "another-project"}], api.instances())

    def test_provider_outage_does_not_report_a_clean_lease(self):
        class API:
            def instances(self):
                raise VastError("network")

        row = {"label": "truyen-ai-v3-abc", "requestedAt": utc_now()}
        with patch("truyen_ai.providers.vast.time.sleep"), self.assertRaises(VastError):
            release(API(), row)
        self.assertEqual("cleanup-pending", row["state"])

    def test_ambiguous_creation_stays_pending_until_instance_is_visible(self):
        class API:
            live = []

            def instances(self):
                return self.live[:]

            def destroy(self, instance):
                self.live = [row for row in self.live if row["id"] != instance]

        row = {"label": "truyen-ai-v3-abc", "requestedAt": "2020-01-01T00:00:00+00:00", "creationUncertain": True}
        api = API()
        with patch("truyen_ai.providers.vast.time.sleep"):
            with self.assertRaises(VastError):
                release(api, row)
            self.assertEqual("cleanup-pending", row["state"])
            api.live.append({"label": row["label"], "id": 37})
            release(api, row)
        self.assertEqual("destroyed", row["state"])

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

    def test_tuner_measures_baseline_and_backs_off(self):
        tuner = BatchTuner(4)
        frames = [Frame(str(index), "prompt", [], 1280, 720) for index in range(5)]
        self.assertEqual(1, tuner.capacity(frames, 4000))
        tuner.success(1, 14, 4)  # First batch includes loading the model.
        self.assertEqual(1, tuner.capacity(frames, 4000))
        tuner.success(1, 6, 4)
        self.assertEqual(1, tuner.capacity(frames, 800))
        self.assertEqual(2, tuner.capacity(frames, 4000))
        tuner.success(2, 8, 4)
        self.assertEqual(3, tuner.capacity(frames, 4000))
        tuner.failure(3)
        self.assertEqual(1, tuner.capacity(frames, 4000))

    def test_batch_graph_uses_distinct_prompts_and_reuses_shared_vae_reference(self):
        frames = [Frame(tag, text, [], 1280, 720) for tag, text in (("s001", "first"), ("s002", "second"))]
        graph = graph_for(frames, [["approved.png"], ["approved.png"]], 9, "studio/test")
        nodes = list(graph.values())
        self.assertEqual(
            ["first", "second"],
            [node["inputs"]["text"] for node in nodes if node["class_type"] == "CLIPTextEncode"],
        )
        self.assertEqual(1, sum(node["class_type"] == "LoadImage" for node in nodes))
        latent = next(node for node in nodes if node["class_type"] == "EmptyFlux2LatentImage")
        self.assertEqual(2, latent["inputs"]["batch_size"])
        self.assertTrue(any(node["class_type"] == "StudioFluxBatchConditioning" for node in nodes))

    def test_incompatible_pair_does_not_disable_other_batches(self):
        class SimulatedComfy(Comfy):
            def __init__(self):
                self.tries = []

            def usage(self):
                return {"vramFreeMiB": 10000}

            def render(self, frames):
                tags = [frame.tag for frame in frames]
                self.tries.append(tags)
                if tags == ["s2", "s3"]:
                    raise VastError("STUDIO_BATCH_SHAPE: two incompatible lengths")
                return [b"png"] * len(tags), {"seconds": 2.0}

        client = SimulatedComfy()
        queue = [Frame(f"s{index}", f"Prompt {index}", [], 1280, 720) for index in range(6)]
        sizes = []
        output = list(client.batches(queue, 4, lambda frames, info, count: sizes.append(count)))
        self.assertEqual([f"s{index}" for index in range(6)], [frame.tag for frame, _ in output])
        self.assertIn(["s2", "s3"], client.tries)
        self.assertIn(["s3", "s4"], client.tries)
        self.assertEqual([1, 1, 2, 1, 2, 1], sizes)

    def test_driver_samples_skip_unavailable_fields(self):
        sample = gpu_sample("72, 12500, 24124")
        self.assertEqual(72, sample["gpuPct"])
        self.assertEqual(12500, sample["vramUsedMiB"])
        self.assertEqual(24124, sample["vramTotalMiB"])
        self.assertIsNone(gpu_sample("N/A, 12500, 24124"))
        self.assertIsNone(gpu_sample("84, 25000, 24124"))

    def test_invalid_rental_limits(self):
        for options in ({"vastRate": "nan"}, {"vastMinutes": "99"}, {"vastBatch": "9"}):
            with self.assertRaisesRegex(StoryError, "Vast.ai"):
                VastLimits.from_settings(options)

    def test_vast_revalidates_exact_offer_within_budget_and_model_resources(self):
        client = VastAPI("fixture")
        base = {"gpu_name": "RTX A6000", "gpu_ram": 49140, "cpu_ram": 64000, "inet_down": 900,
                "inet_down_cost": .002, "inet_up_cost": .003}
        offers = [{**base, "id": 4, "dph_total": .59}, {**base, "id": 5, "dph_total": .61},
                  {**base, "id": 6, "dph_total": .45}]
        client.request = lambda *_, **__: {"offers": offers}
        with patch.dict("os.environ", {"TRUYEN_AI_VAST_GPU": ""}):
            options = {"vastRate": ".60", "vastMinRate": ".50", "vastModel": QWEN.id}
            for pin, ids in (("4", [4]), ("5", []), ("6", []), ("999", [])):
                limits = VastLimits.from_settings({**options, "vastOffer": pin})
                self.assertEqual(ids, [row["id"] for _, row in ranked_offers(client, limits)])

    def test_qwen_uses_empty_latent_for_new_frame_and_first_reference_for_edit(self):
        for edit, latent in ((False, "EmptySD3LatentImage"), (True, "VAEEncode")):
            graph = qwen_graph(Frame("s001", "A quiet temple", [], 1792, 1008, edit), ["layout.png", "model.png"], 8, "test")
            sample = next(node["inputs"] for node in graph.values() if node["class_type"] == "KSampler")
            self.assertEqual(40, sample["steps"])
            self.assertEqual(latent, graph[sample["latent_image"][0]]["class_type"])
            encoder = next(node for node in graph.values() if node["class_type"] == "TextEncodeQwenImageEditPlus")
            self.assertIn("image2", encoder["inputs"])


class PromptFilesTests(unittest.TestCase):
    def test_mixed_language_storyboard_survives_and_retries_only_invalid_execution_prompts(self):
        with tempfile.TemporaryDirectory() as folder:
            store = Store(Path(folder))
            store.add_story("story", "Truyện", "Manhua")
            store.add_chapter("story", 1, "Chương 1", "Một ngôi đền trên núi.")
            run = ChapterRun(store, "story", 1)
            script_hash = digest("approved script")
            shot = run.new_job("s001", "shot", "Cảnh", "Máy quay nhìn từ bậc thềm.", [])
            reference = run.new_job("ref-one", "reference", "Mẫu", "Mẫu có gương mặt kiên định.", [])
            group = {"id": "canh-s001", "location": "Đại Lôi Âm Tự", "variant": "", "layout": "Hai hàng cột đá.",
                     "staging": "Giữ trục hành lang.", "layout_en": "An empty Đại Lôi Âm Tự with two rows of stone columns."}
            plan = {"script_hash": script_hash, "style": "Manhua", "jobs": [shot, reference], "background_jobs": {},
                    "scene_groups": {group["id"]: group}}
            direction = {"camera": "Wide view", "pose_action": "Place the entrance on the left.", "expression": "",
                         "lighting_mood": "Cool light", "in_image_text": "Đại Lôi Âm Tự", "render_tier": "B"}

            scene_art.bind_background(run, plan, group, {})
            background = plan["background_jobs"][group["background"]]
            self.assertNotIn("prompt_exec", background)
            self.assertIn("Hai hàng cột đá", background["prompt"])
            visual_prompts.remember_native(run, plan, shot, direction, {})
            bad = {**direction, "pose_action": group["layout_en"]}
            visual_prompts.remember_native(run, plan, reference, bad, {})
            self.assertNotIn("prompt_exec", reference)
            write_json(run.path / "approved.json", {"script_hash": script_hash})
            write_json(run.path / "image-jobs.json", plan)

            job = Mock()
            batches = []

            def translate(provider, request, options, **kwargs):
                ids = [row["id"] for row in json.loads(request.split("Vietnamese inputs\n", 1)[1])]
                batches.append(ids)
                if len(batches) == 2:
                    self.assertIn("pose_action", request.split("Vietnamese inputs\n", 1)[0])
                return {"text": json.dumps({"items": [{"id": tag, "exec_en": bad if tag == reference["id"] else direction}
                                                     for tag in ids]})}

            job.codex_turn.side_effect = translate
            items = [shot, background, reference]
            with self.assertRaisesRegex(StoryError, "ref-one.*pose_action"):
                visual_prompts.compile_pending(run, None, job, {}, items, {}, 30)
            self.assertEqual([[background["id"], reference["id"]], [reference["id"]]], batches)
            fresh = run.plan()
            self.assertEqual(direction, run.job(fresh, background["id"])["prompt_exec"]["exec_en"])
            self.assertEqual(direction, run.job(fresh, shot["id"])["prompt_exec"]["exec_en"])
            self.assertNotIn("prompt_exec", run.job(fresh, reference["id"]))
            job.codex_turn.reset_mock()
            job.codex_turn.side_effect = None
            job.codex_turn.return_value = {"text": json.dumps({"items": [{"id": reference["id"], "exec_en": direction}]})}
            visual_prompts.compile_pending(run, None, job, {}, run.image_jobs(fresh), {}, 30)
            job.codex_turn.assert_called_once()
            self.assertEqual(direction, run.job(run.plan(), reference["id"])["prompt_exec"]["exec_en"])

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
