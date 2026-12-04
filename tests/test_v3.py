"""Behavioral checks for v3 features that require no provider credentials."""
import json
import tempfile
import unittest
from contextlib import contextmanager, nullcontext
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
from urllib.error import HTTPError
from PIL import Image

from truyen_ai import scene_art, visual_prompts
from truyen_ai.prompt_library import image_prompt_file, prompt
from truyen_ai.image_masks import repair_crop, stitch_crop
from truyen_ai.providers.comfy import BatchTuner, Comfy, ComfyTransportError, Frame, graph_for, qwen_graph
from truyen_ai.providers.gpu_profiles import QWEN
from truyen_ai.providers.vast import Rental, VastAPI, VastError, VastLimits, ranked_offers, release, utc_now
from truyen_ai.providers.worker import GPUWorker, ImageSession, SharedRental, gpu_sample, wait_for_ssh
from truyen_ai.store import Store, StoryError, digest, write_json
from truyen_ai.studio_image_run import VastImageRun
from truyen_ai.workflow import ChapterRun


class VastTests(unittest.TestCase):
    def test_held_rental_is_reused_and_force_destroys_even_while_busy(self):
        with tempfile.TemporaryDirectory() as directory, patch("truyen_ai.providers.vast_control.threading.Thread") as thread:
            store = Store(Path(directory))
            worker = GPUWorker(store)
            jobs = [Mock(id=str(index), data={"id": str(index), "story": "one", "chapter": 1, "step": "draw"})
                    for index in range(2)]
            rental = Rental(worker.journal.folder, jobs[0], VastLimits(), QWEN, {"gpu_name": "fixture"}, jobs[0].report_gpu)
            rental.save(instanceId=8, createdAt=utc_now(), state="rendering")
            api = SimpleNamespace(instances=Mock(return_value=[]), destroy=Mock())
            worker.control.register(rental, api, 0)
            released = Mock()

            @contextmanager
            def session(*args, **kwargs):
                try:
                    yield ImageSession(rental, Mock())
                finally:
                    released()

            worker.session = Mock(side_effect=session)
            config = {"settings": {}, "needsReview": False}
            with SharedRental(worker, jobs[0], config) as first:
                first.acquire()
            released.assert_not_called()
            with SharedRental(worker, jobs[1], config) as second:
                self.assertIs(rental, second.acquire().rental)
                self.assertEqual("1", rental.row["jobId"])
                worker.control.configure(True, 10)
                self.assertIsNone(worker.control.view()["idleSecondsLeft"])
                worker.control.force()
                thread.call_args.kwargs["target"]()
                api.destroy.assert_called_once_with(8)
                self.assertEqual("destroyed", rental.row["state"])
                rental.save(state="rendering")
                self.assertEqual("destroyed", rental.row["state"])
            released.assert_called_once()
            worker.session.assert_called_once()

    def test_force_blocks_a_lease_still_selecting_a_machine(self):
        with tempfile.TemporaryDirectory() as directory, patch("truyen_ai.providers.vast_control.threading.Thread"):
            worker = GPUWorker(Store(Path(directory)))
            job = Mock(data={"id": "job", "story": "one", "chapter": 1, "step": "draw"})
            rental = Rental(worker.journal.folder, job, VastLimits(), QWEN, {"gpu_name": "fixture"}, job.report_gpu)
            sequence = worker.control.destroy_sequence
            worker.control.force()
            worker.control.register(rental, Mock(), sequence)
            with self.assertRaisesRegex(VastError, "khẩn cấp"):
                rental.checkpoint()

    def test_idle_countdown_starts_at_save_or_after_last_vast_work(self):
        with tempfile.TemporaryDirectory() as directory:
            worker = GPUWorker(Store(Path(directory)))
            job = Mock(data={"id": "job", "story": "one", "chapter": 1, "step": "draw"})
            rental = Rental(worker.journal.folder, job, VastLimits(), QWEN, {"gpu_name": "fixture"}, job.report_gpu)
            rental.busy = 0
            rental.last_work = 100
            with patch("truyen_ai.providers.vast_control.time.monotonic", return_value=300):
                worker.control.configure(True, 10)
            self.assertEqual(900, worker.control.idle_at(rental))
            rental.busy = 1
            self.assertIsNone(worker.control.idle_at(rental))
            rental.busy = 0
            rental.last_work = 400
            self.assertEqual(1000, worker.control.idle_at(rental))

    def test_character_review_has_an_hour_while_other_images_keep_their_limit(self):
        reviewer = VastImageRun.__new__(VastImageRun)
        reviewer.run = Mock()
        reviewer.job = SimpleNamespace(at_step=Mock(side_effect=lambda *_: nullcontext()), result_saved=Mock())
        reviewer.studio = SimpleNamespace(provider=Mock(), _ai_timeout=Mock(return_value=3600))
        reviewer.audit_options = Mock(return_value={})
        reviewer.video_size = (1280, 720)
        node = {"id": "review", "description": "", "prompt": ""}
        with patch("truyen_ai.studio_image_run.image_review.inspect") as inspect:
            for kind in ("reference", "background", "shot"):
                reviewer.inspect({"id": "example", "kind": kind}, node)
        self.assertEqual([3600, 90, 90], [call.args[6] for call in inspect.call_args_list])

    def test_comfy_reconnects_for_same_result_download(self):
        request = Mock(side_effect=[ComfyTransportError("closed"), b"image"])
        reconnect = Mock(return_value="http://127.0.0.1:8001")
        client = Comfy("http://127.0.0.1:8000", Mock(), reconnect=reconnect)
        path = "/view?filename=first.png"
        with patch.object(client, "_request", request):
            data = client.request(path, binary=True)
        self.assertEqual(b"image", data)
        self.assertEqual([path, path], [call.args[0] for call in request.call_args_list])
        reconnect.assert_called_once()
        self.assertEqual("http://127.0.0.1:8001", client.origin)

    def test_comfy_looks_up_accepted_render_without_resending_prompt(self):
        for location in ("queue", "history", "missing"):
            with self.subTest(location=location):
                client = Comfy("http://127.0.0.1:8000", Mock(), reconnect=Mock())
                sent = {}

                def call(path, **options):
                    if path == "/prompt":
                        sent.update(options["body"])
                        raise ComfyTransportError("closed")
                    entry = [0, "existing-render", {}, {"client_id": sent["client_id"]}]
                    if path == "/queue":
                        return {"queue_running": [entry] if location == "queue" else []}
                    return {"existing-render": {"prompt": entry}} if location == "history" else {}

                with patch.object(client, "request", side_effect=call) as requests:
                    if location == "missing":
                        with self.assertRaisesRegex(VastError, "chưa xác nhận lệnh"):
                            client.submit({})
                    else:
                        self.assertEqual("existing-render", client.submit({}))
                self.assertEqual(1, sum(call.args[0] == "/prompt" for call in requests.call_args_list))

    def test_ssh_wait_retries_429_with_provider_delay(self):
        row = {"instanceId": 7, "label": "truyen-ai-v3-abc"}
        api = SimpleNamespace(instances=Mock(side_effect=[
            VastError("throttled", status=429, retry_after=18),
            VastError("throttled again", status=429),
            [{"id": 7, "label": row["label"], "actual_status": "running"}],
        ]), attach=Mock())
        ssh = SimpleNamespace(public_key="public", connect=Mock(return_value=True))
        rental = SimpleNamespace(row=row, checkpoint=Mock(), pause=Mock(), job=SimpleNamespace(log=Mock()))
        with patch("truyen_ai.providers.worker.port_for_ssh", return_value=("address", 2200)):
            wait_for_ssh(api, ssh, rental)
        self.assertEqual([18, 10], [call.args[0] for call in rental.pause.call_args_list])
        api.attach.assert_called_once_with(7, "public")
        ssh.connect.assert_called_once_with(("address", 2200))

    def test_http_429_records_retry_after_and_cleanup_backs_off(self):
        client = VastAPI("fixture")
        error = HTTPError("https://console.vast.ai/api/v1/instances/", 429, "Rate limit",
                          {"Retry-After": "12"}, BytesIO(b'{"msg":"Too frequent"}'))
        with patch.object(client.http, "open", side_effect=error), self.assertRaises(VastError) as captured:
            client.instances()
        self.assertEqual(429, captured.exception.status)
        self.assertEqual(12, captured.exception.retry_after)

        row = {"label": "truyen-ai-v3-abc", "requestedAt": utc_now(), "instanceId": 7}
        api = SimpleNamespace(instances=Mock(side_effect=[
            captured.exception, [{"id": 7, "label": row["label"]}], [],
        ]), destroy=Mock())
        with patch("truyen_ai.providers.vast.time.sleep") as sleep:
            release(api, row)
        self.assertEqual([12, 2], [call.args[0] for call in sleep.call_args_list])
        api.destroy.assert_called_once_with(7)
        self.assertEqual("destroyed", row["state"])

    def test_cleanup_confirmation_after_pending_has_no_unverified_cost(self):
        row = {"label": "truyen-ai-v3-abc", "requestedAt": utc_now(), "instanceId": 7,
               "state": "cleanup-pending", "cleanupError": "429", "destroyStartedAt": utc_now()}
        initial = row["destroyStartedAt"]
        api = SimpleNamespace(instances=Mock(return_value=[]), destroy=Mock())
        release(api, row)
        self.assertEqual("destroyed", row["state"])
        self.assertEqual(initial, row["destroyStartedAt"])
        self.assertNotIn("estimatedRentalUsd", row)
        self.assertNotIn("cleanupError", row)
        api.destroy.assert_not_called()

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
