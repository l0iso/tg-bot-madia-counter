from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

router = Router()

HELP_TEXT = (
    "Я считаю баллы за медиа, присланные в группу.\n\n"
    "Команды:\n"
    "/setup — настроить баллы (только админ, добавивший бота в группу)\n"
    "/show — таблица участников с баллами больше 0\n"
    "/addpoints +N или -N (ответом на сообщение участника) — скорректировать его баллы (только админ)\n\n"
    "Стикеры, гифки и эмодзи баллы не приносят."
)


@router.message(Command("start"))
async def cmd_start(message: Message) -> None:
    await message.reply(
        "Привет! Добавьте меня в группу — администратор, который это сделает, "
        "сможет настроить баллы командой /setup.\n\n" + HELP_TEXT
    )


@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    await message.reply(HELP_TEXT)
