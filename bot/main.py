import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage

from app.config import settings
from bot import handlers
from bot.api_client import ApiClient


def build_storage():
    """Redis -> незавершённый опрос переживает перезапуск бота. Иначе — память процесса."""
    if settings.redis_url:
        from aiogram.fsm.storage.redis import RedisStorage

        return RedisStorage.from_url(settings.redis_url)
    return MemoryStorage()


async def main() -> None:
    logging.basicConfig(level=logging.INFO)
    if not settings.bot_token:
        raise SystemExit("BOT_TOKEN is not set (see .env.example)")

    handlers.api = ApiClient(settings.api_base_url, settings.bot_api_key)
    bot = Bot(settings.bot_token)
    dp = Dispatcher(storage=build_storage())
    dp.include_router(handlers.router)
    try:
        await dp.start_polling(bot)
    finally:
        await handlers.api.close()


if __name__ == "__main__":
    asyncio.run(main())
