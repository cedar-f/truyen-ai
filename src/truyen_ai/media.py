"""Imported or local speech, timeline alignment and FFmpeg export."""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import time
import wave
from pathlib import Path


import imageio_ffmpeg
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps, ImageStat

from . import action_direction, comic, environment
from .contracts import EMOTIONS, NARRATIVE_MODES
from .narration import caption_blocks, voice_text
from .store import StoryError, digest, json_text, read_json, write_json
from .voices import (
    DEFAULT_VOICE, LOCAL_ORIGINS, VBEE_ORIGIN, VBEE_VOICE, VIENEU_VOICES, chosen_voice, installed_models,
    local_speech, settings,
)
from .workflow import ChapterRun
from .work_control import check_cancelled
from .video_trash import hidden_videos

RATE = 24000
FPS = 24
WIDTH, HEIGHT = 1280, 720
VIDEO_SIZES = {"720p": (WIDTH, HEIGHT), "1080p": (1920, 1080)}
SCENE_GAP = RATE // 3
MODE_COLORS = {"hien-tai": "#9AC5D2", "hoi-tuong": "#F4CC8E", "suy-nghi": "#CCD9B1"}


class FFmpegExitError(StoryError):
    """FFmpeg ran and returned a failure for the supplied input."""


class VideoReviewError(StoryError):
    """The current render failed the publication check."""


def ffmpeg_executable() -> str:
    return shutil.which("ffmpeg") or imageio_ffmpeg.get_ffmpeg_exe()


def ffmpeg(*arguments, cwd=None, cancel=None) -> None:
    command = [ffmpeg_executable(), "-hide_banner", "-loglevel", "error", "-nostdin", "-y", *map(str, arguments)]
    check_cancelled(cancel)
    try:
        with subprocess.Popen(command, cwd=cwd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as proc:
            deadline = time.monotonic() + 240
            try:
                while True:
                    check_cancelled(cancel)
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        raise subprocess.TimeoutExpired(command, 240)
                    try:
                        _, stderr = proc.communicate(timeout=min(remaining, .25) if cancel is not None else remaining)
                        break
                    except subprocess.TimeoutExpired:
                        continue
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.communicate()
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise StoryError(f"FFmpeg gặp lỗi: {exc}") from exc
    check_cancelled(cancel)
    if proc.returncode:
        raise FFmpegExitError("FFmpeg gặp lỗi:\n" + stderr.decode("utf-8", errors="replace")[-2000:])


def video_review_key(run, candidate):
    stamps = []
    for field in ("video", "subtitles"):
        try:
            stat = run.store.asset(candidate[field]).stat()
        except FileNotFoundError:
            stamps.append(None)
        else:
            stamps.append((stat.st_size, stat.st_mtime_ns))
    return digest(json_text([candidate, stamps]))


def video_review_result(run, candidate):
    path = run.path / "studio" / "video-check.json"
    result = read_json(path) if path.is_file() else {}
    return result if result.get("key") == video_review_key(run, candidate) else {}


def full_frame(source, size):
    """Fit the complete artwork; extend mismatched edges without cropping the subject."""
    with Image.open(source) as original:
        image = ImageOps.exif_transpose(original).convert("RGB")
    inside = ImageOps.contain(image, size, Image.Resampling.LANCZOS)
    if inside.size == size:
        return inside
    backdrop = ImageOps.fit(image, size).filter(ImageFilter.GaussianBlur(max(size) / 35))
    backdrop.paste(inside, ((size[0] - inside.width) // 2, (size[1] - inside.height) // 2))
    return backdrop


def check_exported_frames(run, candidate, cancel):
    timeline = candidate.get("timeline")
    if not timeline or candidate.get("layout") != "plain":
        return
    with tempfile.TemporaryDirectory(prefix="studio-check-") as folder:
        points = "+".join(f"eq(n\\,{s['middle']})" for s in timeline)
        ffmpeg("-i", run.store.asset(candidate["video"]), "-vf", f"select={points},scale=192:108",
               "-fps_mode", "passthrough", Path(folder) / "%05d.png", cancel=cancel)
        for index, shot in enumerate(timeline, 1):
            snapshot = Path(folder) / f"{index:05d}.png"
            if not snapshot.is_file():
                raise FFmpegExitError("Thiếu khung trong video · " + shot["id"])
            expected = full_frame(run.store.asset(shot["file"]), (192, 108))
            with Image.open(snapshot) as actual:
                difference = ImageChops.difference(actual.convert("RGB"), expected)
            if max(ImageStat.Stat(difference).mean) > 22:
                raise FFmpegExitError("Hình trong MP4 lệch với ảnh được duyệt · " + shot["id"])


def slice_voice(samples, line):
    count = len(samples) // 2
    return samples[round(line.get("start", 0) * count) * 2:round(line.get("end", 1) * count) * 2]


def verify_video(run, candidate, job):
    key = video_review_key(run, candidate)
    previous = video_review_result(run, candidate)
    if previous:
        if previous["error"]:
            raise VideoReviewError(previous["error"])
        job.log("Dùng kết quả kiểm tra kỹ thuật của bản video này.")
        return key
    job.log("Kiểm tra hình, tiếng và phụ đề của MP4 trước khi bàn giao.")
    error = ""
    subtitles = run.store.asset(candidate["subtitles"])
    if not subtitles.is_file() or not subtitles.stat().st_size:
        error = "Tệp SRT của bản dựng bị thiếu hoặc rỗng. Chạy lại bước Dựng video."
    else:
        try:
            ffmpeg("-xerror", "-i", run.store.asset(candidate["video"]), "-map", "0:v:0", "-map", "0:a:0",
                   "-map", "0:s:0", "-c:s", "copy", "-f", "null", "-", cancel=job.cancel)
            check_exported_frames(run, candidate, job.cancel)
        except FFmpegExitError as exc:
            error = f"Bản dựng chưa qua kiểm tra kỹ thuật. Chạy lại bước Dựng video. {exc}"
    job.checkpoint()
    if video_review_key(run, candidate) != key:
        raise VideoReviewError("Tệp video hoặc phụ đề vừa thay đổi. Mở bản dựng hiện tại để kiểm tra.")
    write_json(run.path / "studio" / "video-check.json", {"key": key, "error": error})
    if error:
        raise VideoReviewError(error)
    return key


def load_audio(run: ChapterRun) -> dict:
    path = run.path / "audio.json"
    try:
        return read_json(path)
    except FileNotFoundError:
        return {}


def audio_lines(run: ChapterRun) -> list[dict]:
    return [line for scene in run.scenes(run.approved()) for line in scene["lines"]]


def voice_path(project: Path) -> Path | None:
    return installed_models(project).get(DEFAULT_VOICE)


def match_audio(run: ChapterRun, audio: dict, line: dict) -> Path | None:
    record = audio.get(line["id"])
    if record and record["text_hash"] == digest(line["text"]) and record.get("speaker", line["speaker"]) == line["speaker"]:
        if (record["origin"].startswith(LOCAL_ORIGINS)
                and record.get("emotion", "tu-nhien") != line.get("emotion", "tu-nhien")):
            return None
        if record.get("spoken_hash") and record["spoken_hash"] != digest(voice_text(run, line)):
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


def convert_audio(source: Path, output: Path, tempo: float = 1.0, *, cancel=None) -> None:
    filters = () if tempo == 1.0 else ("-af", f"atempo={tempo:.6f}")
    ffmpeg("-i", source.resolve(), "-vn", *filters, "-ac", "1", "-ar", str(RATE), "-c:a", "pcm_s16le", output, cancel=cancel)
    pcm(output)


def _prepare_audio(run: ChapterRun, line: dict, source: Path, tempo: float = 1.0, *, cancel=None) -> Path:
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
            convert_audio(source, output, tempo, cancel=cancel)
            output.replace(target)
    return target


def _record_audio(run, line, target, origin, audio):
    audio[line["id"]] = {"text_hash": digest(line["text"]), "speaker": line["speaker"],
                         "file": run.store.relative(target), "origin": origin}
    if origin.startswith(LOCAL_ORIGINS):
        audio[line["id"]]["emotion"] = line.get("emotion", "tu-nhien")
    if origin.startswith(LOCAL_ORIGINS) or origin == VBEE_ORIGIN:
        audio[line["id"]]["spoken_hash"] = digest(voice_text(run, line))
    write_json(run.path / "audio.json", audio)


def _save_audio(run: ChapterRun, line: dict, source: Path, origin: str, audio: dict, tempo: float = 1.0, *, cancel=None) -> Path:
    target = _prepare_audio(run, line, source, tempo, cancel=cancel)
    _record_audio(run, line, target, origin, audio)
    return target


def import_audio(run: ChapterRun, line_id: str, source: Path, *, origin: str = "nhap-tep") -> Path:
    with run.store.lock(run.story_id, timeout=3):
        line = next((item for item in audio_lines(run) if item["id"] == line_id), None)
        if line is None:
            raise StoryError(f"Không tìm thấy lượt lời {line_id}.")
        return _save_audio(run, line, source, origin, load_audio(run))


def _vbee_job(run: ChapterRun, lines: list[dict]) -> dict:
    return {
        "version": 1, "story": run.story_id, "chapter": run.number, "voice": VBEE_VOICE,
        "lines": [
            {"id": line["id"], "speaker": line["speaker"], "text_hash": digest(voice_text(run, line)),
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
            (folder / f"{line['id']}.txt").write_text(voice_text(run, line) + "\n", encoding="utf-8")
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


def preview(project: Path, voice_id: str, text: str, emotion: str, destination: Path, *, cancel=None) -> Path:
    """Write an audition WAV outside the chapter's audio manifest."""
    if destination.suffix.lower() != ".wav":
        raise StoryError("Mẫu nghe thử cần đường dẫn .wav.")
    check_cancelled(cancel)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent, prefix="preview-") as folder:
        raw = Path(folder) / "raw.wav"
        sample = Path(folder) / "sample.wav"
        with local_speech(project) as speech:
            speech.speak(voice_id, text, emotion, raw)
        tempo = 1 / EMOTIONS[emotion][1] if voice_id in VIENEU_VOICES else 1.0
        convert_audio(raw, sample, tempo, cancel=cancel)
        sample.replace(destination)
    return destination


def synthesize(run: ChapterRun, model: Path | None = None, log=print, *, cancel=None, progress=None, line_ids=None) -> int:
    explicit_model = model.resolve() if model else None
    if explicit_model and not explicit_model.is_file():
        raise StoryError(f"Không tìm thấy model {explicit_model}.")
    with run.store.lock(run.story_id, timeout=3):
        approved_hash = run.approved()["script_hash"]
        audio = load_audio(run)
        choices = settings(run.store, run.story_id)
        pending = []
        for line in audio_lines(run):
            if line_ids is not None and line["id"] not in line_ids:
                continue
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
    written = 0
    with local_speech(run.store.project) as speech, tempfile.TemporaryDirectory(dir=run.path, prefix="voice-") as temp:
        raw = Path(temp) / "utterance.wav"
        for index, (line, voice_id, origin) in enumerate(pending):
            check_cancelled(cancel)
            emotion = line.get("emotion", "tu-nhien")
            if progress:
                progress("voice", line["id"], index, len(pending))
            log(f"Đang đọc · {line['id']} · {line['speaker']} · {voice_id}")
            spoken = voice_text(run, line)
            speech.speak(voice_id, spoken, emotion, raw, explicit_model)
            check_cancelled(cancel)
            tempo = 1 / EMOTIONS[emotion][1] if origin.startswith("vieneu:") else 1.0
            target = _prepare_audio(run, line, raw, tempo, cancel=cancel)
            with run.store.lock(run.story_id, timeout=3):
                check_cancelled(cancel)
                if (run.approved()["script_hash"] != approved_hash
                        or voice_text(run, line) != spoken
                        or explicit_model is None and chosen_voice(settings(run.store, run.story_id), line["speaker"]) != voice_id):
                    raise StoryError("Kịch bản hoặc giọng đọc đã đổi. Chạy lại các lượt chưa có.")
                audio = load_audio(run)
                loaded = audio.get(line["id"], {})
                if not match_audio(run, audio, line) or loaded.get("origin") != origin and loaded.get("origin", "").startswith(LOCAL_ORIGINS):
                    _record_audio(run, line, target, origin, audio)
                    written += 1
            if progress:
                progress("voice", line["id"], index + 1, len(pending), saved=True)
    return written


def timestamp(samples: int) -> str:
    millis = round(samples * 1000 / RATE)
    hours, millis = divmod(millis, 3_600_000)
    minutes, millis = divmod(millis, 60_000)
    seconds, millis = divmod(millis, 1_000)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d},{millis:03d}"


def draw_scene_label(image: Image.Image, mode: str) -> None:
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


def labeled_frame(source: Path, mode: str, destination: Path, size=(WIDTH, HEIGHT)) -> Path:
    with Image.open(source) as original:
        image = ImageOps.pad(ImageOps.exif_transpose(original).convert("RGB"), size,
                             Image.Resampling.LANCZOS, color="#101820")
    draw_scene_label(image, mode)
    image.save(destination)
    return destination


def render_scene_labels(plan: dict, *, hide_thought_labels=False, hide_scene_labels=False) -> tuple[str, set]:
    modes = {scene.get("narrative_mode") for scene in plan["scenes"]} & NARRATIVE_MODES.keys()
    if hide_scene_labels and modes:
        return "v3-hide-scene-labels", set()
    if hide_thought_labels and "suy-nghi" in modes:
        return "v3-hide-thought-labels", modes - {"suy-nghi"}
    return ("v3" if modes else "v2"), modes


def render_output_id(plan_hash: str, audio_hash: str, labels: str, resolution: str, layout: str = "comic",
                     effects="auto") -> str:
    width, height = VIDEO_SIZES[resolution]
    if effects == "off":
        labels += ":no-motion"
    if layout == "comic":
        labels = f"{labels}:{comic.COMIC_VERSION}"
    return digest(f"{labels}:{width}:{height}:{FPS}:{plan_hash}:{audio_hash}")[:16]


def camera_effect(scene, width, height, frames, effects):
    """Restrained camera motion on selected beats. Keep the frame count and voice clock unchanged."""
    phase = scene.get("motion", {}).get("phase")
    if effects == "off" or frames < 6 or phase not in {"rush", "peak", "echo"}:
        return ""
    border = max(4, round(width / 160))
    if phase == "peak":
        # A damped displacement and one gentle lift, not a flashing loop.
        x = f"{border}*(1+0.9*exp(-n/3)*cos(n*2.2))"
        y = f"{border}*(1+0.6*exp(-n/3)*sin(n*2.2))"
        light = ",eq=brightness='0.065*exp(-n/2)':eval=frame"
    else:
        sign = 1 if phase == "rush" else -1
        x = f"{border}+{sign*border}*(1-n/{frames})"
        y, light = str(border), ""
    return (f",scale={width+2*border}:{height+2*border}:flags=lanczos,"
            f"crop={width}:{height}:'{x}':'{y}':exact=1,setsar=1" + light)


def action_lines(scenes):
    """Group cuts of a single spoken line without borrowing time from the next line."""
    groups = {}
    for scene in scenes:
        if len(scene["lines"]) != 1:
            continue
        line = scene["lines"][0]
        groups.setdefault(line["id"], []).append(scene)
    return {row["scene_id"]: (index, len(rows)) for rows in groups.values()
            if len(rows) > 1 and any(s.get("motion", {}).get("kind") in environment.ACTIVE for s in rows)
            for index, row in enumerate(rows)}


def action_cut(first, proposed, start, samples, line, index, count):
    """Protect reading time when the final voice is faster than the early estimate."""
    tick = RATE // FPS
    origin = start - round(samples * line["start"])
    end = origin + samples + round(RATE * line.get("pause_ms", 200) / 1000)
    available = round(end / tick) - first
    remaining = count - index
    floor = max(1, min(round(action_direction.MIN_HOLD * FPS), available // remaining))
    return max(first + floor, min(proposed, first + available - (remaining-1)*floor))


def render(
    run: ChapterRun, log=print, *, hide_thought_labels: bool = False, hide_scene_labels: bool = False,
    publish: bool = True, resolution: str = "720p", layout: str = "comic", cancel=None, progress=None, force=False,
    effects: str = "auto",
) -> dict:
    width, height = VIDEO_SIZES[resolution]
    with run.store.lock(run.story_id):
        plan = run.plan()
        directed = bool(plan.get("direction"))
        if directed:
            from .sequence_review import report, verify_coverage
            verify_coverage(run, plan)
            if not plan.get("continuity"):
                review = report(run, plan)
                if not review or review["issues"]:
                    raise StoryError("Cần kiểm định và xử lý lỗi liên kết hình trước khi dựng.")
        pending = run.pending_images(plan)
        if pending:
            raise StoryError("Cần duyệt ảnh cho " + ", ".join(pending) + ".")
        audio = load_audio(run)
        lines = audio_lines(run)
        sounds = {line["id"]: match_audio(run, audio, line) for line in lines}
        missing = [tag for tag, file in sounds.items() if file is None]
        if missing:
            raise StoryError("Cần tạo hoặc nhập giọng cho " + ", ".join(missing) + ".")

        plan_hash, audio_hash = run.image_plan_hash(plan), digest(json_text(audio))
        from . import reader
        original_plan = plan
        plan = reader.project(plan)
        if directed:
            verify_coverage(run,plan)
        labels, visible_modes = render_scene_labels(
            plan, hide_thought_labels=hide_thought_labels, hide_scene_labels=hide_scene_labels,
        )
        output_id = render_output_id(plan_hash, audio_hash, labels, resolution, layout, effects)
        if f"{run.number}:{output_id}" in hidden_videos(run.store, run.story_id):
            raise StoryError("Bản video này đang ở Thùng rác. Khôi phục để dùng lại.")
        renders = run.path / "renders"
        renders.mkdir(parents=True, exist_ok=True)
        target = renders / output_id
        video, subtitles = target / "chuong.mp4", target / "chuong.srt"

        manifest_path = target / "timeline.json"
        if force or not (video.is_file() and subtitles.is_file()) or directed and not manifest_path.is_file():
            with tempfile.TemporaryDirectory(dir=renders, prefix="render-") as temporary:
                base = Path(temporary)
                clips, captions = [], []
                position = 0
                timeline = []
                per_frame = RATE // FPS
                frame = base / "frame.png"
                pages = {}
                sources = {}
                timed = action_lines(plan["scenes"]) if directed else {}
                if layout == "comic":
                    for page in comic.page_groups(plan):
                        for scene in page:
                            key = scene["scene_id"]
                            pages[key] = page
                            sources[key] = run.store.asset(run.job(plan, key)["file"])
                with wave.open(str(base / "voice.wav"), "wb") as whole:
                    whole.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
                    for index, scene in enumerate(plan["scenes"], 1):
                        check_cancelled(cancel)
                        shot = run.job(plan, scene["scene_id"])
                        if progress:
                            progress("render", shot["id"], index - 1, len(plan["scenes"]))
                        log(f"Đang ráp · {shot['id']} · {scene['title']}")
                        start = position
                        turns = []
                        for line in scene["lines"]:
                            audio_data = pcm(sounds[line["id"]])
                            samples = slice_voice(audio_data, line)
                            end = position + len(samples) // 2
                            turns.append((position - start, end - start, line))
                            label = " ".join(line["text"].split())
                            if line.get("kind") == "binh":
                                label = "Lời bình · " + label
                            blocks = caption_blocks(label)
                            gap = round(RATE * line.get("pause_ms", 200) / 1000) if line.get("end", 1) == 1 else 0
                            total = sum(map(len, blocks))
                            available = end - position + min(gap, RATE // 3)
                            offset = 0
                            for block in blocks:
                                start_caption = position + available * offset // total
                                offset += len(block)
                                end_caption = position + available * offset // total
                                captions.append(f"{len(captions)+1}\n{timestamp(start_caption)} --> {timestamp(end_caption)}\n{block}")
                            whole.writeframes(samples)
                            whole.writeframes(b"\0" * (gap * 2))
                            position = end + gap
                        boundary = (not directed or index == len(plan["scenes"]) or
                                    plan["scenes"][index]["source_scene_id"] != scene["source_scene_id"])
                        first = timeline[-1]["end"] if timeline else 0
                        limit = (position + SCENE_GAP + per_frame - 1) // per_frame if boundary else round(position / per_frame)
                        if shot["id"] in timed and line.get("end", 1) < 1 and not boundary:
                            limit = action_cut(first, limit, start, len(audio_data)//2, line, *timed[shot["id"]])
                        frames = max(1, limit - first)
                        timeline.append(dict(id=shot["id"], file=shot["file"], middle=first + frames // 2, end=first + frames))
                        tail = (first + frames) * per_frame - position if boundary else 0
                        whole.writeframes(b"\0" * (tail * 2))
                        position += tail
                        clip = f"scene-{index:03d}.mp4"
                        clips.append(f"file '{clip}'")
                        mode = scene.get("narrative_mode")
                        if layout == "comic":
                            caption = (lambda image: draw_scene_label(image, mode)) if mode in visible_modes else None
                            manifest = comic.frame_manifest(
                                base / f"frames-{index:03d}", pages[shot["id"]], scene, sources, (width, height),
                                turns, frames, per_frame, FPS, caption=caption, cancel=cancel,
                            )
                            visual = ("-f", "concat", "-safe", "0", "-i", manifest)
                            scaling = f"fps={FPS},setsar=1"
                        else:
                            source = run.store.asset(shot["file"])
                            if directed:
                                image = full_frame(source, (width, height))
                                if mode in visible_modes:
                                    draw_scene_label(image, mode)
                                image.save(frame)
                                source = frame
                            elif mode in visible_modes:
                                source = labeled_frame(source, mode, frame, (width, height))
                            visual = ("-loop", "1", "-framerate", str(FPS), "-i", source)
                            scaling = (
                                f"scale={width}:{height}:flags=lanczos:force_original_aspect_ratio=decrease:force_divisible_by=2,"
                                f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=0x101820,setsar=1"
                            )
                        scaling += camera_effect(scene, width, height, frames, effects)
                        ffmpeg(*visual,
                               "-frames:v", str(frames), "-vf", scaling, "-an", "-pix_fmt", "yuv420p",
                               "-c:v", "libx264", "-preset", "veryfast", "-threads", "2", clip, cwd=base, cancel=cancel)
                        if progress:
                            progress("render", "", index, len(plan["scenes"]))
                (base / "list.txt").write_text("\n".join(clips) + "\n", encoding="ascii")
                (base / "chuong.srt").write_text("\n\n".join(captions) + "\n", encoding="utf-8")
                ffmpeg("-f", "concat", "-safe", "1", "-i", "list.txt", "-i", "voice.wav", "-i", "chuong.srt",
                       "-map", "0:v:0", "-map", "1:a:0", "-map", "2:s:0", "-c:v", "copy",
                       "-c:a", "aac", "-b:a", "128k", "-c:s", "mov_text", "-metadata:s:s:0", "language=vie",
                       "-disposition:s:0", "0" if layout == "comic" else "default",
                       "-movflags", "+faststart", "chuong.mp4", cwd=base, cancel=cancel)
                target.mkdir(parents=True, exist_ok=True)
                os.replace(base / "chuong.mp4", video)
                os.replace(base / "chuong.srt", subtitles)
                if directed:
                    write_json(manifest_path, timeline)

        result = {
            "video": run.store.relative(video), "subtitles": run.store.relative(subtitles),
            "plan_hash": plan_hash, "audio_hash": audio_hash, "script_hash": plan["script_hash"],
            "scene_count": len(plan["scenes"]), "line_count": len(lines), "handoff": run.handoff(original_plan), "layout": layout,
        }
        if directed:
            result["timeline"] = read_json(manifest_path)
        if publish:
            write_json(run.path / "published.json", result)
        return result
