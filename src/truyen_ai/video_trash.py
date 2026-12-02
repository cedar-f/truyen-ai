"""Recoverable removal of video exports without changing a chapter's handoff."""
import re
import time

from .store import StoryError, read_json, write_json

VIDEO_KEY = re.compile(r"[1-9][0-9]*:[a-f0-9]{16}")


def trash_path(store, story):
    return store.story_dir(story) / "studio" / "video-trash.json"


def hidden_videos(store, story):
    try:
        return read_json(trash_path(store, story))
    except FileNotFoundError:
        return {}


def update_trash(store, story, keys, *, restore=False):
    if (not isinstance(keys, list) or not keys
            or any(not isinstance(key, str) or not VIDEO_KEY.fullmatch(key) for key in keys)):
        raise StoryError("Chọn video cần xử lý.")
    keys = list(dict.fromkeys(keys))
    with store.lock(story):
        hidden = hidden_videos(store, story)
        for key in keys:
            chapter, tag = key.split(":")
            if (key in hidden) != restore or not (store.chapter_dir(story, int(chapter)) /
                                                   "renders" / tag / "chuong.mp4").is_file():
                raise StoryError("Danh sách video đã thay đổi. Nạp lại Thư viện hoặc Thùng rác.")
        if restore:
            for key in keys:
                del hidden[key]
        else:
            hidden.update(dict.fromkeys(keys, time.time()))
        write_json(trash_path(store, story), hidden)
    return len(keys)
