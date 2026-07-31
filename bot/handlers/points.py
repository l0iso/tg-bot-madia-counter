from aiogram import F, Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message

from ..storage import Storage
from ..utils import display_name

router = Router()

GROUP_TYPES = {"group", "supergroup"}


@router.message(Command("addpoints"), F.chat.type.in_(GROUP_TYPES))
async def cmd_addpoints(message: Message, command: CommandObject, storage: Storage) -> None:
    if not storage.is_admin(message.chat.id, message.from_user.id):
        await message.reply("Начислять или списывать баллы может только администратор, добавивший бота.")
        return

    if not message.reply_to_message or not message.reply_to_message.from_user:
        await message.reply(
            "Ответьте этой командой на сообщение участника, которому нужно изменить баллы.\n"
            "Пример: /addpoints +4"
        )
        return

    target = message.reply_to_message.from_user
    if target.is_bot:
        await message.reply("Нельзя менять баллы боту.")
        return

    if not command.args:
        await message.reply("Укажите значение, например: /addpoints +4 или /addpoints -2")
        return

    try:
        value = int(command.args.strip())
    except ValueError:
        await message.reply("Значение должно быть целым числом, например +4 или -2")
        return

    await storage.set_adjustment(message.chat.id, target.id, display_name(target), value)

    sign = "+" if value >= 0 else ""
    await message.reply(f"Корректировка баллов для {display_name(target)} установлена: {sign}{value}")
