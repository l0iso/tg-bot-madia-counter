import asyncio
import json
import logging
import os
from datetime import datetime
from typing import Optional, TypedDict

log = logging.getLogger(__name__)


class MediaSettings(TypedDict):
    photo: int
    video_short: int  # < 5 seconds
    video_medium: int  # 5 <= seconds < 30
    video_long: int  # >= 30 seconds


class UserStats(TypedDict):
    name: str
    photo: int
    video_short: int
    video_medium: int
    video_long: int


class ChatData(TypedDict):
    admin_id: Optional[int]
    activated: bool
    settings: MediaSettings
    users: dict[str, UserStats]
    adjustments: dict[str, int]
    start_at: Optional[str]  # ISO 8601 with tz; media before this moment is ignored
    end_at: Optional[str]  # ISO 8601 with tz; None means no upper bound
    seen_files: dict[str, str]  # file_unique_id -> first sender user_id (as str)


DEFAULT_SETTINGS: MediaSettings = {
    "photo": 0,
    "video_short": 0,
    "video_medium": 0,
    "video_long": 0,
}

_NEW_USER: UserStats = {
    "name": "",
    "photo": 0,
    "video_short": 0,
    "video_medium": 0,
    "video_long": 0,
}


def _new_chat() -> ChatData:
    return {
        "admin_id": None,
        "activated": False,
        "settings": dict(DEFAULT_SETTINGS),
        "users": {},
        "adjustments": {},
        "start_at": None,
        "end_at": None,
        "seen_files": {},
    }


def _new_user_stats(name: str) -> UserStats:
    return {**_NEW_USER, "name": name}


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
        raw = json.loads(content) if content else {}
        for chat in raw.values():
            chat.setdefault("start_at", None)
            chat.setdefault("end_at", None)
            chat.setdefault("seen_files", {})
            chat["settings"].setdefault("video_medium", 0)
            for user in chat["users"].values():
                user.setdefault("video_medium", 0)
        return raw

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

    def get_dates(self, chat_id: int) -> tuple[Optional[str], Optional[str]]:
        chat = self.get_chat(chat_id)
        return chat["start_at"], chat["end_at"]

    async def claim_admin_if_missing(self, chat_id: int, user_id: int) -> None:
        async with self._lock:
            chat = self.get_chat(chat_id)
            if chat["admin_id"] is None:
                chat["admin_id"] = user_id
                self._save()

    async def apply_setup(
        self,
        chat_id: int,
        settings: MediaSettings,
        start_at: str,
        end_at: Optional[str],
    ) -> None:
        async with self._lock:
            chat = self.get_chat(chat_id)
            chat["settings"] = settings
            chat["start_at"] = start_at
            chat["end_at"] = end_at
            chat["activated"] = True
            self._save()

    async def apply_dates(
        self, chat_id: int, start_at: str, end_at: Optional[str]
    ) -> None:
        async with self._lock:
            chat = self.get_chat(chat_id)
            chat["start_at"] = start_at
            chat["end_at"] = end_at
            self._save()

    async def register_media(
        self,
        chat_id: int,
        user_id: int,
        name: str,
        kind: str,
        moment: datetime,
        file_unique_id: str,
    ) -> None:
        async with self._lock:
            chat = self.get_chat(chat_id)
            if not chat["activated"]:
                log.info(
                    "register_media: skip (not activated) chat=%s kind=%s", chat_id, kind
                )
                return
            start_at = chat["start_at"]
            end_at = chat["end_at"]
            if start_at and moment < datetime.fromisoformat(start_at):
                log.info(
                    "register_media: skip (before start) chat=%s user=%s kind=%s moment=%s start=%s",
                    chat_id, user_id, kind, moment, start_at,
                )
                return
            if end_at and moment > datetime.fromisoformat(end_at):
                log.info(
                    "register_media: skip (after end) chat=%s user=%s kind=%s moment=%s end=%s",
                    chat_id, user_id, kind, moment, end_at,
                )
                return
            if file_unique_id in chat["seen_files"]:
                log.info(
                    "register_media: skip (duplicate) chat=%s user=%s kind=%s file=%s first_sender=%s",
                    chat_id, user_id, kind, file_unique_id, chat["seen_files"][file_unique_id],
                )
                return
            user = chat["users"].setdefault(str(user_id), _new_user_stats(name))
            user["name"] = name
            user[kind] += 1
            chat["seen_files"][file_unique_id] = str(user_id)
            self._save()
            log.info(
                "register_media: counted chat=%s user=%s kind=%s new_count=%s file=%s",
                chat_id, user_id, kind, user[kind], file_unique_id,
            )

    async def add_adjustment(
        self, chat_id: int, user_id: int, name: str, delta: int
    ) -> int:
        """Add ``delta`` to the user's current adjustment (default 0) and return
        the new cumulative value."""
        async with self._lock:
            chat = self.get_chat(chat_id)
            new_value = chat["adjustments"].get(str(user_id), 0) + delta
            chat["adjustments"][str(user_id)] = new_value
            # Keep a name on record even if the user never sent counted media.
            chat["users"].setdefault(str(user_id), _new_user_stats(name))
            self._save()
            return new_value

    def leaderboard(self, chat_id: int) -> list[tuple[str, int, int]]:
        """Returns (name, total, adjustment) tuples for users with total > 0, sorted descending."""
        chat = self.get_chat(chat_id)
        settings = chat["settings"]
        user_ids = set(chat["users"].keys()) | set(chat["adjustments"].keys())
        results: list[tuple[str, int, int]] = []
        for uid in user_ids:
            stats = chat["users"].get(uid, _new_user_stats(f"id{uid}"))
            media_score = (
                stats["photo"] * settings["photo"]
                + stats["video_short"] * settings["video_short"]
                + stats["video_medium"] * settings["video_medium"]
                + stats["video_long"] * settings["video_long"]
            )
            adjustment = chat["adjustments"].get(uid, 0)
            total = media_score + adjustment
            if total > 0:
                results.append((stats["name"], total, adjustment))
        results.sort(key=lambda item: item[1], reverse=True)
        return results
