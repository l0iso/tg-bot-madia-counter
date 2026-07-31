import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from bot.config import load_config
from bot.handlers import build_router
from bot.storage import Storage


async def run() -> None:
    logging.basicConfig(level=logging.INFO)
    config = load_config()
    storage = Storage(config.data_file)

    bot = Bot(token=config.bot_token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher()
    dp.include_router(build_router())

    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot, storage=storage)


def main() -> None:
    asyncio.run(run())


if __name__ == "__main__":
    main()
