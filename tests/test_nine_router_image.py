"""Exercise Studio's image transport without sending any requests to a live account."""
import base64
import json
import tempfile
import threading
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import Mock, patch
from urllib.error import HTTPError

from PIL import Image

from truyen_ai.providers.nine_router import NineRouterLogin, RouterConfig
from truyen_ai.providers.nine_router_image import IMAGE_MODEL
from truyen_ai.store import StoryError
from truyen_ai.work_control import WorkStopped


class NineRouterImageTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.router = NineRouterLogin("unused", self.root, RouterConfig().update({
            "url": "https://router.example/custom/v1/images/generations", "key": "fixture-key", "enabled": True,
        }))
        self.png = self.picture("test.png", "white").read_bytes()
        patcher = patch("truyen_ai.providers.nine_router.build_opener")
        self.http = patcher.start().return_value.open
        self.addCleanup(patcher.stop)
        self.read = self.http.return_value.__enter__.return_value.read
        self.read.return_value = self.png

    def picture(self, name, color):
        path = self.root / name
        Image.new("RGB", (32, 32), color).save(path)
        return path

    def generate(self, *refs, **kwargs):
        return self.router.generate_image("Ngộ Không quỳ", {"model": "cx/gpt-text"}, list(refs), **kwargs)

    def test_prompt_only_uses_configured_router_and_image_model(self):
        emit = Mock()
        result = self.generate(emit=emit, timeout=40)
        emit.assert_called_once_with(model=IMAGE_MODEL)
        self.assertEqual(result["image"], self.png)
        self.assertEqual(result["model"], IMAGE_MODEL)
        self.assertEqual(self.http.call_args.kwargs["timeout"], 40)
        req = self.http.call_args.args[0]
        self.assertEqual(req.get_method(), "POST")
        self.assertEqual(req.full_url, "https://router.example/custom/v1/images/generations?response_format=binary")
        self.assertEqual(req.get_header("Authorization"), "Bearer fixture-key")
        self.assertEqual(json.loads(req.data), {"model": IMAGE_MODEL, "prompt": "Ngộ Không quỳ",
                                               "quality": "high", "response_format": "b64_json"})

    def test_requested_size_with_or_without_references_keeps_native_bytes(self):
        for size, refs in [((1920, 1080), []), ((1280, 720), [self.root / "test.png"]),
                           ((1672, 941), [self.root / "test.png"])]:
            with self.subTest(size=size):
                self.http.reset_mock()
                result = self.generate(*refs, size=size)
                self.http.assert_called_once()
                body = json.loads(self.http.call_args.args[0].data)
                self.assertEqual(body["size"], f"{size[0]}x{size[1]}")
                self.assertEqual(body["quality"], "high")
                self.assertEqual("images" in body, bool(refs))
                self.assertEqual(result["image"], self.png)

    def test_size_rejection_does_not_trigger_another_request(self):
        self.http.side_effect = HTTPError("mock", 400, "size rejected", {}, None)
        with self.assertRaisesRegex(StoryError, "400"):
            self.generate(size=(1920, 1080))
        self.http.assert_called_once()

    def test_edit_bytes_in_order_and_base64_response(self):
        self.read.return_value = json.dumps({"data": [{"b64_json": base64.b64encode(self.png).decode()}]}).encode()
        refs = [self.picture("edit.png", "red"), self.picture("face.jpg", "blue"), self.picture("ring.webp", "green")]
        self.assertEqual(self.generate(*refs)["image"], self.png)
        body = json.loads(self.http.call_args.args[0].data)
        self.assertEqual([base64.b64decode(item.split(",")[1]) for item in body["images"]],
                         [path.read_bytes() for path in refs])
        self.assertNotIn(str(self.root), body["prompt"])
        self.assertIn("Ảnh 1 · edit.png", body["prompt"])
        self.assertIn("Ảnh 3 · ring.webp", body["prompt"])

    def test_extra_references_are_tiled_and_mapped_after_the_edit_target(self):
        refs = [self.picture(f"{i}.png", color) for i, color in enumerate(("gray", "black", "white", "red", "blue"))]
        self.generate(*refs)
        body = json.loads(self.http.call_args.args[0].data)
        images = [base64.b64decode(item.split(",")[1]) for item in body["images"]]
        self.assertEqual(len(images), 4)
        self.assertEqual(images[0], refs[0].read_bytes())
        self.assertIn("hàng 1 cột 1 = 3.png, hàng 1 cột 2 = 4.png", body["prompt"])
        with Image.open(BytesIO(images[3])) as sheet:
            self.assertGreater(sheet.getpixel((sheet.width // 4, sheet.height // 2))[0], 245)
            self.assertGreater(sheet.getpixel((3 * sheet.width // 4, sheet.height // 2))[2], 245)

    def test_oversize_input_is_compressed_in_memory_and_preserves_the_source(self):
        ref = self.root / "large.png"
        Image.new("RGB", (192, 192), "red").save(ref, compress_level=0)
        original = ref.read_bytes()
        self.assertGreater(len(original), 4096)
        with patch("truyen_ai.providers.nine_router_image.MAX_INPUT_BYTES", 4096):
            self.generate(ref)
        image = json.loads(self.http.call_args.args[0].data)["images"][0]
        self.assertTrue(image.startswith("data:image/jpeg;base64,"))
        self.assertLessEqual(len(base64.b64decode(image.split(",")[1])), 4096)
        self.assertEqual(ref.read_bytes(), original)

    def test_missing_or_corrupt_reference_never_turns_into_text_to_image(self):
        path = self.root / "missing.png"
        with self.assertRaises(StoryError):
            self.generate(path)
        path.write_bytes(b"not an image")
        with self.assertRaises(StoryError):
            self.generate(path)
        self.http.assert_not_called()

    def test_timeout_http_errors_and_bad_response_never_retry_or_expose_keys(self):
        for error in (TimeoutError("fixture-key"), HTTPError("mock", 429, "fixture-key", {"Retry-After": "30"}, None),
                      HTTPError("mock", 401, "fixture-key", {}, None), None):
            self.http.reset_mock()
            self.http.side_effect = error
            self.read.return_value = b'{"error":"fixture-key"}'
            with self.assertRaises(StoryError) as caught:
                self.generate()
            self.assertNotIn("fixture-key", str(caught.exception))
            self.http.assert_called_once()

    def test_no_generation_on_cancel_or_disabled_connection(self):
        cancel = threading.Event()
        cancel.set()
        with self.assertRaises(WorkStopped):
            self.generate(cancel=cancel)
        self.router.config = RouterConfig()
        with self.assertRaises(StoryError):
            self.generate()
        self.http.assert_not_called()

    def test_cancelled_while_waiting_does_not_publish_the_result(self):
        cancel = threading.Event()
        self.read.side_effect = lambda size: cancel.set() or self.png
        with self.assertRaises(WorkStopped):
            self.generate(cancel=cancel)
        self.http.assert_called_once()

    def test_text_and_vision_models_are_kept_separate_from_generation(self):
        self.read.return_value = json.dumps({"data": [
            {"id": IMAGE_MODEL}, {"id": "cx/text-only", "capabilities": {"vision": False}},
            {"id": "cx/vision", "capabilities": {"vision": True}},
        ]}).encode()
        with self.assertRaises(StoryError):
            self.router.options(IMAGE_MODEL, "")
        with self.assertRaisesRegex(StoryError, "không nhận ảnh"):
            self.router.turn("Review", self.router.options("cx/text-only", ""), images=[self.root / "test.png"])
        with patch("truyen_ai.web_auth.ChatGPTLogin.turn") as turn:
            self.router.turn("Review", self.router.options("cx/vision", ""), images=[self.root / "test.png"],
                             schema={"type": "object"})
            turn.assert_called_once_with("Review", {"model": "cx/vision"}, images=[self.root / "test.png"],
                                         schema={"type": "object"})

    def test_astra_review_keeps_xhigh_on_full_and_short_model_names(self):
        self.read.return_value = json.dumps({"data": [
            {"id": "cx/gpt-6.3-astra", "capabilities": {"vision": True, "reasoning": True,
                                                       "thinkingEffortSupported": False}},
            {"id": "cx/gpt-6.3-astra[1m]"},
            {"id": "cx/text", "capabilities": {"reasoning": False}},
        ]}).encode()
        astra, large, text = self.router.model_list()
        self.assertIn("xhigh", astra["efforts"])
        self.assertIn("xhigh", large["efforts"])
        self.assertEqual(text["efforts"], [])
        for model in ("cx/gpt-6.3-astra", "gpt-6.3-astra", ""):
            self.assertEqual(self.router.options(model, "xhigh"), {"model": "cx/gpt-6.3-astra", "effort": "xhigh"})
        with self.assertRaises(StoryError):
            self.router.options("cx/text", "xhigh")
        with self.assertRaises(StoryError):
            self.router.options("cx/gpt-6.3-astra", "bogus")
