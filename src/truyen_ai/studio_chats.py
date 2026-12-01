"""Per-chapter Codex conversations and the original single-chat history."""
from pathlib import Path
import re
import time
from uuid import uuid4

from .store import StoryError, write_json
from .studio_state import load


class ChapterChats:
    def __init__(self, folder: Path):
        self.folder = folder

    def path(self, chat_id: str) -> Path:
        if chat_id == "legacy":
            return self.folder / "chat.json"
        if not isinstance(chat_id, str) or not re.fullmatch(r"[a-f0-9]{16}", chat_id):
            raise StoryError("Chọn một cuộc chat của chương.")
        return self.folder / "chats" / f"{chat_id}.json"

    def read(self, chat_id: str) -> dict:
        path = self.path(chat_id)
        stored = load(path)
        if stored is None:
            raise StoryError("Cuộc chat này đã bị xóa hoặc không tồn tại.")
        if chat_id == "legacy" and "title" not in stored:
            try:
                updated = path.stat().st_mtime
            except FileNotFoundError as exc:
                raise StoryError("Cuộc chat này vừa bị xóa.") from exc
            stored = {**stored, "title": "Cuộc chat trước", "created": updated, "updated": updated}
        return stored

    def summaries(self) -> list[dict]:
        ids = [path.stem for path in (self.folder / "chats").glob("*.json")
               if re.fullmatch(r"[a-f0-9]{16}", path.stem)]
        if self.path("legacy").is_file():
            ids.append("legacy")
        rows = []
        for chat_id in ids:
            try:
                chat = self.read(chat_id)
            except StoryError:
                continue
            rows.append({"id": chat_id, "title": chat["title"], "updated": chat["updated"]})
        return sorted(rows, key=lambda row: row["updated"], reverse=True)

    def create(self) -> dict:
        chat_id = uuid4().hex[:16]
        now = time.time()
        write_json(self.path(chat_id), {
            "title": "Cuộc chat mới", "created": now, "updated": now, "messages": [], "thread": "", "totals": {},
        })
        return {"id": chat_id}

    def save(self, chat_id: str, chat: dict, prompt: str, turn: dict, usage: dict) -> list[dict]:
        messages = chat["messages"][-98:] + [
            {"role": "user", "text": prompt},
            {"role": "assistant", "text": turn["text"], "model": turn["model"], "usage": usage},
        ]
        title = chat["title"]
        if not chat["messages"]:
            title = " ".join(prompt.split())
            if len(title) > 55:
                title = title[:54].rstrip() + "…"
        write_json(self.path(chat_id), {
            **chat, "thread": turn["thread"], "messages": messages, "title": title, "updated": time.time(),
            "totals": turn["usage"].get("total") or chat.get("totals", {}),
        })
        return messages[-2:]

    def remove(self, chat_id: str) -> None:
        self.path(chat_id).unlink(missing_ok=True)
