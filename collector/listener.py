from __future__ import annotations

import asyncio
import contextlib
import json
import logging
from datetime import datetime, timedelta
from typing import Optional

from telethon import TelegramClient, events

from ..config.settings import settings
from ..db.database import Database, save_signal, save_analysis
from ..ai.analyzer import analyze_signals
from ..bot.bot import broadcast_analysis_to_users
from .parser import parse_signal


logger = logging.getLogger(__name__)


class SignalListener:
    """
    Telethon-based userbot listener.

    Flow:
      new channel message → parse → save to DB → if 3+ signals for same
      pair in last 10 minutes → trigger AI analysis → save analysis →
      broadcast to users.
    """

    def __init__(self, db: Database, application) -> None:
        if not settings.telethon_api_id or not settings.telethon_api_hash:
            raise RuntimeError("Telethon API credentials are not configured.")
        if not settings.telethon_phone_number:
            raise RuntimeError("TELETHON_PHONE_NUMBER/PHONE_NUMBER is not configured.")

        self._db = db
        self._application = application
        self._client = TelegramClient(
            settings.telethon_session,
            api_id=settings.telethon_api_id,
            api_hash=settings.telethon_api_hash,
        )
        self._task: Optional[asyncio.Task] = None

    async def run(self) -> None:
        """
        Start the Telethon client and run until disconnected.
        """
        logger.info("Starting Telethon userbot client.")
        # First-time run will prompt for code/password in the console.
        await self._client.start(phone=settings.telethon_phone_number)

        if settings.signal_channels:
            # Warm-up to resolve dialogs and cache channel information.
            await self._client.get_dialogs()
            logger.info("Listening to channels: %s", ", ".join(settings.signal_channels))
        else:
            logger.warning("SIGNAL_CHANNELS is empty; listening to all accessible chats.")

        @self._client.on(events.NewMessage(chats=settings.signal_channels or None))
        async def handler(event: events.NewMessage.Event) -> None:  # type: ignore[name-defined]
            message = event.message
            text = message.message or ""
            timestamp = message.date or datetime.utcnow()
            chat = await event.get_chat()
            channel_name = getattr(chat, "username", None) or getattr(chat, "title", str(event.chat_id))

            # Log every received message with channel and time.
            logger.info(
                "New message from %s at %s",
                channel_name,
                timestamp.isoformat(),
            )

            # Parse raw signal text into structured fields.
            parsed = parse_signal(text)
            pair = parsed.get("pair")
            if not pair:
                return

            # Enrich with channel and timestamp, then save.
            enriched = {
                **parsed,
                "channel": channel_name,
                "timestamp": timestamp,
            }
            await save_signal(enriched)

            # Check if we have 3+ signals for this pair in the last 10 minutes.
            ten_minutes_ago = (datetime.utcnow() - timedelta(minutes=10)).isoformat()
            cursor = await self._db.conn.execute(
                """
                SELECT channel, pair, direction, entry, sl, tp, raw_text, timestamp
                FROM signals
                WHERE pair = ?
                  AND timestamp >= ?
                ORDER BY timestamp DESC
                """,
                (pair, ten_minutes_ago),
            )
            rows = await cursor.fetchall()
            if len(rows) < 3:
                return

            # Build list[dict] for AI aggregation.
            signals_for_model = []
            for row in rows:
                channel, pair_val, direction, entry, sl, tp_text, raw_text_db, ts = row
                take_profit = None
                if tp_text:
                    try:
                        take_profit = json.loads(tp_text)
                    except json.JSONDecodeError:
                        take_profit = None
                signals_for_model.append(
                    {
                        "channel": channel,
                        "pair": pair_val,
                        "direction": direction,
                        "entry": entry,
                        "stop_loss": sl,
                        "take_profit": take_profit,
                        "raw_text": raw_text_db,
                        "timestamp": ts,
                    }
                )

            analysis = await analyze_signals(signals_for_model)
            await save_analysis(analysis)
            await broadcast_analysis_to_users(self._application, self._db, analysis)

        # Telethon handles reconnection internally as part of run_until_disconnected.
        await self._client.run_until_disconnected()

    async def stop(self) -> None:
        logger.info("Stopping Telethon userbot client.")
        if self._client.is_connected():
            await self._client.disconnect()
        if self._task and not self._task.done():
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task

