"""Local voice catalogue and the voice assignments of one story."""
from __future__ import annotations

import os
import sys
import wave
from contextlib import ExitStack, contextmanager, nullcontext
from importlib.util import find_spec
from pathlib import Path

from .contracts import EMOTIONS
from .store import StoryError, character_key, read_json, write_json

DEFAULT_VOICE = "vi_VN-vais1000-medium"
VOICE_LABELS = {
    DEFAULT_VOICE: "Vais1000",
    "vi_VN-25hours_single-low": "25hours Single",
    "vi_VN-vivos-x_low": "VIVOS",
}
VIENEU_VOICES = {"vieneu-ngoc-huyen": "Ngọc Huyền", "vieneu-quynh-anh": "Quỳnh Anh"}
LOCAL_ORIGINS = ("piper:", "vieneu:")
VBEE_VOICE = "HN-Ngọc Huyền"
VBEE_ORIGIN = f"vbee:{VBEE_VOICE}"
AUDITION_TEXT = "Năm trăm năm dưới Ngũ Hành Sơn. Điều gì khiến ta vẫn chờ đến hôm nay?"


def voice_label(voice_id: str) -> str:
    if voice_id in VIENEU_VOICES:
        return f"VieNeu · {VIENEU_VOICES[voice_id]}"
    return VOICE_LABELS.get(voice_id, voice_id)


def installed_models(project: Path) -> dict[str, Path]:
    # run.ps1 can use another checkout's .runtime/venv. Prefer complete
    # project-local pairs, without hiding other voices from that installation.
    local = project / ".runtime"
    shared = Path(sys.prefix).parent
    roots = (local, shared) if shared.name == ".runtime" and shared != local else (local,)
    models = {}
    for root in roots:
        for model in sorted((root / "voices").glob("*.onnx")):
            if model.is_file() and model.with_suffix(".onnx.json").is_file():
                models.setdefault(model.stem, model)
    return models


def find_model(project: Path, voice_id: str) -> Path:
    model = installed_models(project).get(voice_id)
    if model is None:
        raise StoryError(f"Chưa cài giọng {voice_id}. Chạy scripts/setup.ps1 -Voice -ExtraVoices.")
    return model


def available_voices(project: Path) -> dict[str, Path | None]:
    voices = installed_models(project)
    if find_spec("vieneu") is not None:
        return {**voices, **dict.fromkeys(VIENEU_VOICES)}
    return voices


def settings(store, story_id: str) -> dict:
    path = store.story_dir(story_id) / "voices.json"
    return read_json(path) if path.exists() else {"default": DEFAULT_VOICE, "speakers": {}}


def set_voice(store, story_id: str, voice_id: str, speaker: str = "") -> None:
    store.story(story_id)
    if voice_id not in available_voices(store.project):
        raise StoryError(f"Chưa cài giọng {voice_id}. Kiểm tra scripts/setup.ps1.")
    with store.lock(story_id):
        choices = settings(store, story_id)
        if speaker:
            choices["speakers"][character_key(speaker)] = {"name": speaker, "voice": voice_id}
        else:
            choices["default"] = voice_id
        write_json(store.story_dir(story_id) / "voices.json", choices)


def chosen_voice(choices: dict, speaker: str) -> str:
    return choices["speakers"].get(character_key(speaker), {}).get("voice", choices["default"])


@contextmanager
def local_speech(project: Path):
    runtime = project / ".runtime" / "vc-runtime"
    if not runtime.is_dir():
        runtime = Path(sys.prefix).parent / "vc-runtime"
    dlls = os.add_dll_directory(str(runtime)) if os.name == "nt" and runtime.is_dir() else nullcontext()
    with dlls, ExitStack() as cleanup:
        yield LocalSpeech(project, cleanup)


class LocalSpeech:
    def __init__(self, project: Path, cleanup: ExitStack):
        self.project = project
        self.cleanup = cleanup
        self.piper_models = {}
        self.vieneu = None

    def speak(self, voice_id: str, text: str, emotion: str, destination: Path, model: Path | None = None) -> None:
        if not text.strip():
            raise StoryError("Câu nghe thử cần có lời đọc.")
        if model is None and voice_id in VIENEU_VOICES:
            self.speak_vieneu(VIENEU_VOICES[voice_id], text, destination)
            return

        model = model or find_model(self.project, voice_id)
        try:
            from piper import PiperVoice, SynthesisConfig
        except ImportError as exc:
            raise StoryError("Kiểm tra Piper bằng scripts/setup.ps1 -Voice.") from exc
        if model not in self.piper_models:
            self.piper_models[model] = PiperVoice.load(str(model))
        config = SynthesisConfig(length_scale=EMOTIONS[emotion][1])
        with wave.open(str(destination), "wb") as stream:
            self.piper_models[model].synthesize_wav(text.strip(), stream, syn_config=config)

    def speak_vieneu(self, name: str, text: str, destination: Path) -> None:
        if self.vieneu is None:
            try:
                from vieneu import Vieneu
                self.vieneu = Vieneu(mode="v3turbo", device="cpu")
            except ImportError as exc:
                raise StoryError(f"Không nạp được VieNeu. Kiểm tra scripts/setup.ps1 -VieNeu. {exc}") from exc
            self.cleanup.callback(self.vieneu.close)
        if not any(voice_id == name for _, voice_id in self.vieneu.list_preset_voices()):
            raise StoryError(f"Giọng VieNeu {name} không có trong phiên bản đã cài.")
        audio = self.vieneu.infer(text.strip(), voice=name)
        if not len(audio):
            raise StoryError(f"Giọng VieNeu {name} tạo ra âm thanh rỗng.")
        self.vieneu.save(audio, destination)
