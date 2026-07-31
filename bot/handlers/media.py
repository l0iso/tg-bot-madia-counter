from aiogram import F, Router
from aiogram.types import Message

from ..storage import Storage
from ..utils import display_name, video_kind

router = Router()

GROUP_TYPES = {"group", "supergroup"}


def _is_countable(message: Message) -> bool:
    return (
        message.chat.type in GROUP_TYPES
        and message.from_user is not None
        and not message.from_user.is_bot
    )


@router.message(F.photo)
async def on_photo(message: Message, storage: Storage) -> None:
    if not _is_countable(message):
        return
    await storage.register_media(
        message.chat.id, message.from_user.id, display_name(message.from_user), "photo"
    )


@router.message(F.video)
async def on_video(message: Message, storage: Storage) -> None:
    if not _is_countable(message):
        return
    kind = video_kind(message.video.duration)
    await storage.register_media(message.chat.id, message.from_user.id, display_name(message.from_user), kind)


@router.message(F.video_note)
async def on_video_note(message: Message, storage: Storage) -> None:
    if not _is_countable(message):
        return
    kind = video_kind(message.video_note.duration)
    await storage.register_media(message.chat.id, message.from_user.id, display_name(message.from_user), kind)
