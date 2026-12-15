"""Piper discovery in a project using another checkout's virtual environment."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from truyen_ai import voices
from truyen_ai.media import voice_path
from truyen_ai.store import StoryError


class VoiceRuntimeTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.project = root / "studio"
        self.local = self.project / ".runtime" / "voices"
        runtime = root / "shared" / ".runtime"
        self.shared = runtime / "voices"
        venv = runtime / "venv"
        venv.mkdir(parents=True)
        self.enterContext(patch("truyen_ai.voices.sys.prefix", str(venv)))

    @staticmethod
    def pair(folder, name):
        folder.mkdir(parents=True, exist_ok=True)
        model = folder / f"{name}.onnx"
        model.write_bytes(b"model")
        model.with_suffix(".onnx.json").write_text("{}", encoding="utf-8")
        return model

    def test_studio_synthesis_and_doctor_use_the_shared_installation(self):
        default = self.pair(self.shared, voices.DEFAULT_VOICE)
        other = self.pair(self.shared, "vi_VN-vivos-x_low")
        catalogue = voices.available_voices(self.project)
        for model in (default, other):
            self.assertEqual(model, catalogue[model.stem])
            self.assertEqual(model, voices.find_model(self.project, model.stem))
        self.assertEqual(default, voice_path(self.project))

    def test_local_pair_overrides_only_the_matching_shared_voice(self):
        shared = self.pair(self.shared, voices.DEFAULT_VOICE)
        other = self.pair(self.shared, "vi_VN-25hours_single-low")
        self.local.mkdir(parents=True)
        local = self.local / shared.name
        local.write_bytes(b"local")
        self.assertEqual(shared, voices.find_model(self.project, shared.stem))
        self.assertEqual(shared, voice_path(self.project))
        local.with_suffix(".onnx.json").write_text("{}", encoding="utf-8")
        self.assertEqual({local.stem: local, other.stem: other}, voices.installed_models(self.project))
        self.assertEqual(local, voice_path(self.project))

    def test_incomplete_files_cannot_form_a_pair_across_directories(self):
        self.shared.mkdir()
        self.local.mkdir(parents=True)
        (self.shared / "incomplete.onnx").write_bytes(b"model")
        (self.local / "incomplete.onnx.json").write_text("{}", encoding="utf-8")
        (self.local / f"{voices.DEFAULT_VOICE}.onnx").write_bytes(b"partial")
        self.assertEqual({}, voices.installed_models(self.project))
        self.assertIsNone(voice_path(self.project))
        for name in ("incomplete", voices.DEFAULT_VOICE):
            with self.assertRaisesRegex(StoryError, name):
                voices.find_model(self.project, name)
