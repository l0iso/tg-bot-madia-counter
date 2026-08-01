from datetime import datetime
from typing import Optional

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message

from ..storage import Storage
from ..utils import (
    SKIP_END_TOKENS,
    format_local_datetime,
    parse_local_datetime,
)

router = Router()

GROUP_TYPES = {"group", "supergroup"}


class DatesStates(StatesGroup):
    start_at = State()
    end_at = State()


DATE_PROMPT_START = (
    "Введите новую дату и время <b>начала</b> подсчёта в формате "
    "<code>ГГГГ-ММ-ДД ЧЧ:ММ</code> (по МСК).\n"
    "Пример: <code>2026-08-01 15:00</code>"
)
DATE_PROMPT_END = (
    "Введите новую дату и время <b>окончания</b> в том же формате, "
    "или отправьте <code>-</code>, чтобы сделать подсчёт бессрочным."
)
DATE_PARSE_ERROR = (
    "Не понял формат. Пример: <code>2026-08-01 15:00</code>. Попробуйте ещё раз."
)
DATE_ORDER_ERROR = "Время окончания должно быть позже начала. Введите окончание ещё раз."


@router.message(Command("setdates"), F.chat.type.in_(GROUP_TYPES))
async def cmd_setdates(message: Message, state: FSMContext, storage: Storage) -> None:
    if not storage.is_admin(message.chat.id, message.from_user.id):
        await message.reply("Менять даты может только администратор, добавивший бота.")
        return
    if not storage.is_activated(message.chat.id):
        await message.reply("Сначала запустите /setup — там задаются даты в первый раз.")
        return
    await state.set_state(DatesStates.start_at)
    await message.reply(DATE_PROMPT_START)


@router.message(DatesStates.start_at, F.text)
async def setdates_start(message: Message, state: FSMContext) -> None:
    moment = parse_local_datetime(message.text)
    if moment is None:
        await message.reply(DATE_PARSE_ERROR)
        return
    await state.update_data(start_at=moment.isoformat())
    await state.set_state(DatesStates.end_at)
    await message.reply(DATE_PROMPT_END)


@router.message(DatesStates.end_at, F.text)
async def setdates_end(message: Message, state: FSMContext, storage: Storage) -> None:
    text = message.text.strip()
    if text.lower() in SKIP_END_TOKENS:
        end_iso: Optional[str] = None
    else:
        moment = parse_local_datetime(text)
        if moment is None:
            await message.reply(DATE_PARSE_ERROR)
            return
        end_iso = moment.isoformat()

    data = await state.get_data()
    start_iso: str = data["start_at"]

    if end_iso is not None and datetime.fromisoformat(end_iso) <= datetime.fromisoformat(start_iso):
        await message.reply(DATE_ORDER_ERROR)
        return

    await storage.apply_dates(message.chat.id, start_iso, end_iso)
    await state.clear()

    end_display = format_local_datetime(end_iso) if end_iso else "не задано (бессрочно)"
    await message.reply(
        "Даты обновлены.\n\n"
        f"Начало: {format_local_datetime(start_iso)}\n"
        f"Окончание: {end_display}"
    )
