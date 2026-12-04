"""Regression checks for LoRA collection, storage and Qwen loading."""
import hashlib
import io
import json
import tarfile
import tempfile
import time
import unittest
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from PIL import Image

from truyen_ai import image_routing, lora_automation, lora_training, style_trials, visual_prompts
from truyen_ai.lora_library import LoraLibrary, MODEL, STYLE_MODES
from truyen_ai.providers import lora_collect
from truyen_ai.providers.comfy import Frame, qwen_graph
from truyen_ai.providers.gpu_profiles import QWEN, QWEN_2512, QWEN_DUAL, QWEN_FP8, QWEN_FP8_LORA
from truyen_ai.providers.lora_train import FINAL, limits_for
from truyen_ai.providers.vast import Rental, VastLimits
from truyen_ai.providers.worker import GPUWorker, ImageSession, stage_lora
from truyen_ai.store import Store, StoryError, character_key
from truyen_ai.studio import Studio
from truyen_ai.visual_prompts import qwen_prompt
from truyen_ai.work_control import WorkStopped


def photo(tone):
    stream = io.BytesIO()
    Image.new("RGB", (384, 512), (tone, 80, 120)).save(stream, format="PNG")
    return stream.getvalue()


def weights(model=MODEL, data=b"\0" * 8):
    tensors = {"__metadata__": {"modelspec.architecture": model}}
    for index, kind in enumerate(("down", "up")):
        name = f"lora_unet_transformer_blocks_0.lora_{kind}.weight"
        tensors[name] = {"shape": [1, 2], "dtype": "F16", "data_offsets": [index * 4, (index + 1) * 4]}
    header = json.dumps(tensors).encode()
    return len(header).to_bytes(8, "little") + header + data


class LoraTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = Store(Path(self.temp.name))
        self.story = "tuong-truyen"
        self.store.add_story(self.story, "Tượng truyện", "Ink")
        self.library = LoraLibrary(self.store, self.story)
        self.out = weights()
        self.binding = self.library.binding({"kind": "style", "trigger": "dark_ink", "strength": 0.7}, "style")

    def test_style_trials_keep_inputs_fixed_and_require_approval_per_mode(self):
        bound = self.library.binding({"kind": "style", "baseModel": "qwen-image-2512", "shared": True,
                                     "trigger": "dark_ink"}, "Style")
        with self.assertRaises(StoryError):
            self.library.import_file([weights("SDXL")], bound)
        asset = self.library.import_file([weights("Qwen-Image-2512")], bound)
        self.store.add_story("second", "Second", "Ink")
        attached = LoraLibrary(self.store, "second").attach_style(self.story, asset["id"])
        self.assertEqual(self.library.adapter(asset).path, LoraLibrary(self.store, "second").adapter(attached).path)
        studio = Studio(self.store, SimpleNamespace(timeout=None), provider=Mock())
        frames = []

        def draw(batch, accept):
            for index, frame in enumerate(batch):
                frames.append(frame)
                accept(frame.tag, photo(30 + index))

        studio.gpu_worker.session = Mock(return_value=nullcontext(SimpleNamespace(draw=draw)))
        job = style_trials.start(studio, self.story, 0, {"id": asset["id"], "mode": "NEW_2512", "seed": 91,
                                                        "prompt": "A monk in a courtyard."})
        deadline = time.monotonic() + 5
        while (current := studio.jobs.get(job["id"]))["ended"] is None and time.monotonic() < deadline:
            time.sleep(.02)
        self.assertEqual("done", current["state"], current["message"])
        self.assertEqual([91, 91, 91], [frame.seed for frame in frames])
        self.assertEqual({"dark_ink, A monk in a courtyard."}, {frame.prompt for frame in frames})
        self.assertEqual([[], [.60], [.85]], [[adapter.strength for adapter in frame.loras] for frame in frames])
        self.assertEqual(QWEN_DUAL.id, studio.gpu_worker.session.call_args.args[1]["vastModel"])
        with self.assertRaises(StoryError):
            self.library.approve_style(asset["id"], "EDIT_2511", job["id"], .50)
        self.library.approve_style(asset["id"], "NEW_2512", job["id"], .60)
        self.assertEqual(.60, self.library.style_selection("NEW_2512")[1].strength)
        self.assertEqual((False, None), self.library.style_selection("MASK_INPAINT"))
        self.assertEqual((False, None), LoraLibrary(self.store, "second").style_selection("NEW_2512"))

    def test_routes_use_real_slot_order_and_limit_second_pass_to_one_character(self):
        names = {"sketch": {"role": "layout"}, "yard": {"role": "background"},
                 "a": {"role": "character", "character_id": "a"}, "b": {"role": "character", "character_id": "b"}}
        paths = list(names)
        still = image_routing.select(paths, names)
        self.assertEqual(["yard", "a", "b"], still.paths)
        fast = image_routing.select(paths, names, routing={"framing": "reframe", "layoutRequired": True})
        self.assertEqual(["sketch", "yard", "a"], fast.paths)
        self.assertEqual(["layout", "background-angle", "character"], fast.roles)
        self.assertEqual("b", fast.deferred)
        mask = image_routing.select(["source", *paths], names, current="source", mask=True, repair_character="b")
        self.assertEqual(("MASK_INPAINT", ["source", "b", "a"]), (mask.mode, mask.paths))
        self.assertEqual("target-character", mask.roles[1])
        self.assertEqual("NEW_2512", image_routing.select([], {}).mode)

    def test_new_checkpoint_graph_matches_test_preset_and_uses_plain_conditioning(self):
        frame = Frame("shot", "A courtyard.", [], 1664, 928, negative="watermark")
        graph = qwen_graph(frame, [], 42, "trial", QWEN_2512)
        nodes = list(graph.values())
        self.assertEqual(2, sum(node["class_type"] == "CLIPTextEncode" for node in nodes))
        self.assertFalse(any(node["class_type"] == "TextEncodeQwenImageEditPlus" for node in nodes))
        sampler = next(node["inputs"] for node in nodes if node["class_type"] == "KSampler")
        self.assertEqual((28, 4.0, 42), tuple(sampler[key] for key in ("steps", "cfg", "seed")))
        with self.assertRaises(StoryError):
            visual_prompts.lint_routed("A robe without a crown.", {}, "NEW_2512")
        visual_prompts.lint_routed('A temple.\nExact diegetic inscription only: "Đại Lôi Âm Tự"', {}, "NEW_2512")

    def test_import_validates_digest_and_uses_only_the_approved_sample_version(self):
        for content in (weights("Qwen-Image-2512"), self.out[:-1]):
            with self.assertRaises(StoryError):
                self.library.import_file([content], self.binding)
        with self.assertRaisesRegex(StoryError, "SHA-256"):
            self.library.import_file([self.out], self.binding, expected="0" * 64)
        self.assertFalse(self.library.index.exists())

        first = self.library.import_file([self.out], self.binding)
        self.assertEqual(first, self.library.import_file([self.out], self.binding))
        self.assertEqual((), self.library.select(MODEL, [], {}))
        self.library.approve(first["id"], True)
        person = "Ngộ Không"
        character = character_key(person)

        def save_sample(version):
            sample = self.store.story_dir(self.story) / f"sample{version}.png"
            sample.write_bytes(b"sample")
            return self.store.add_reference(self.story, person, self.store.relative(sample), "fixture")

        initial = save_sample(1)
        binding = self.library.binding({"kind": "character", "character": character, "trigger": "wukong"}, "wukong")
        second = self.library.import_file([weights(data=b"\1" * 8)], binding)
        self.library.approve(second["id"], True)
        plan = {"references": {character: initial}}
        self.assertEqual([first["id"], second["id"]], [row.id for row in self.library.select(MODEL, [character], plan)])
        self.assertEqual([first["id"]], [row.id for row in self.library.select(MODEL, [], plan)])
        save_sample(2)
        self.assertEqual("stale", self.library.view()["items"][0]["status"])
        self.assertEqual([first["id"]], [row.id for row in self.library.select(MODEL, [character], plan)])

    def test_comfy_loads_the_staged_adapter_before_sampling(self):
        row = self.library.import_file([self.out], self.binding)
        self.library.approve(row["id"], True)
        adapter, = self.library.select(MODEL, [], {})
        ssh = Mock()
        comfy = Mock()
        comfy.request.return_value = {"LoraLoaderModelOnly": {"input": {
            "required": {"lora_name": [[adapter.filename]]},
        }}}
        rental = SimpleNamespace(checkpoint=lambda: None)
        stage_lora(ssh, comfy, rental, adapter)
        self.assertIn(adapter.sha256, ssh.transfer.call_args.args[0])
        self.assertEqual(adapter.path, ssh.transfer.call_args.kwargs["source"])
        prompt = qwen_prompt(None, [], "", triggers=(adapter.trigger,))
        graph = qwen_graph(Frame("s001", prompt, [], 1664, 928, loras=(adapter,)), [], 5, "test", QWEN_FP8)
        loader = next(node for node in graph.values() if node["class_type"] == "LoraLoaderModelOnly")
        sampling = next(node for node in graph.values() if node["class_type"] == "ModelSamplingAuraFlow")
        self.assertEqual(adapter.filename, loader["inputs"]["lora_name"])
        self.assertEqual(.7, loader["inputs"]["strength_model"])
        self.assertIs(loader, graph[sampling["inputs"]["model"][0]])
        self.assertIn("dark_ink", prompt)

    def test_vast_frame_applies_approved_lora_only_to_the_matching_profile(self):
        row = self.library.import_file([self.out], self.binding)
        self.library.approve(row["id"], True)
        plan = {"references": {}, "jobs": {"s001": {"references": [], "kind": "shot"}}}
        run = SimpleNamespace(store=self.store, story_id=self.story, plan=lambda: plan,
                              job=lambda plan, tag: plan["jobs"][tag])
        studio = Studio(self.store, SimpleNamespace(codex="fixture", timeout=10), provider=Mock())
        tasks = [("s001", {"references": [], "visualDirection": "A quiet temple."}, [], "")]
        frame, = studio._vast_frames(run, tasks, (1280, 720), QWEN_FP8, "")
        self.assertEqual([row["id"]], [adapter.id for adapter in frame.loras])
        self.assertIn("dark_ink", frame.prompt)
        old, = studio._vast_frames(run, tasks, (1280, 720), QWEN, "")
        self.assertFalse(old.loras)
        (self.library.folder / f"{row['sha256']}.safetensors").unlink()
        with self.assertRaisesRegex(StoryError, "Thiếu file LoRA"):
            studio.check_lora_sources(run, {"vastModel": QWEN_FP8.id}, ["s001"])

    def test_collect_persists_completed_artifact_and_detaches_only_temporary_key(self):
        api, ssh, job = Mock(), Mock(), Mock()
        api.instances.return_value = [{"id": 17, "public_ipaddr": "192.0.2.4", "ports": {"22/tcp": [{"HostPort": "13000"}]}}]
        api.instance_keys.return_value = [
            {"id": 8, "public_key": "ssh-ed25519 another key"}, {"id": 7, "public_key": "ssh-ed25519 temporary external"},
        ]
        ssh.public_key = "ssh-ed25519 temporary local"
        ssh.remote.side_effect = [
            SimpleNamespace(returncode=3),
            SimpleNamespace(returncode=0, stdout=f"{hashlib.sha256(self.out).hexdigest()}\n{len(self.out)}".encode()),
        ]

        def receive(command, checkpoint, *, destination, limit):
            checkpoint()
            self.assertIn("test final.safetensors", command)
            self.assertEqual(len(self.out), limit)
            destination.write_bytes(self.out)
            return True

        ssh.transfer.side_effect = receive
        path = lora_collect.training_output("/workspace/output/test final.safetensors")
        with patch.object(lora_collect, "VastAPI", return_value=api), patch.object(lora_collect, "SSH", return_value=ssh):
            row = lora_collect.collect(self.library, self.binding, 17, path, 1, job)
        self.assertEqual(self.out, (self.library.folder / f"{row['sha256']}.safetensors").read_bytes())
        self.assertEqual("draft", self.library.view()["items"][0]["status"])
        api.detach.assert_called_once_with(17, 7)
        api.destroy.assert_not_called()

    def test_cancellation_releases_temporary_access_without_publishing_partial_file(self):
        api, ssh, job = Mock(), Mock(), Mock()
        api.instances.return_value = [{"id": 2, "public_ipaddr": "192.0.2.4", "ports": {"22/tcp": [{"HostPort": "13000"}]}}]
        ssh.public_key = "ssh-ed25519 temporary"
        api.instance_keys.return_value = [{"id": 5, "public_key": ssh.public_key}]
        job.checkpoint.side_effect = WorkStopped()
        with patch.object(lora_collect, "VastAPI", return_value=api), patch.object(lora_collect, "SSH", return_value=ssh):
            with self.assertRaises(WorkStopped):
                lora_collect.collect(self.library, self.binding, 2, "/workspace/out.safetensors", 1, job)
        api.detach.assert_called_once_with(2, 5)
        api.destroy.assert_not_called()
        self.assertFalse(self.library.index.exists())

    def _sample(self):
        folder = self.store.story_dir(self.story)
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / "sample.png"
        path.write_bytes(photo(100))
        return self.store.add_reference(self.story, "Ngộ Không", self.store.relative(path), "fixture")

    def test_training_packages_distinct_examples_with_the_approved_control(self):
        reference = self._sample()
        key = reference["character_id"]
        source = self.store.story_dir(self.story) / "single.png"
        source.write_bytes(photo(12))
        plan = {"references": {key: reference}, "jobs": [
            {"references": [key, "other"], "file": "multiple.png", "approved": True},
            {"references": [key], "file": "draft.png", "approved": False},
            {"references": [key], "file": self.store.relative(source), "approved": True,
             "prompt_exec": {"exec_en": {"camera": "Low angle"}}},
        ]}
        run = Mock()
        run.plan.return_value = plan
        run.job_status.return_value = "Đã duyệt"
        with patch.object(self.store, "chapters", return_value=[{"number": 1}]), \
                patch.object(lora_training, "ChapterRun", return_value=run):
            planned = lora_training.approved_examples(self.store, self.story, {key: reference})[key]
            self.assertEqual({self.store.relative(source): "Low angle"}, planned)
            newer = {**reference, "version": 2}
            self.assertEqual({}, lora_training.approved_examples(self.store, self.story, {key: newer})[key])

        binding = self.library.binding({"kind": "character", "character": key, "trigger": "wukong"}, "train")
        root = Path(self.temp.name)
        with self.assertRaisesRegex(StoryError, "ít nhất 6 ảnh"):
            lora_training.prepare(root, self.store, reference, planned, [photo(100), photo(12)] * 6,
                                  binding, 60, lambda: None)
        upload = [photo(value) for value in (30, 50, 70, 90, 110)]
        archive, recipe = lora_training.prepare(root, self.store, reference, planned, upload, binding, 60, lambda: None)
        self.assertEqual(6, recipe["training"]["images"])
        with tarfile.open(archive) as package:
            dataset = [json.loads(line) for line in package.extractfile("dataset.jsonl")]
            self.assertEqual(6, len(dataset))
            self.assertEqual({"reference.jpg"}, {row["control_path"] for row in dataset})
            self.assertIn("Low angle", dataset[-1]["caption"])
            self.assertIn("Active LoRA keywords: wukong", dataset[-1]["caption"])
            self.assertIn(dataset[-1]["image_path"], package.getnames())

    def test_training_rents_once_collects_exact_file_and_reuses_adapter(self):
        reference = self._sample()
        active, api, ssh = [], Mock(), Mock()
        api.template.return_value = "comfy-template"
        api.offers.return_value = [{"id": 15, "gpu_name": "RTX A6000", "dph_total": 0.5, "inet_down": 750,
                                    "inet_down_cost": 0.01, "inet_up_cost": 0.01}]

        def allocate(offer, template, label, profile):
            self.assertGreaterEqual(profile.vram_mib, 47000)
            active.append({"id": 27, "label": label, "public_ipaddr": "192.0.2.1",
                           "ports": {"22/tcp": [{"HostPort": "13000"}]}})
            return 27

        api.create.side_effect = allocate
        api.instances.side_effect = lambda: list(active)
        api.destroy.side_effect = lambda instance: active.clear()
        ssh.gpu_monitor.return_value = nullcontext()
        ssh.remote.side_effect = [
            SimpleNamespace(returncode=0, stdout=b""),
            SimpleNamespace(returncode=0, stdout=b"train running 0\nsteps: 1/60 [00:01<00:59]"),
            SimpleNamespace(returncode=0, stdout=b"done 0 90\n"),
            SimpleNamespace(returncode=0, stdout=f"{hashlib.sha256(self.out).hexdigest()}\n{len(self.out)}".encode()),
        ]

        def transfer(command, checkpoint, *, source=None, destination=None, limit=None):
            checkpoint()
            if source:
                self.assertTrue(source.is_file())
                self.assertIn("tar -xf", command)
            else:
                self.assertEqual(f"cat -- {FINAL}", command)
                self.assertEqual(len(self.out), limit)
                destination.write_bytes(self.out)
            return True

        ssh.transfer.side_effect = transfer
        studio = Studio(self.store, SimpleNamespace(codex="fixture", timeout=10), provider=Mock())
        config = {"needsReview": False, "settings": {"imageProvider": "vast", "vastModel": QWEN_FP8.id,
                                                    "vastOffer": "123", "vastRate": 0.55}}
        body = {"character": reference["character_id"], "steps": 60, "minutes": 90, "autoEnable": True}

        def finish(photos):
            tag = studio.start_lora_training(self.story, body, photos)["id"]
            with studio.jobs.lock:
                self.assertTrue(studio.jobs.lock.wait_for(lambda: studio.jobs.get(tag)["ended"] is not None, timeout=8))
            return studio.jobs.get(tag)

        with patch.object(studio, "get_image_settings", return_value=config), \
                patch("truyen_ai.providers.worker.VastAPI", return_value=api), \
                patch("truyen_ai.providers.worker.SSH", return_value=ssh), \
                patch("truyen_ai.providers.vast.Rental.pause", lambda rental, seconds: rental.checkpoint()), \
                patch("truyen_ai.providers.vast.time.sleep"):
            rejected = finish([photo(0)] * 6)
            self.assertEqual("error", rejected["state"])
            api.create.assert_not_called()
            sources = [photo(value) for value in (0, 25, 50, 75, 125, 150)]
            first = finish(sources)
            self.assertEqual("done", first["state"], first["message"])
            reused = finish(sources)
            self.assertEqual("done", reused["state"], reused["message"])
            self.assertEqual(first["value"], reused["value"])
        api.create.assert_called_once()
        api.destroy.assert_called_once_with(27)
        row, = self.library.view()["items"]
        self.assertEqual("approved", row["status"])
        self.assertEqual(6, row["training"]["images"])
        rental, = studio.gpu_journal.history()
        self.assertEqual("destroyed", rental["state"])
        self.assertEqual(90, rental["trainingSeconds"])
        self.assertEqual(row["sha256"], rental["trainedLora"]["sha256"])
        limits = limits_for(config, 90)
        self.assertEqual((90, 0.55, None), (limits.minutes, limits.rate, limits.offer_id))

    def test_combined_worker_restores_comfy_and_stages_one_copy_on_the_same_lease(self):
        worker = GPUWorker(self.store)
        job = Mock(data={"id": "job", "story": self.story, "chapter": 1, "step": "create-shots"})
        rental = Rental(worker.journal.folder, job, VastLimits(), QWEN_FP8, {"gpu_name": "GPU fixture"}, job.report_gpu)
        ssh, comfy, connect, checks = Mock(), Mock(), Mock(), Mock()
        live = {}
        ssh.tunnel.return_value = nullcontext("http://127.0.0.1:12345")
        ssh.remote.return_value = SimpleNamespace(returncode=0)
        connect.return_value = nullcontext((Mock(), ssh, rental, live))
        comfy.batches.side_effect = lambda frames, maximum, record: ((frame, b"image") for frame in frames)
        saved = self.library.import_file([self.out], self.binding)
        adapter = self.library.adapter(saved)
        settings = {"vastModel": QWEN_FP8.id, "vastOffer": "5", "vastRate": ".55"}

        def train(current_ssh, current_rental):
            self.assertIs(ssh, current_ssh)
            self.assertIs(rental, current_rental)
            self.assertNotIn("comfy", live)
            return saved

        with patch.object(worker, "_connected", connect), patch("truyen_ai.providers.worker.Comfy", return_value=comfy), \
                patch("truyen_ai.providers.worker.wait_for_comfy", checks), \
                patch("truyen_ai.providers.worker.stage_lora") as stage:
            with worker.session(job, settings, training_minutes=100) as session:
                self.assertEqual(saved, session.train(train))
                self.assertIs(comfy, live["comfy"])
                session.stage(adapter)
                frames = [Frame("s001", "prompt", [], 1280, 720, loras=(adapter,))]
                accept = Mock()
                session.draw(frames, accept)
            stage.assert_called_once_with(ssh, comfy, rental, adapter)
            accept.assert_called_once_with("s001", b"image")
        connect.assert_called_once()
        limits = connect.call_args.args[1]
        self.assertEqual((0.55, 100, None), (limits.rate, limits.minutes, limits.offer_id))
        self.assertEqual(QWEN_FP8_LORA, connect.call_args.kwargs["requirements"])
        self.assertEqual(2, checks.call_count)

    def test_shared_run_reuses_saved_adapter_when_previous_activation_was_interrupted(self):
        reference = self._sample()
        binding = self.library.training_binding(reference)
        interrupted = self.library.import_file([self.out], {**binding, "training": {"automatic": True}})
        self.assertTrue(interrupted["pendingActivation"])
        run = SimpleNamespace(story_id=self.story, store=self.store)
        automatic = lora_automation.AutoLoraRun(run, Mock(), Mock(), Mock())
        plan = {"references": {reference["character_id"]: reference}, "scenes": []}
        shot = {"id": "s001", "kind": "shot", "references": [reference["character_id"]]}
        self.assertFalse(automatic.needs_training_worker(plan, [(shot, "Chờ ảnh")]))
        stage = Mock()
        automatic.prepare_for_shot(plan, shot, ImageSession(Mock(), Mock(), None, stage), {})
        stage.assert_called_once_with(self.library.adapter(interrupted))
        row, = self.library.view()["items"]
        self.assertEqual("approved", row["status"])
        self.assertNotIn("pendingActivation", row)
