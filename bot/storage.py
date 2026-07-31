import asyncio
import json
import os
from typing import Optional, TypedDict


class MediaSettings(TypedDict):
    photo: int
    video_short: int  # < 5 seconds
    video_long: int  # >= 5 seconds, no upper bound


class UserStats(TypedDict):
    name: str
    photo: int
    video_short: int
    video_long: int


class ChatData(TypedDict):
    admin_id: Optional[int]
    activated: bool
    settings: MediaSettings
    users: dict[str, UserStats]
    adjustments: dict[str, int]


DEFAULT_SETTINGS: MediaSettings = {"photo": 0, "video_short": 0, "video_long": 0}


def _new_chat() -> ChatData:
    return {
        "admin_id": None,
        "activated": False,
        "settings": dict(DEFAULT_SETTINGS),
        "users": {},
        "adjustments": {},
    }


class Storage:
    """JSON-backed storage for per-chat settings, media counts and admin adjustments."""

    def __init__(self, path: str):
        self._path = path
        self._lock = asyncio.Lock()
        self._data: dict[str, ChatData] = self._load()

    def _load(self) -> dict[str, ChatData]:
        if not os.path.exists(self._path):
            return {}
        with open(self._path, "r", encoding="utf-8") as f:
            content = f.read().strip()
            return json.loads(content) if content else {}

    def _save(self) -> None:
        tmp_path = f"{self._path}.tmp"
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(self._data, f, ensure_ascii=False, indent=2)
        os.replace(tmp_path, self._path)

    def get_chat(self, chat_id: int) -> ChatData:
        return self._data.setdefault(str(chat_id), _new_chat())

    def is_admin(self, chat_id: int, user_id: int) -> bool:
        return self.get_chat(chat_id)["admin_id"] == user_id

    def is_activated(self, chat_id: int) -> bool:
        return self.get_chat(chat_id)["activated"]

    async def claim_admin_if_missing(self, chat_id: int, user_id: int) -> None:
        async with self._lock:
            chat = self.get_chat(chat_id)
            if chat["admin_id"] is None:
                chat["admin_id"] = user_id
                self._save()

    async def apply_settings(self, chat_id: int, settings: MediaSettings) -> None:
        async with self._lock:
            chat = self.get_chat(chat_id)
            chat["settings"] = settings
            chat["activated"] = True
            self._save()

    async def register_media(self, chat_id: int, user_id: int, name: str, kind: str) -> None:
        async with self._lock:
            chat = self.get_chat(chat_id)
            if not chat["activated"]:
                return
            user = chat["users"].setdefault(
                str(user_id),
                {"name": name, "photo": 0, "video_short": 0, "video_long": 0},
            )
            user["name"] = name
            user[kind] += 1
            self._save()

    async def set_adjustment(self, chat_id: int, user_id: int, name: str, value: int) -> None:
        async with self._lock:
            chat = self.get_chat(chat_id)
            chat["adjustments"][str(user_id)] = value
            # Keep a name on record even if the user never sent counted media.
            chat["users"].setdefault(
                str(user_id),
                {"name": name, "photo": 0, "video_short": 0, "video_long": 0},
            )
            self._save()

    def leaderboard(self, chat_id: int) -> list[tuple[str, int, int]]:
        """Returns (name, total, adjustment) tuples for users with total > 0, sorted descending."""
        chat = self.get_chat(chat_id)
        settings = chat["settings"]
        user_ids = set(chat["users"].keys()) | set(chat["adjustments"].keys())
        results: list[tuple[str, int, int]] = []
        for uid in user_ids:
            stats = chat["users"].get(
                uid, {"name": f"id{uid}", "photo": 0, "video_short": 0, "video_long": 0}
            )
            media_score = (
                stats["photo"] * settings["photo"]
                + stats["video_short"] * settings["video_short"]
                + stats["video_long"] * settings["video_long"]
            )
            adjustment = chat["adjustments"].get(uid, 0)
            total = media_score + adjustment
            if total > 0:
                results.append((stats["name"], total, adjustment))
        results.sort(key=lambda item: item[1], reverse=True)
        return results
