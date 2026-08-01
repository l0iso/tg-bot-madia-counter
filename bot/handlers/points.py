import logging

from aiogram import F, Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message

from ..storage import Storage
from ..utils import display_name

log = logging.getLogger(__name__)

router = Router()

GROUP_TYPES = {"group", "supergroup"}


@router.message(Command("addpoints"), F.chat.type.in_(GROUP_TYPES))
async def cmd_addpoints(message: Message, command: CommandObject, storage: Storage) -> None:
    if not storage.is_admin(message.chat.id, message.from_user.id):
        await message.reply("Начислять или списывать баллы может только администратор, добавивший бота.")
        return

    reply = message.reply_to_message
    log.info(
        "/addpoints: has_reply=%s reply_from_user=%s reply_sender_chat=%s args=%r",
        reply is not None,
        getattr(getattr(reply, "from_user", None), "id", None),
        getattr(getattr(reply, "sender_chat", None), "id", None),
        command.args,
    )

    if reply is None:
        await message.reply(
            "Ответьте этой командой на сообщение участника, которому нужно изменить баллы.\n"
            "Пример: /addpoints +4"
        )
        return

    target = reply.from_user
    if target is None:
        await message.reply(
            "Это сообщение — от анонимного админа или канала, у него нет обычного профиля. "
            "Пусть человек напишет от своего имени, и ответьте на то сообщение."
        )
        return
    if target.is_bot:
        await message.reply("Нельзя менять баллы боту.")
        return

    if not command.args:
        await message.reply("Укажите значение, например: /addpoints +4 или /addpoints -2")
        return

    try:
        delta = int(command.args.strip())
    except ValueError:
        await message.reply("Значение должно быть целым числом, например +4 или -2")
        return

    target_name = display_name(target)
    new_total = await storage.add_adjustment(message.chat.id, target.id, target_name, delta)

    delta_sign = "+" if delta >= 0 else ""
    total_sign = "+" if new_total >= 0 else ""
    await message.reply(
        f"Корректировка для {target_name}: {delta_sign}{delta}. "
        f"Итого корректировка: {total_sign}{new_total}."
    )
