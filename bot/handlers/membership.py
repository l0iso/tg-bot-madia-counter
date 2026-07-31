from aiogram import Bot, Router
from aiogram.filters import IS_MEMBER, IS_NOT_MEMBER
from aiogram.types import ChatMemberUpdated

from ..storage import Storage

router = Router()

GROUP_TYPES = {"group", "supergroup"}


@router.my_chat_member(IS_NOT_MEMBER >> IS_MEMBER)
async def on_bot_added(event: ChatMemberUpdated, bot: Bot, storage: Storage) -> None:
    if event.chat.type not in GROUP_TYPES:
        return
    await storage.claim_admin_if_missing(event.chat.id, event.from_user.id)
    await bot.send_message(
        event.chat.id,
        f"Привет! Меня добавил(а) {event.from_user.full_name} — этот человек назначен "
        "администратором бота в этой группе и может настроить баллы командой /setup.",
    )
