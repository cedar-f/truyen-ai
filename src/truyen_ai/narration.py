"""Keep Vietnamese speech text independent of the written subtitles."""
import re
from textwrap import wrap

from .visual_prompts import language_profile

NUMBERS = ("không", "một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín")


def number_words(value):
    if value < 10:
        return NUMBERS[value]
    if value >= 1000:
        thousands, rest = divmod(value, 1000)
        tail = "" if not rest else " " + ("không trăm " if rest < 100 else "")
        if 0 < rest < 10:
            tail += "lẻ "
        return number_words(thousands) + " nghìn" + (tail + number_words(rest) if rest else "")
    if value >= 100:
        hundreds, rest = divmod(value, 100)
        tail = "" if not rest else (" lẻ " if rest < 10 else " ") + number_words(rest)
        return NUMBERS[hundreds] + " trăm" + tail
    tens, ones = divmod(value, 10)
    tens_text = "mười" if tens == 1 else NUMBERS[tens] + " mươi"
    suffix = {1: "mốt", 5: "lăm"}.get(ones, NUMBERS[ones]) if tens > 1 else "lăm" if ones == 5 else NUMBERS[ones]
    return tens_text + (" " + suffix if ones else "")


def voice_text(run, line, profile=None):
    profile = language_profile(run.store.story_dir(run.story_id)) if profile is None else profile
    source = line.get("tts_text_vi") or line["text"]
    value = re.sub(r"\[[^\]\n]*\]|\([^()\n]*\)", "", source)
    value = re.sub(r"[*_#`]", "", value)
    for key, pronunciation in sorted(profile.get("pronunciation_vi", {}).items(), key=lambda pair: -len(pair[0])):
        value = re.sub(r"(?<!\w)" + re.escape(key) + r"(?!\w)", lambda _: pronunciation, value, flags=re.I)

    def digits(match):
        raw = match[0]
        return " ".join(NUMBERS[int(digit)] for digit in raw) if raw.startswith("0") else number_words(int(raw))

    value = re.sub(r"(?<!\w)(?<!\d[.,])\d{1,6}(?!\w|[.,]\d)", digits, value)
    return " ".join(value.split()) or line["text"]


def caption_blocks(text):
    lines = wrap(" ".join(text.split()), width=46, break_on_hyphens=False)
    return ["\n".join(lines[index:index + 2]) for index in range(0, len(lines), 2)]
