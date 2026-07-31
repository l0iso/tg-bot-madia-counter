from aiogram.types import User

SHORT_VIDEO_THRESHOLD_SECONDS = 5


def display_name(user: User) -> str:
    if user.username:
        return f"{user.full_name} (@{user.username})"
    return user.full_name


def video_kind(duration: int) -> str:
    return "video_short" if duration < SHORT_VIDEO_THRESHOLD_SECONDS else "video_long"
