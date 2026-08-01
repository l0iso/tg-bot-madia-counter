from datetime import datetime
from typing import Optional
from zoneinfo import ZoneInfo

from aiogram.types import User

SHORT_VIDEO_THRESHOLD_SECONDS = 5
LONG_VIDEO_THRESHOLD_SECONDS = 30

DISPLAY_TZ = ZoneInfo("Europe/Moscow")
DATETIME_INPUT_FORMAT = "%Y-%m-%d %H:%M"
DATETIME_DISPLAY_FORMAT = "%Y-%m-%d %H:%M (МСК)"

SKIP_END_TOKENS = {"-", "нет", "пропустить", ""}


def display_name(user: User) -> str:
    if user.username:
        return f"{user.full_name} (@{user.username})"
    return user.full_name


def video_kind(duration: int) -> str:
    if duration < SHORT_VIDEO_THRESHOLD_SECONDS:
        return "video_short"
    if duration < LONG_VIDEO_THRESHOLD_SECONDS:
        return "video_medium"
    return "video_long"


def parse_local_datetime(text: str) -> Optional[datetime]:
    try:
        naive = datetime.strptime(text.strip(), DATETIME_INPUT_FORMAT)
    except ValueError:
        return None
    return naive.replace(tzinfo=DISPLAY_TZ)


def format_local_datetime(iso: str) -> str:
    return datetime.fromisoformat(iso).astimezone(DISPLAY_TZ).strftime(DATETIME_DISPLAY_FORMAT)
