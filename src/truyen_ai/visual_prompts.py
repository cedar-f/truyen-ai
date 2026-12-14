"""Series language, pronunciation and drawing preferences."""
import re

from .store import StoryError, read_json, write_json

VI_MARKS = re.compile(r"[ăâđêôơưĂÂĐÊÔƠƯàáãèéìíòóõùúýÀÁÃÈÉÌÍÒÓÕÙÚÝ\u1ea0-\u1ef9]")

# Descriptions may contain an inline exclusion or a pasted attachment row.
# A negative clause runs to the next sentence, semicolon or line break.
_PROTECTED = re.compile(
    r"(^[^\r\n]*\.(?:png|jpe?g|webp)\b[^\r\n]*|"
    r"\b(?:no|not|never|without|avoid|omit|exclude|don't|negative prompt|"
    r"(?<!ngộ )không(?!\s+gian\b)|tránh|đừng|loại bỏ|bỏ|cấm)\b[^.!?;\r\n]*[.!?;]*[ \t]*|[\r\n]+)",
    re.IGNORECASE | re.MULTILINE,
)


def _banned_terms(language):
    """Retain first spelling and order, including for older saved profiles."""
    unique = {}
    for entry in language.get("banned_terms_in_positive", []):
        term = " ".join(entry.split())
        if term:
            unique.setdefault(term.casefold(), term)
    return list(unique.values())


def filter_positive(text: str, language: dict) -> str:
    """Filter descriptive fields only, before appending instructions and references."""
    terms = _banned_terms(language)
    if not terms or not text:
        return text
    # Longest first so banning "3D" and "3D render" removes the entire phrase.
    alternatives = (re.escape(term).replace(r"\ ", r"[ \t]+") for term in sorted(terms, key=len, reverse=True))
    banned = re.compile(r"(?<![\w\u0300-\u036f])(?:" + "|".join(alternatives) + r")(?![\w\u0300-\u036f])", re.I)
    parts = _PROTECTED.split(text)
    for i in range(0, len(parts), 2):
        clean, count = banned.subn("", parts[i])
        if not count:
            continue
        clean = re.sub(r"\([ \t]*\)|\[[ \t]*\]", "", clean)
        clean = re.sub(r"[,;][ \t]*(?=[,;.!?])|^[ \t,;.!?]+", "", clean)
        clean = re.sub(r"(?<=[.!?])[ \t]+[,;.!?]+", "", clean)
        clean = re.sub(r"[ \t]+(?=[,;.!?])", "", clean)
        if i + 1 == len(parts) or parts[i + 1].startswith(("\n", "\r")):
            clean = clean.rstrip(" \t,;-")
        parts[i] = re.sub(r"[ \t]{2,}", " ", clean) if re.search(r"\w", clean) else ""
    result = "".join(parts)
    return result if result == text or result.strip() else ""


def series_negative(language: dict) -> str:
    """Keep the original exclusions and explicitly list any additional banned terms."""
    original = language.get("canonical_negative_en", "").strip()
    listed = {" ".join(item.split()).casefold() for item in re.split(r"[,;\r\n]", original)}
    extra = ", ".join(term for term in _banned_terms(language) if term.casefold() not in listed)
    return "\n".join(part for part in (original, extra) if part)


def series_path(folder):
    return folder / "studio" / "series-language.json"


def language_profile(folder):
    path = series_path(folder)
    return read_json(path) if path.is_file() else {}


def save_language_profile(folder, value):
    if not isinstance(value, dict):
        raise StoryError("Hồ sơ ngôn ngữ cần là một đối tượng.")
    style = value.get("canonical_style_en", "")
    if not isinstance(style, str) or len(style) > 2000 or VI_MARKS.search(style):
        raise StoryError("Nhập phong cách thực thi bằng tiếng Anh, tối đa 2000 ký tự.")
    result = {"canonical_style_en": style.strip()}
    negative = value.get("canonical_negative_en", "")
    bans = value.get("banned_terms_in_positive", [])
    if (not isinstance(negative, str) or len(negative) > 3000 or VI_MARKS.search(negative)
            or not isinstance(bans, list) or len(bans) > 120 or any(not isinstance(term, str)
            or not term.strip() or len(term) > 100 or VI_MARKS.search(term) for term in bans)):
        raise StoryError("Negative prompt và danh sách từ cấm cần dùng tiếng Anh.")
    result.update(canonical_negative_en=negative.strip(), banned_terms_in_positive=list(dict.fromkeys(bans)))
    for field in ("glossary_vi_en", "address_matrix_vi", "pronunciation_vi"):
        rows = value.get(field, {})
        if not isinstance(rows, dict) or len(rows) > 120 or any(
            not isinstance(entry, str) or not name.strip() or len(name) > 160 or len(entry) > 500
            or field == "glossary_vi_en" and VI_MARKS.search(entry)
            for name, entry in rows.items()
        ):
            raise StoryError("Từ điển cần tối đa 120 cặp hợp lệ. Cột thực thi của thuật ngữ dùng tiếng Anh.")
        result[field] = {name.strip(): entry.strip() for name, entry in rows.items() if entry.strip()}
    write_json(series_path(folder), result)
    return result
