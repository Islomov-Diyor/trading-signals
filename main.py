from __future__ import annotations

import asyncio
import logging

from .config.settings import validate_config
from .db.database import init_db
from .collector.listener import SignalListener
from .bot.bot import create_application


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)


async def _run_bot(application) -> None:
    """
    Run the Telegram bot (python-telegram-bot Application) until idle.
    """
    await application.initialize()
    await application.start()
    await application.updater.start_polling()
    await application.updater.wait_until_idle()


async def run_bot_and_listener() -> None:
    # Validate configuration early to avoid confusing runtime errors.
    validate_config()

    # Initialize DB and tables.
    db = await init_db()

    # Build Telegram bot application.
    application = create_application(db)

    # Build Telethon userbot listener.
    listener = SignalListener(db, application)

    # Start both concurrently.
    bot_task = asyncio.create_task(_run_bot(application))
    listener_task = asyncio.create_task(listener.run())

    try:
        await asyncio.gather(bot_task, listener_task)
    finally:
        await listener.stop()
        await application.stop()
        await application.shutdown()


def main() -> None:
    asyncio.run(run_bot_and_listener())


if __name__ == "__main__":
    main()

