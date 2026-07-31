from typing import Optional

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message

from ..storage import MediaSettings, Storage

router = Router()

GROUP_TYPES = {"group", "supergroup"}


class SetupStates(StatesGroup):
    photo = State()
    video_short = State()
    video_long = State()


def _parse_points(text: str) -> Optional[int]:
    try:
        value = int(text.strip())
    except ValueError:
        return None
    return value if value >= 0 else None


@router.message(Command("setup"), F.chat.type.in_(GROUP_TYPES))
async def cmd_setup(message: Message, state: FSMContext, storage: Storage) -> None:
    await storage.claim_admin_if_missing(message.chat.id, message.from_user.id)
    if not storage.is_admin(message.chat.id, message.from_user.id):
        await message.reply("Настройки может менять только администратор, добавивший бота в группу.")
        return
    await state.set_state(SetupStates.photo)
    await message.reply(
        "Настройка баллов начата.\n\n"
        "Сколько баллов давать за одно фото? (целое число ≥ 0)"
    )


@router.message(SetupStates.photo, F.text)
async def setup_photo(message: Message, state: FSMContext) -> None:
    value = _parse_points(message.text)
    if value is None:
        await message.reply("Нужно целое число ≥ 0. Попробуйте ещё раз.")
        return
    await state.update_data(photo=value)
    await state.set_state(SetupStates.video_short)
    await message.reply("Сколько баллов за короткое видео (до 5 секунд)?")


@router.message(SetupStates.video_short, F.text)
async def setup_video_short(message: Message, state: FSMContext) -> None:
    value = _parse_points(message.text)
    if value is None:
        await message.reply("Нужно целое число ≥ 0. Попробуйте ещё раз.")
        return
    await state.update_data(video_short=value)
    await state.set_state(SetupStates.video_long)
    await message.reply(
        "Сколько баллов за видео от 5 секунд и дольше (без верхней границы — "
        "видео длиннее минуты оценивается так же)?"
    )


@router.message(SetupStates.video_long, F.text)
async def setup_video_long(message: Message, state: FSMContext, storage: Storage) -> None:
    value = _parse_points(message.text)
    if value is None:
        await message.reply("Нужно целое число ≥ 0. Попробуйте ещё раз.")
        return
    data = await state.get_data()
    settings: MediaSettings = {
        "photo": data["photo"],
        "video_short": data["video_short"],
        "video_long": value,
    }
    await storage.apply_settings(message.chat.id, settings)
    await state.clear()
    await message.reply(
        "Готово, бот активирован!\n\n"
        f"Фото: {settings['photo']}\n"
        f"Короткое видео (<5 сек): {settings['video_short']}\n"
        f"Видео (≥5 сек, включая видео-кружки): {settings['video_long']}\n\n"
        "Стикеры, гифки и эмодзи баллы не приносят.\n"
        "Настройки можно поменять в любой момент, снова отправив /setup."
    )
