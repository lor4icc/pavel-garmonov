"""Запуск Telegram-бота отдельным процессом."""
import asyncio

from app.core.config import settings
from app.core.logging import setup_logging
from app.services.telegram_bot import create_bot_application


async def main() -> None:
    setup_logging()
    app = create_bot_application(settings.telegram_bot_token)
    if app is None:
        print("TELEGRAM_BOT_TOKEN не задан, бот не запущен")
        return
    await app.initialize()
    await app.start()
    await app.updater.start_polling()
    try:
        while True:
            await asyncio.sleep(3600)
    finally:
        await app.updater.stop()
        await app.stop()
        await app.shutdown()


if __name__ == "__main__":
    asyncio.run(main())
