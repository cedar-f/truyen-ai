"""Series language, pronunciation and drawing preferences."""
import re

from .store import StoryError, read_json, write_json

VI_MARKS = re.compile(r"[ăâđêôơưĂÂĐÊÔƠƯàáãèéìíòóõùúýÀÁÃÈÉÌÍÒÓÕÙÚÝ\u1ea0-\u1ef9]")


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
