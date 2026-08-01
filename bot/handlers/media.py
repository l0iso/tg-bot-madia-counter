import logging

from aiogram import F, Router
from aiogram.types import Message

from ..storage import Storage
from ..utils import display_name, video_kind

log = logging.getLogger(__name__)

router = Router()

GROUP_TYPES = {"group", "supergroup"}

# Photos sent "as file" (uncompressed) come as F.document with an image/* mime.
# Exclude GIF and SVG — the former is animation-like (users don't want it counted),
# the latter is vector and not a real photo.
IMAGE_DOCUMENT_EXCLUDE_MIMES = {"image/gif", "image/svg+xml"}


def _is_countable(message: Message) -> bool:
    if message.chat.type not in GROUP_TYPES:
        return False
    if message.from_user is None or message.from_user.is_bot:
        return False
    if message.forward_origin is not None:
        log.info(
            "media: skip (forwarded) chat=%s from_user=%s", message.chat.id, message.from_user.id
        )
        return False
    return True


@router.message(F.photo)
async def on_photo(message: Message, storage: Storage) -> None:
    log.info(
        "on_photo: chat=%s type=%s from_user=%s date=%s forward=%s",
        message.chat.id, message.chat.type,
        getattr(message.from_user, "id", None), message.date,
        message.forward_origin is not None,
    )
    if not _is_countable(message):
        return
    # Largest photo size — its file_unique_id is stable across resends of the same photo.
    largest = message.photo[-1]
    await storage.register_media(
        message.chat.id,
        message.from_user.id,
        display_name(message.from_user),
        "photo",
        message.date,
        largest.file_unique_id,
    )


@router.message(F.video)
async def on_video(message: Message, storage: Storage) -> None:
    log.info(
        "on_video: chat=%s type=%s from_user=%s duration=%s date=%s forward=%s",
        message.chat.id, message.chat.type,
        getattr(message.from_user, "id", None),
        message.video.duration, message.date,
        message.forward_origin is not None,
    )
    if not _is_countable(message):
        return
    await storage.register_media(
        message.chat.id,
        message.from_user.id,
        display_name(message.from_user),
        video_kind(message.video.duration),
        message.date,
        message.video.file_unique_id,
    )


@router.message(F.document)
async def on_document(message: Message, storage: Storage) -> None:
    doc = message.document
    mime = (doc.mime_type or "").lower()
    log.info(
        "on_document: chat=%s from_user=%s mime=%s file_name=%s date=%s forward=%s "
        "animation=%s sticker=%s audio=%s voice=%s",
        message.chat.id, getattr(message.from_user, "id", None),
        mime, doc.file_name, message.date,
        message.forward_origin is not None,
        message.animation is not None, message.sticker is not None,
        message.audio is not None, message.voice is not None,
    )
    # Telegram fills message.document alongside message.animation for GIF-like MP4s.
    # Also skip stickers/audio/voice defensively in case they ever double-fill.
    if (
        message.animation is not None
        or message.sticker is not None
        or message.audio is not None
        or message.voice is not None
    ):
        return
    if not _is_countable(message):
        return
    if mime.startswith("image/") and mime not in IMAGE_DOCUMENT_EXCLUDE_MIMES:
        # Raw / uncompressed photo — iPhone HEIC, Android JPEG/PNG/WebP, etc.
        kind = "photo"
    elif mime.startswith("video/"):
        # Document has no `duration` — we can't classify short/medium/long here.
        log.info(
            "on_document: skip (video-as-file has no duration for classification, mime=%s)",
            mime,
        )
        return
    else:
        log.info("on_document: skip (mime not a photo/video: %s)", mime)
        return
    await storage.register_media(
        message.chat.id,
        message.from_user.id,
        display_name(message.from_user),
        kind,
        message.date,
        doc.file_unique_id,
    )


@router.message(F.video_note)
async def on_video_note(message: Message, storage: Storage) -> None:
    log.info(
        "on_video_note: chat=%s type=%s from_user=%s duration=%s date=%s forward=%s",
        message.chat.id, message.chat.type,
        getattr(message.from_user, "id", None),
        message.video_note.duration, message.date,
        message.forward_origin is not None,
    )
    if not _is_countable(message):
        return
    await storage.register_media(
        message.chat.id,
        message.from_user.id,
        display_name(message.from_user),
        video_kind(message.video_note.duration),
        message.date,
        message.video_note.file_unique_id,
    )
