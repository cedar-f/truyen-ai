"""Imported or local speech, timeline alignment and FFmpeg export."""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import wave
from pathlib import Path

import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont, ImageOps

from .contracts import EMOTIONS, NARRATIVE_MODES
from .store import StoryError, digest, json_text, read_json, write_json
from .voices import (
    DEFAULT_VOICE, LOCAL_ORIGINS, VBEE_ORIGIN, VBEE_VOICE, VIENEU_VOICES, chosen_voice, local_speech, settings,
)
from .workflow import ChapterRun

RATE = 24000
FPS = 24
WIDTH, HEIGHT = 1280, 720
VIDEO_SIZES = {"720p": (WIDTH, HEIGHT), "1080p": (1920, 1080)}
SCENE_GAP = RATE // 3
MODE_COLORS = {"hien-tai": "#9AC5D2", "hoi-tuong": "#F4CC8E", "suy-nghi": "#CCD9B1"}


def ffmpeg_executable() -> str:
    return shutil.which("ffmpeg") or imageio_ffmpeg.get_ffmpeg_exe()


def ffmpeg(*arguments, cwd=None) -> None:
    command = [ffmpeg_executable(), "-hide_banner", "-loglevel", "error", "-nostdin", "-y", *map(str, arguments)]
    try:
        proc = subprocess.run(command, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              timeout=240, check=False, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise StoryError(f"FFmpeg gặp lỗi: {exc}") from exc
    if proc.returncode:
        raise StoryError("FFmpeg gặp lỗi:\n" + proc.stderr.decode("utf-8", errors="replace")[-2000:])


def load_audio(run: ChapterRun) -> dict:
    path = run.path / "audio.json"
    try:
        return read_json(path)
    except FileNotFoundError:
        return {}


def audio_lines(run: ChapterRun) -> list[dict]:
    return [line for scene in run.scenes(run.approved()) for line in scene["lines"]]


def voice_path(project: Path) -> Path:
    return project / ".runtime" / "voices" / f"{DEFAULT_VOICE}.onnx"


def match_audio(run: ChapterRun, audio: dict, line: dict) -> Path | None:
    record = audio.get(line["id"])
    if record and record["text_hash"] == digest(line["text"]) and record.get("speaker", line["speaker"]) == line["speaker"]:
        if (record["origin"].startswith(LOCAL_ORIGINS)
                and record.get("emotion", "tu-nhien") != line.get("emotion", "tu-nhien")):
            return None
        path = run.store.asset(record["file"])
        if path.is_file():
            return path
    return None


def pcm(path: Path) -> bytes:
    try:
        with wave.open(str(path), "rb") as stream:
            if (stream.getnchannels(), stream.getsampwidth(), stream.getframerate(), stream.getcomptype()) != (
                1, 2, RATE, "NONE"
            ):
                raise StoryError(f"Tệp tiếng không đúng PCM mono {RATE} Hz: {path}")
            data = stream.readframes(stream.getnframes())
    except (wave.Error, EOFError) as exc:
        raise StoryError(f"Không đọc được WAV {path}.") from exc
    if not data or len(data) % 2:
        raise StoryError(f"Tệp tiếng rỗng hoặc bị lỗi: {path}")
    return data


def convert_audio(source: Path, output: Path, tempo: float = 1.0) -> None:
    filters = () if tempo == 1.0 else ("-af", f"atempo={tempo:.6f}")
    ffmpeg("-i", source.resolve(), "-vn", *filters, "-ac", "1", "-ar", str(RATE), "-c:a", "pcm_s16le", output)
    pcm(output)


def _save_audio(run: ChapterRun, line: dict, source: Path, origin: str, audio: dict, tempo: float = 1.0) -> Path:
    source_bytes = source.read_bytes()
    if tempo != 1.0:
        source_bytes += f"\0tempo={tempo:.6f}".encode("ascii")
    source_hash = digest(source_bytes)[:12]
    text_hash = digest(line["text"])
    target = run.path / "audio" / f"{line['id']}-{text_hash[:8]}-{source_hash}.wav"
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        with tempfile.TemporaryDirectory(dir=target.parent, prefix="convert-") as temp:
            output = Path(temp) / "converted.wav"
            convert_audio(source, output, tempo)
            output.replace(target)
    audio[line["id"]] = {
        "text_hash": text_hash, "speaker": line["speaker"], "file": run.store.relative(target), "origin": origin,
    }
    if origin.startswith(LOCAL_ORIGINS):
        audio[line["id"]]["emotion"] = line.get("emotion", "tu-nhien")
    write_json(run.path / "audio.json", audio)
    return target


def import_audio(run: ChapterRun, line_id: str, source: Path, *, origin: str = "nhap-tep") -> Path:
    with run.store.lock(run.story_id):
        line = next((item for item in audio_lines(run) if item["id"] == line_id), None)
        if line is None:
            raise StoryError(f"Không tìm thấy lượt lời {line_id}.")
        return _save_audio(run, line, source, origin, load_audio(run))


def _vbee_job(run: ChapterRun, lines: list[dict]) -> dict:
    return {
        "version": 1, "story": run.story_id, "chapter": run.number, "voice": VBEE_VOICE,
        "lines": [
            {"id": line["id"], "speaker": line["speaker"], "text_hash": digest(line["text"]),
             "text_file": f"{line['id']}.txt", "audio_name": f"{line['id']}.mp3"}
            for line in lines
        ],
    }


def export_vbee(run: ChapterRun) -> Path:
    with run.store.lock(run.story_id):
        lines = audio_lines(run)
        job = _vbee_job(run, lines)
        folder = run.path / "vbee" / digest(json_text(job))[:12]
        folder.mkdir(parents=True, exist_ok=True)
        for line in lines:
            (folder / f"{line['id']}.txt").write_text(line["text"] + "\n", encoding="utf-8")
        write_json(folder / "job.json", job)
        return folder


def import_vbee(run: ChapterRun, folder: Path) -> int:
    with run.store.lock(run.story_id):
        lines = audio_lines(run)
        manifest = folder / "job.json"
        if not manifest.is_file() or read_json(manifest) != _vbee_job(run, lines):
            raise StoryError("Chọn thư mục bộ tệp Vbee của kịch bản đang duyệt. Nếu lời đọc đã sửa, xuất bộ tệp mới.")
        pending = []
        for line in lines:
            files = [folder / f"{line['id']}{ext}" for ext in (".mp3", ".wav")]
            matches = [file for file in files if file.is_file()]
            if len(matches) > 1:
                raise StoryError(f"Giữ một tệp MP3 hoặc WAV cho {line['id']}.")
            if matches:
                pending.append((line, matches[0]))
        if not pending:
            raise StoryError("Chưa có MP3 hoặc WAV mang tên lượt lời trong bộ tệp Vbee.")
        audio = load_audio(run)
        for line, source in pending:
            _save_audio(run, line, source, VBEE_ORIGIN, audio)
        return len(pending)


def preview(project: Path, voice_id: str, text: str, emotion: str, destination: Path) -> Path:
    """Write an audition WAV outside the chapter's audio manifest."""
    if destination.suffix.lower() != ".wav":
        raise StoryError("Mẫu nghe thử cần đường dẫn .wav.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent, prefix="preview-") as folder:
        raw = Path(folder) / "raw.wav"
        sample = Path(folder) / "sample.wav"
        with local_speech(project) as speech:
            speech.speak(voice_id, text, emotion, raw)
        tempo = 1 / EMOTIONS[emotion][1] if voice_id in VIENEU_VOICES else 1.0
        convert_audio(raw, sample, tempo)
        sample.replace(destination)
    return destination


def synthesize(run: ChapterRun, model: Path | None = None, log=print) -> int:
    explicit_model = model.resolve() if model else None
    if explicit_model and not explicit_model.is_file():
        raise StoryError(f"Không tìm thấy model {explicit_model}.")
    with run.store.lock(run.story_id):
        audio = load_audio(run)
        choices = settings(run.store, run.story_id)
        pending = []
        for line in audio_lines(run):
            current_origin = audio.get(line["id"], {}).get("origin", "")
            voice_id = explicit_model.stem if explicit_model else chosen_voice(choices, line["speaker"])
            engine = "vieneu" if explicit_model is None and voice_id in VIENEU_VOICES else "piper"
            desired_origin = f"{engine}:{voice_id}"
            if match_audio(run, audio, line) and (
                not current_origin.startswith(LOCAL_ORIGINS) or current_origin == desired_origin
            ):
                continue
            pending.append((line, voice_id, desired_origin))

        if not pending:
            return 0
        with local_speech(run.store.project) as speech, tempfile.TemporaryDirectory(dir=run.path, prefix="voice-") as temp:
            raw = Path(temp) / "utterance.wav"
            for line, voice_id, origin in pending:
                emotion = line.get("emotion", "tu-nhien")
                log(f"Đang đọc · {line['id']} · {line['speaker']} · {voice_id}")
                speech.speak(voice_id, line["text"], emotion, raw, explicit_model)
                tempo = 1 / EMOTIONS[emotion][1] if origin.startswith("vieneu:") else 1.0
                _save_audio(run, line, raw, origin, audio, tempo)
        return len(pending)


def timestamp(samples: int) -> str:
    millis = round(samples * 1000 / RATE)
    hours, millis = divmod(millis, 3_600_000)
    minutes, millis = divmod(millis, 60_000)
    seconds, millis = divmod(millis, 1_000)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d},{millis:03d}"


def labeled_frame(source: Path, mode: str, destination: Path, size=(WIDTH, HEIGHT)) -> Path:
    with Image.open(source) as original:
        image = ImageOps.pad(ImageOps.exif_transpose(original).convert("RGB"), size,
                             Image.Resampling.LANCZOS, color="#101820")
    try:
        font = ImageFont.truetype("arialbd.ttf", 27)
    except OSError:
        try:
            font = ImageFont.truetype("DejaVuSans-Bold.ttf", 27)
        except OSError as exc:
            raise StoryError("Cần phông Arial Bold hoặc DejaVu Sans Bold để vẽ nhãn lớp kể.") from exc
    label = NARRATIVE_MODES[mode]
    pen = ImageDraw.Draw(image)
    accent = MODE_COLORS[mode]
    box = (34, 25, 78 + round(pen.textlength(label, font=font)), 73)
    pen.rounded_rectangle(box, radius=10, fill="#101820", outline=accent, width=2)
    pen.text((55, 49), label, font=font, anchor="lm", fill="#FFF8EA")
    image.save(destination)
    return destination


def render(
    run: ChapterRun, log=print, *, hide_thought_labels: bool = False, hide_scene_labels: bool = False,
    publish: bool = True, resolution: str = "720p",
) -> dict:
    width, height = VIDEO_SIZES[resolution]
    with run.store.lock(run.story_id):
        plan = run.plan()
        pending = [job["id"] for job in run.image_jobs(plan)
                   if job["id"] not in plan.get("extra_reference_jobs", {}) and run.job_status(plan, job) != "Đã duyệt"]
        if pending:
            raise StoryError("Cần duyệt ảnh cho " + ", ".join(pending) + ".")
        audio = load_audio(run)
        lines = audio_lines(run)
        sounds = {line["id"]: match_audio(run, audio, line) for line in lines}
        missing = [tag for tag, file in sounds.items() if file is None]
        if missing:
            raise StoryError("Cần tạo hoặc nhập giọng cho " + ", ".join(missing) + ".")

        plan_hash, audio_hash = run.image_plan_hash(plan), digest(json_text(audio))
        modes = {scene.get("narrative_mode") for scene in plan["scenes"]} & NARRATIVE_MODES.keys()
        visible_modes = modes
        revision = "v3" if modes else "v2"
        if hide_scene_labels and modes:
            visible_modes = set()
            revision = "v3-hide-scene-labels"
        elif hide_thought_labels and "suy-nghi" in modes:
            visible_modes = modes - {"suy-nghi"}
            revision = "v3-hide-thought-labels"
        output_id = digest(f"{revision}:{width}:{height}:{FPS}:{plan_hash}:{audio_hash}")[:16]
        renders = run.path / "renders"
        renders.mkdir(parents=True, exist_ok=True)
        target = renders / output_id
        video, subtitles = target / "chuong.mp4", target / "chuong.srt"

        if not (video.is_file() and subtitles.is_file()):
            with tempfile.TemporaryDirectory(dir=renders, prefix="render-") as temporary:
                base = Path(temporary)
                clips, captions = [], []
                position = 0
                per_frame = RATE // FPS
                frame = base / "frame.png"
                with wave.open(str(base / "voice.wav"), "wb") as whole:
                    whole.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
                    for index, scene in enumerate(plan["scenes"], 1):
                        shot = run.job(plan, scene["scene_id"])
                        log(f"Đang ráp · {shot['id']} · {scene['title']}")
                        start = position
                        for line in scene["lines"]:
                            samples = pcm(sounds[line["id"]])
                            end = position + len(samples) // 2
                            label = " ".join(line["text"].split())
                            if line.get("kind") == "binh":
                                label = "Lời bình · " + label
                            captions.append(f"{len(captions)+1}\n{timestamp(position)} --> {timestamp(end)}\n{label}")
                            whole.writeframes(samples)
                            gap = round(RATE * line.get("pause_ms", 200) / 1000)
                            whole.writeframes(b"\0" * (gap * 2))
                            position = end + gap
                        length = position - start + SCENE_GAP
                        frames = (length + per_frame - 1) // per_frame
                        tail = start + frames * per_frame - position
                        whole.writeframes(b"\0" * (tail * 2))
                        position += tail
                        clip = f"scene-{index:03d}.mp4"
                        clips.append(f"file '{clip}'")
                        scaling = (
                            f"scale={width}:{height}:flags=lanczos:force_original_aspect_ratio=decrease:force_divisible_by=2,"
                            f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=0x101820,setsar=1"
                        )
                        source = run.store.asset(shot["file"])
                        mode = scene.get("narrative_mode")
                        if mode in visible_modes:
                            source = labeled_frame(source, mode, frame, (width, height))
                        ffmpeg("-loop", "1", "-framerate", str(FPS), "-i", source,
                               "-frames:v", str(frames), "-vf", scaling, "-an", "-pix_fmt", "yuv420p",
                               "-c:v", "libx264", "-preset", "veryfast", "-threads", "2", clip, cwd=base)
                (base / "list.txt").write_text("\n".join(clips) + "\n", encoding="ascii")
                (base / "chuong.srt").write_text("\n\n".join(captions) + "\n", encoding="utf-8")
                ffmpeg("-f", "concat", "-safe", "1", "-i", "list.txt", "-i", "voice.wav", "-i", "chuong.srt",
                       "-map", "0:v:0", "-map", "1:a:0", "-map", "2:s:0", "-c:v", "copy",
                       "-c:a", "aac", "-b:a", "128k", "-c:s", "mov_text", "-metadata:s:s:0", "language=vie",
                       "-disposition:s:0", "default", "-movflags", "+faststart", "chuong.mp4", cwd=base)
                target.mkdir(parents=True, exist_ok=True)
                os.replace(base / "chuong.mp4", video)
                os.replace(base / "chuong.srt", subtitles)

        result = {
            "video": run.store.relative(video), "subtitles": run.store.relative(subtitles),
            "plan_hash": plan_hash, "audio_hash": audio_hash,
            "scene_count": len(plan["scenes"]), "line_count": len(lines), "handoff": run.handoff(plan),
        }
        if publish:
            write_json(run.path / "published.json", result)
        return result
