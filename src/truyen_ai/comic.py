"""Compose episode artwork and timed Vietnamese dialogue into comic pages."""
from __future__ import annotations

import math
import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache
from itertools import groupby
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

from .design_library import inferred_panel
from .store import StoryError, character_key, slug
from .work_control import check_cancelled


COMIC_VERSION = "comic-v4"
SHOW_BALLOONS = False
PAPER = "#D8CBB6"
INK = "#27252A"
QUIET = re.compile(r"\b(?:nói khẽ|nói nhỏ|rất khẽ|thì thầm|hạ giọng|lẩm bẩm|thì thào|nhỏ giọng)\b")
LOUD = re.compile(r"\b(?:quát|hét|gầm lên|rống lên|bật tiếng|thét|gọi lớn)\b")
INNER = re.compile(r"\b(?:độc thoại nội tâm|thầm nghĩ|nghĩ thầm|tự nhủ|trong ý nghĩ)\b")
SOFT_MOOD = re.compile(r"\b(?:thở dài|chùng giọng|cúi mắt|nén giọng)\b")


def page_groups(plan: dict) -> list[list[dict]]:
    jobs = {job["id"]: job for job in plan["jobs"] if job["kind"] == "shot"}

    def continuity(scene):
        location = slug(scene.get("location", ""))
        motion = scene.get("motion", {})
        presentation = motion.get("presentation", "page")
        if presentation in ("full", "splash", "rapid"):
            return scene["scene_id"],
        if not location or location.startswith(("khung-chu", "khong-ro", "chua-xac-dinh", "dia-diem-chua")):
            return scene["scene_id"],
        return (location, scene.get("timeline"), scene.get("narrative_mode") or "hien-tai",
                jobs[scene["scene_id"]].get("group"), presentation)

    pages = []
    for _, consecutive in groupby(plan["scenes"], key=continuity):
        scenes = list(consecutive)
        while scenes:
            pair = scenes[0].get("motion", {}).get("presentation") in {"diagonal", "split"}
            count = 2 if pair or len(scenes) == 4 else 3
            pages.append(scenes[:count])
            scenes = scenes[count:]
    return pages


def balloon_style(scene: dict, line: dict, cue: str = "") -> str | None:
    kind = line.get("kind")
    speaker = line.get("speaker", "")
    role = slug(speaker)
    actor_in_frame = character_key(speaker) in {character_key(person["name"]) for person in scene.get("cast", [])}
    direction = scene.get("shot", "").lower()
    # A narrator can introduce private thoughts, which the character then voices as kind=ke.
    if kind == "ke" and role and not role.startswith("nguoi-ke") and actor_in_frame:
        if scene.get("narrative_mode") == "suy-nghi" and INNER.search(direction + " " + cue.lower()):
            return "thought"
    if kind != "thoai":
        return None
    if scene.get("narrative_mode") == "suy-nghi" and (
        INNER.search(direction + " " + cue.lower()) or not actor_in_frame and role != "giong-noi-ngoai-khung"
    ):
        return "thought"
    phrase = line["text"].strip()
    cue = cue.lower()
    quoted_in_direction = f"«{phrase.lower()}»" in direction
    emotion = line.get("emotion")
    if LOUD.search(cue) or (LOUD.search(direction) and (phrase.endswith("!") or quoted_in_direction)):
        return "loud"
    if QUIET.search(cue) or (
        QUIET.search(direction) and (emotion == "tram-lang" or quoted_in_direction)
    ) or (emotion == "tram-lang" and SOFT_MOOD.search(direction + " " + cue)):
        return "quiet"
    if phrase.endswith("!") and (len(phrase) < 35 or emotion == "cang-thang"):
        return "loud"
    return "speech"


@lru_cache(maxsize=64)
def _font(size: int, bold: bool = False):
    name = "arialbd.ttf" if bold else "arial.ttf"
    fonts = (name, "segoeuib.ttf" if bold else "segoeui.ttf",
             "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf")
    for filename in fonts:
        try:
            return ImageFont.truetype(filename, size)
        except OSError:
            continue
    raise StoryError("Cần phông Arial, Segoe UI hoặc DejaVu Sans để vẽ lời thoại tiếng Việt.")


def _wrap(text, font, width):
    rows, words = [], []
    for word in text.split():
        if words and font.getlength(" ".join([*words, word])) > width:
            rows.append(" ".join(words))
            words = []
        if font.getlength(word) > width:
            prefix = ""
            for letter in word:
                if prefix and font.getlength(prefix + letter) > width:
                    rows.append(prefix)
                    prefix = ""
                prefix += letter
            word = prefix
        words.append(word)
    if words:
        rows.append(" ".join(words))
    return rows


def page_boxes(scenes, size, margin, gutter, bottom):
    width, _ = size
    right = width - margin
    roles = [row.get("panel_role") or inferred_panel(row.get("shot", "")) for row in scenes]
    if len(scenes) == 3 and roles[0] == "wide":
        y = margin + round((bottom - margin) * .57)
        x = width // 2
        return [(margin, margin, right, y - gutter // 2),
                (margin, y + gutter // 2, x - gutter // 2, bottom),
                (x + gutter // 2, y + gutter // 2, right, bottom)]
    if len(scenes) == 3 and roles[-1] == "wide":
        y = margin + round((bottom - margin) * .43)
        x = width // 2
        return [(margin, margin, x - gutter // 2, y - gutter // 2),
                (x + gutter // 2, margin, right, y - gutter // 2),
                (margin, y + gutter // 2, right, bottom)]
    if len(scenes) == 2:
        fraction = .65 if roles[0] == "wide" else .35 if roles[1] == "wide" else .50
        middle = round(width * fraction)
        return [(margin, margin, middle - gutter // 2, bottom),
                (middle + gutter // 2, margin, right, bottom)]
    middle, split = round(width * .55), (margin + bottom) // 2
    return [(margin, margin, middle - gutter // 2, bottom),
            (middle + gutter // 2, margin, right, split - gutter // 2),
            (middle + gutter // 2, split + gutter // 2, right, bottom)]


def _paired_page(scenes, sources, active, size, diagonal):
    """Two wide views. Separate them along the gutter so both subjects remain in view."""
    width, height = size
    page = Image.new("RGB", size, INK)
    slope = round(height * .065) if diagonal else 0
    line = max(2, height // 190)
    middle = height // 2
    for i, scene in enumerate(scenes):
        tag = scene["scene_id"]
        box = (0, 0, width, middle + slope) if i == 0 else (0, middle-slope, width, height)
        with Image.open(sources[tag]) as source:
            panel = ImageOps.exif_transpose(source).convert("RGB")
            span = (width, box[3] - box[1])
            # Fit the complete illustration inside the narrowest part. Extend the sides as ink washes.
            from PIL import ImageFilter
            base = ImageOps.fit(panel, span).filter(ImageFilter.GaussianBlur(height / 50))
            base = Image.blend(base, Image.new("RGB", span, INK), .44)
            scale = ImageOps.contain(panel, (width, max(1, middle-slope-line)), Image.Resampling.LANCZOS)
            offset = round(width*(.42 if not i else .58)-scale.width/2)
            base.paste(scale, (min(width-scale.width,max(0,offset)), 0 if not i else span[1]-scale.height))
        if tag != active:
            base = Image.blend(base, Image.new("RGB", span, INK), .52)
        else:
            active_box = box
        mask = Image.new("L", span)
        shape = ([(0,0),(width,0),(width,middle-slope),(0,middle+slope)] if i == 0 else
                 [(0,slope*2),(width,0),(width,span[1]),(0,span[1])])
        ImageDraw.Draw(mask).polygon(shape,fill=255)
        page.paste(base, box[:2], mask)
    draw = ImageDraw.Draw(page)
    for color, weight in ((INK,line*3), (PAPER,line)):
        draw.line([(0,middle+slope),(width,middle-slope)],fill=color,width=weight)
    return page, active_box


def _comic_base(scenes, sources, active, size, dialogue_height):
    width, height = size
    unit = height / 720
    layout = scenes[0].get("motion", {}).get("presentation")
    if len(scenes) == 2 and not dialogue_height and layout in ("diagonal", "split"):
        return _paired_page(scenes, sources, active, size, layout == "diagonal")
    if len(scenes) == 1 and not dialogue_height:
        with Image.open(sources[active]) as art:
            image = ImageOps.pad(ImageOps.exif_transpose(art).convert("RGB"), size,
                                 Image.Resampling.LANCZOS, color="#101820")
        return image, (0, 0, width, height)

    margin, gutter = round((16 if dialogue_height else 22) * unit), round(14 * unit)
    right = width - margin
    bottom = height - dialogue_height - margin
    if len(scenes) == 1:
        with Image.open(sources[active]) as original:
            art = ImageOps.contain(ImageOps.exif_transpose(original).convert("RGB"),
                                   (right - margin, bottom - margin), Image.Resampling.LANCZOS)
        x, y = (width - art.width) // 2, (margin + bottom - art.height) // 2
        box = (x, y, x + art.width, y + art.height)
        image = Image.new("RGB", size, PAPER)
        border = round(3 * unit)
        ImageDraw.Draw(image).rectangle((x - border, y - border, box[2] + border - 1, box[3] + border - 1), fill=INK)
        image.paste(art, (x, y))
        return image, box

    boxes = page_boxes(scenes, size, margin, gutter, bottom)
    image = Image.new("RGB", size, PAPER)
    pen = ImageDraw.Draw(image)
    active_box = boxes[0]
    for scene, box in zip(scenes, boxes):
        tag = scene["scene_id"]
        x, y, x_end, y_end = box
        span = (x_end - x, y_end - y)
        with Image.open(sources[tag]) as original:
            original = ImageOps.exif_transpose(original).convert("RGB")
            # Keep every actor and the full composition of wide shots when fitting a panel.
            if scene.get("panel_role") == "wide" or len(scene.get("cast", [])) > 1 or re.search(
                r"\b(?:toàn cảnh|toàn thân|sau vai|qua vai|over.the.shoulder)\b", scene.get("shot", "").lower()
            ):
                panel = ImageOps.pad(original, span, Image.Resampling.LANCZOS, color="#25262C")
            else:
                panel = ImageOps.fit(original, span, Image.Resampling.LANCZOS, centering=(0.5, 0.38))
        if tag != active:
            panel = Image.blend(panel, Image.new("RGB", span, "#171B26"), 0.29)
        else:
            active_box = box
        border = max(1, round((4 if tag == active else 2) * unit))
        pen.rectangle((x - border, y - border, x_end + border - 1, y_end + border - 1),
                      fill=INK if tag == active else "#74695E")
        image.paste(panel, (x, y))
    return image, active_box


@dataclass(frozen=True)
class _Balloon:
    rows: list[str]
    font: ImageFont.FreeTypeFont
    style: str
    speaker: str
    pointed: bool

    @property
    def line_height(self):
        return round(self.font.size * 1.23)

    def body_height(self, unit):
        return self.line_height * len(self.rows) + round((24 + (21 if self.speaker else 0)) * unit)

    def tail_height(self, unit):
        return round({"thought": 38, "speech": 23, "loud": 29, "quiet": 0}[self.style] * unit) if self.pointed else 0


def _scene_balloons(scene, size):
    width, height = size
    unit = height / 720
    cast = {character_key(person["name"]) for person in scene.get("cast", [])}
    max_width = width - round(176 * unit)
    result, last_cue = [], ""
    for line in scene["lines"]:
        style = balloon_style(scene, line, last_cue)
        last_cue = line["text"] if line.get("kind") == "ke" else ""
        phrase = unicodedata.normalize("NFC", line["text"]).strip()
        if style is None or not phrase:
            result.append([])
            continue
        name = " ".join(unicodedata.normalize("NFC", line.get("speaker", "")).split())
        pointed = cast == {character_key(name)}
        credit = "" if pointed else name
        if credit:
            name_rows = _wrap(credit, _font(round(17 * unit), True), max_width - round(20 * unit))
            credit = name_rows[0] + ("…" if len(name_rows) > 1 else "")
        for points in range(28 if style != "quiet" else 26, 23, -2):
            font = _font(round(points * unit), style == "loud")
            rows = _wrap(phrase, font, max_width)
            if len(rows) <= 2:
                break
        result.append([_Balloon(rows[row:row + 3], font, style, credit, pointed) for row in range(0, len(rows), 3)])
    return result


def _balloon(page, dialogue_height, block, active_box):
    # The dialogue layer has its own canvas, so no stroke or tail can reach the art.
    width, height = page.size
    unit = height / 720
    dialogue = Image.new("RGB", (width, dialogue_height), PAPER)
    pen = ImageDraw.Draw(dialogue)
    text, font, style = block.rows, block.font, block.style
    speaker, pointed = block.speaker, block.pointed
    pad = round((48 if style in {"thought", "loud"} else 28) * unit)
    line_height = block.line_height
    name_font = _font(round(17 * unit), True)
    name_height = round(21 * unit) if speaker else 0
    inner_width = max(round(pen.textlength(row, font=font)) for row in text)
    if speaker:
        inner_width = max(inner_width, round(pen.textlength(speaker, font=name_font)))
    bw = max(round(142 * unit), inner_width + 2 * pad)
    bh = block.body_height(unit)
    x0, _, x1, _ = active_box
    target = (x0 + x1) // 2
    margin = round(38 * unit)
    left = max(margin, min(target - bw // 2, width - margin - bw))
    right = left + bw
    top = (dialogue_height - bh + block.tail_height(unit)) // 2
    box = (left, top, right, top + bh)
    middle = (left + right) // 2
    tail_x = max(left + round(38 * unit), min(target, right - round(38 * unit)))
    stroke = max(2, round((3 if style == "loud" else 2) * unit))
    fill = {"thought": "#F0F3EC", "quiet": "#F8F5E9", "loud": "#FFF0D3", "speech": "#FFF8E9"}[style]
    if style in {"loud", "thought"}:
        points = []
        steps = 44 if style == "loud" else 220
        for index in range(steps):
            angle = math.tau * index / steps
            # Saw teeth for a shout and rounded lobes for a thought.
            radius = 1 - (0.10 if index % 2 else 0) if style == "loud" else 0.957 + 0.043 * math.cos(14 * angle)
            cosine, sine = math.cos(angle), math.sin(angle)
            points.append((middle + math.copysign(abs(cosine) ** 0.48, cosine) * bw / 2 * radius,
                           top + bh / 2 + math.copysign(abs(sine) ** 0.48, sine) * bh / 2 * radius))
        pen.polygon(points, fill=fill, outline=INK, width=stroke)
        if style == "thought" and pointed:
            for distance, radius in ((28, 5), (15, 8)):
                d, r = round(distance * unit), round(radius * unit)
                pen.ellipse((tail_x - d - r, top - d - r, tail_x - d + r, top - d + r),
                            fill=fill, outline=INK, width=stroke)
    else:
        radius = round(21 * unit)
        pen.rounded_rectangle(box, radius=radius, fill=fill, outline=None if style == "quiet" else INK, width=stroke)
        if style == "quiet":
            for y in (top, top + bh):
                for x in range(left + radius, right - radius, max(1, round(13 * unit))):
                    pen.line((x, y, min(x + round(7 * unit), right - radius), y), fill=INK, width=stroke)
            for x in (left, right):
                for y in range(top + radius, top + bh - radius, max(1, round(13 * unit))):
                    pen.line((x, y, x, min(y + round(7 * unit), top + bh - radius)), fill=INK, width=stroke)
            for x, y, start in ((left, top, 180), (right - 2 * radius, top, 270),
                                (right - 2 * radius, top + bh - 2 * radius, 0),
                                (left, top + bh - 2 * radius, 90)):
                for angle in range(start, start + 90, 30):
                    pen.arc((x, y, x + 2 * radius, y + 2 * radius), angle, angle + 16, fill=INK, width=stroke)
    if pointed and style in {"speech", "loud"}:
        tip = (tail_x - round(14 * unit), top - round((29 if style == "loud" else 23) * unit))
        ends = ((tail_x - round(23 * unit), top + stroke * 2),
                (tail_x + round(10 * unit), top + stroke * 2))
        pen.polygon((ends[0], tip, ends[1]), fill=fill)
        pen.line((ends[0], tip, ends[1]), fill=INK, width=stroke, joint="curve")
    y = top + (bh - line_height * len(text) - name_height) // 2
    if speaker:
        pen.text((middle, y), speaker, anchor="mt", font=name_font, fill="#675642")
        y += name_height
    for row in text:
        pen.text((middle, y + (line_height - font.size) // 2), row, anchor="mt", font=font, fill=INK,
                 stroke_width=0)
        y += line_height
    image = page.copy()
    image.paste(dialogue, (0, height - dialogue_height))
    return image


def frame_manifest(directory: Path, page, scene, sources, size, turns, frames, per_frame, fps,
                   *, caption=None, cancel=None, show_balloons=SHOW_BALLOONS) -> Path:
    """Write stills and a frame-aligned concat manifest for one scene."""
    directory.mkdir()
    active = scene["scene_id"]
    unit = size[1] / 720
    page_balloons = {panel["scene_id"]: _scene_balloons(panel, size) for panel in page} if show_balloons else {}
    dialogue_height = max((block.body_height(unit) + block.tail_height(unit) + round(16 * unit)
                          for lines in page_balloons.values() for chunks in lines for block in chunks), default=0)
    dialogue_height = (dialogue_height + 7) // 8 * 8
    image, active_box = _comic_base(page, sources, active, size, dialogue_height)
    if caption:
        caption(image)
    image.save(directory / "base.jpg", quality=95, subsampling=0)
    stills, cursor = [], 0

    def add(name, duration):
        if duration <= 0:
            return
        if stills and stills[-1][0] == name:
            stills[-1] = (name, stills[-1][1] + duration)
        else:
            stills.append((name, duration))

    for index, ((start, end, _), chunks) in enumerate(zip(turns, page_balloons.get(active, []))):
        check_cancelled(cancel)
        if not chunks:
            continue
        next_start = turns[index + 1][0] if index + 1 < len(turns) else frames * per_frame
        start_frame = min(frames, (start + per_frame - 1) // per_frame)
        end_frame = min(frames, (min(next_start, end + fps * per_frame // 5) + per_frame - 1) // per_frame)
        duration = end_frame - start_frame
        if duration <= 0:
            continue
        add("base.jpg", start_frame - cursor)
        weights = [sum(map(len, chunk.rows)) for chunk in chunks]
        weight = sum(weights)
        consumed = elapsed = 0
        for part, chunk in enumerate(chunks):
            consumed += weights[part]
            until = round(duration * consumed / weight)
            if until > elapsed:
                file = f"turn-{index:03d}-{part:02d}.jpg"
                balloon = _balloon(image, dialogue_height, chunk, active_box)
                balloon.save(directory / file, quality=95, subsampling=0)
                add(file, until - elapsed)
                elapsed = until
        cursor = end_frame

    add("base.jpg", frames - cursor)
    manifest = directory / "frames.txt"
    lines = ["ffconcat version 1.0"]
    for name, count in stills:
        lines.extend((f"file '{name}'", f"option framerate {fps}", f"duration {count / fps:.9f}"))
    lines.extend((f"file '{stills[-1][0]}'", f"option framerate {fps}"))
    manifest.write_text("\n".join(lines) + "\n", encoding="ascii")
    return manifest
