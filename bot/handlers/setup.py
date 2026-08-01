import logging
from datetime import datetime
from typing import Optional

from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message

from ..storage import MediaSettings, Storage
from ..utils import (
    SKIP_END_TOKENS,
    format_local_datetime,
    parse_local_datetime,
)

log = logging.getLogger(__name__)

router = Router()

GROUP_TYPES = {"group", "supergroup"}


class SetupStates(StatesGroup):
    photo = State()
    video_short = State()
    video_medium = State()
    video_long = State()
    start_at = State()
    end_at = State()


PROMPT_PHOTO = (
    "Настройка баллов начата. Диалог виден только временно — я удаляю свои "
    "вопросы и ваши ответы по мере прохождения.\n\n"
    "Сколько баллов давать за одно фото? (целое число ≥ 0)"
)
PROMPT_VIDEO_SHORT = "Сколько баллов за короткое видео (до 5 секунд)?"
PROMPT_VIDEO_MEDIUM = "Сколько баллов за среднее видео (от 5 до 30 секунд)?"
PROMPT_VIDEO_LONG = "Сколько баллов за длинное видео (от 30 секунд и дольше)?"
PROMPT_START_AT = (
    "Введите дату и время <b>начала</b> подсчёта в формате "
    "<code>ГГГГ-ММ-ДД ЧЧ:ММ</code> (по МСК).\n"
    "Пример: <code>2026-08-01 15:00</code>"
)
PROMPT_END_AT = (
    "Введите дату и время <b>окончания</b> подсчёта в том же формате "
    "(<code>ГГГГ-ММ-ДД ЧЧ:ММ</code>, по МСК).\n"
    "Или отправьте <code>-</code>, чтобы оставить пустым — тогда подсчёт бессрочный."
)

POINTS_PARSE_ERROR = "Нужно целое число ≥ 0."
DATE_PARSE_ERROR = "Не понял формат. Пример: <code>2026-08-01 15:00</code>."
DATE_ORDER_ERROR = "Время окончания должно быть позже начала."


def _parse_points(text: str) -> Optional[int]:
    try:
        value = int(text.strip())
    except ValueError:
        return None
    return value if value >= 0 else None


async def _quiet_delete(bot: Bot, chat_id: int, message_id: int) -> None:
    try:
        await bot.delete_message(chat_id, message_id)
    except Exception as exc:  # noqa: BLE001 — best-effort cleanup, no admin rights is fine
        log.debug("delete_message failed chat=%s msg=%s: %s", chat_id, message_id, exc)


async def _replace_prompt(
    bot: Bot,
    chat_id: int,
    state: FSMContext,
    admin_msg_id: Optional[int],
    text: str,
) -> None:
    """Delete previous prompt (if any) and the admin's incoming message (if any),
    then send ``text`` as the new prompt and remember its id in FSM state."""
    data = await state.get_data()
    prev = data.get("prompt_id")
    if prev is not None:
        await _quiet_delete(bot, chat_id, prev)
    if admin_msg_id is not None:
        await _quiet_delete(bot, chat_id, admin_msg_id)
    sent = await bot.send_message(chat_id, text)
    await state.update_data(prompt_id=sent.message_id)


@router.message(Command("setup"), F.chat.type.in_(GROUP_TYPES))
async def cmd_setup(
    message: Message, bot: Bot, state: FSMContext, storage: Storage
) -> None:
    await storage.claim_admin_if_missing(message.chat.id, message.from_user.id)
    if not storage.is_admin(message.chat.id, message.from_user.id):
        await message.reply("Настройки может менять только администратор, добавивший бота в группу.")
        return
    await state.clear()
    await state.set_state(SetupStates.photo)
    await _replace_prompt(bot, message.chat.id, state, message.message_id, PROMPT_PHOTO)


@router.message(SetupStates.photo, F.text)
async def setup_photo(message: Message, bot: Bot, state: FSMContext) -> None:
    value = _parse_points(message.text)
    if value is None:
        await _replace_prompt(
            bot, message.chat.id, state, message.message_id,
            f"{POINTS_PARSE_ERROR}\n\n{PROMPT_PHOTO}",
        )
        return
    await state.update_data(photo=value)
    await state.set_state(SetupStates.video_short)
    await _replace_prompt(bot, message.chat.id, state, message.message_id, PROMPT_VIDEO_SHORT)


@router.message(SetupStates.video_short, F.text)
async def setup_video_short(message: Message, bot: Bot, state: FSMContext) -> None:
    value = _parse_points(message.text)
    if value is None:
        await _replace_prompt(
            bot, message.chat.id, state, message.message_id,
            f"{POINTS_PARSE_ERROR}\n\n{PROMPT_VIDEO_SHORT}",
        )
        return
    await state.update_data(video_short=value)
    await state.set_state(SetupStates.video_medium)
    await _replace_prompt(bot, message.chat.id, state, message.message_id, PROMPT_VIDEO_MEDIUM)


@router.message(SetupStates.video_medium, F.text)
async def setup_video_medium(message: Message, bot: Bot, state: FSMContext) -> None:
    value = _parse_points(message.text)
    if value is None:
        await _replace_prompt(
            bot, message.chat.id, state, message.message_id,
            f"{POINTS_PARSE_ERROR}\n\n{PROMPT_VIDEO_MEDIUM}",
        )
        return
    await state.update_data(video_medium=value)
    await state.set_state(SetupStates.video_long)
    await _replace_prompt(bot, message.chat.id, state, message.message_id, PROMPT_VIDEO_LONG)


@router.message(SetupStates.video_long, F.text)
async def setup_video_long(message: Message, bot: Bot, state: FSMContext) -> None:
    value = _parse_points(message.text)
    if value is None:
        await _replace_prompt(
            bot, message.chat.id, state, message.message_id,
            f"{POINTS_PARSE_ERROR}\n\n{PROMPT_VIDEO_LONG}",
        )
        return
    await state.update_data(video_long=value)
    await state.set_state(SetupStates.start_at)
    await _replace_prompt(bot, message.chat.id, state, message.message_id, PROMPT_START_AT)


@router.message(SetupStates.start_at, F.text)
async def setup_start_at(message: Message, bot: Bot, state: FSMContext) -> None:
    moment = parse_local_datetime(message.text)
    if moment is None:
        await _replace_prompt(
            bot, message.chat.id, state, message.message_id,
            f"{DATE_PARSE_ERROR}\n\n{PROMPT_START_AT}",
        )
        return
    await state.update_data(start_at=moment.isoformat())
    await state.set_state(SetupStates.end_at)
    await _replace_prompt(bot, message.chat.id, state, message.message_id, PROMPT_END_AT)


@router.message(SetupStates.end_at, F.text)
async def setup_end_at(
    message: Message, bot: Bot, state: FSMContext, storage: Storage
) -> None:
    text = message.text.strip()
    if text.lower() in SKIP_END_TOKENS:
        end_iso: Optional[str] = None
    else:
        moment = parse_local_datetime(text)
        if moment is None:
            await _replace_prompt(
                bot, message.chat.id, state, message.message_id,
                f"{DATE_PARSE_ERROR}\n\n{PROMPT_END_AT}",
            )
            return
        end_iso = moment.isoformat()

    data = await state.get_data()
    start_iso: str = data["start_at"]
    prev_prompt = data.get("prompt_id")

    if end_iso is not None and datetime.fromisoformat(end_iso) <= datetime.fromisoformat(start_iso):
        await _replace_prompt(
            bot, message.chat.id, state, message.message_id,
            f"{DATE_ORDER_ERROR}\n\n{PROMPT_END_AT}",
        )
        return

    settings: MediaSettings = {
        "photo": data["photo"],
        "video_short": data["video_short"],
        "video_medium": data["video_medium"],
        "video_long": data["video_long"],
    }
    await storage.apply_setup(message.chat.id, settings, start_iso, end_iso)
    await state.clear()

    # Final cleanup: hide last prompt and admin's final answer, then post the visible summary.
    if prev_prompt is not None:
        await _quiet_delete(bot, message.chat.id, prev_prompt)
    await _quiet_delete(bot, message.chat.id, message.message_id)

    end_display = format_local_datetime(end_iso) if end_iso else "не задано (бессрочно)"
    await bot.send_message(
        message.chat.id,
        "Добрый день дамы и господа, загружайте в чат фото и видео со свадьбы и зарабатывайте баллы!\n"
        "Самые активные получат бонусы для участия в финальном аукционе\n\n"
        f"Фото: {settings['photo']}\n"
        f"Короткое видео (&lt;5 сек): {settings['video_short']}\n"
        f"Среднее видео (5–30 сек): {settings['video_medium']}\n"
        f"Длинное видео (≥30 сек): {settings['video_long']}\n\n"
        f"Старт подсчёта: {format_local_datetime(start_iso)}\n"
        f"Окончание: {end_display}\n\n"
        f"Просмотреть текущий список участников можно при помощи команды `/show`"
        f"Читерить не стоит\U0001F600, проявите уважение к тем кто будет учавствовать."
    )

