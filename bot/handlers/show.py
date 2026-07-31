from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import Message

from ..storage import Storage

router = Router()

GROUP_TYPES = {"group", "supergroup"}


@router.message(Command("show"), F.chat.type.in_(GROUP_TYPES))
async def cmd_show(message: Message, storage: Storage) -> None:
    board = storage.leaderboard(message.chat.id)
    if not board:
        await message.reply("Пока ни у кого нет баллов больше 0.")
        return

    lines = ["🏆 Таблица баллов:"]
    for i, (name, total, adjustment) in enumerate(board, start=1):
        if adjustment > 0:
            lines.append(f"{i}. {name} — {total} (+{adjustment})")
        elif adjustment < 0:
            lines.append(f"{i}. {name} — {total} ({adjustment})")
        else:
            lines.append(f"{i}. {name} — {total}")
    await message.reply("\n".join(lines))
