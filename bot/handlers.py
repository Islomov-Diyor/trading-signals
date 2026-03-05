from __future__ import annotations

from typing import Optional

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ParseMode
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
)
from telegram.helpers import escape_markdown

from ..config.settings import settings
from ..db.database import Database, get_user_language, set_user_language, add_user
from ..locales.translations import t


LANG_CALLBACK_PREFIX = "lang_"


def _language_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("🇬🇧 English", callback_data="lang_en"),
                InlineKeyboardButton("🇷🇺 Русский", callback_data="lang_ru"),
                InlineKeyboardButton("🇺🇿 O'zbek", callback_data="lang_uz"),
            ]
        ]
    )


async def _get_or_prompt_language(update: Update) -> Optional[str]:
    if not update.effective_user:
        return None
    lang = await get_user_language(update.effective_user.id)
    if not lang:
        await update.effective_message.reply_text(t("select_language_first", "en"))
        return None
    return lang


def register_handlers(application: Application, db: Database) -> None:
    application.add_handler(CommandHandler("start", _start()))
    application.add_handler(CommandHandler("language", _language()))
    application.add_handler(CommandHandler("stop", _stop(db)))
    application.add_handler(CommandHandler("status", _status(db)))
    application.add_handler(CommandHandler("last", _last(db)))
    application.add_handler(CommandHandler("help", _help()))
    application.add_handler(
        CallbackQueryHandler(
            _language_callback(),
            pattern=r"^lang_(en|ru|uz)$",
        )
    )


def _start():
    async def handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        # Always show language picker so user can choose or change language.
        if not update.effective_user:
            return

        text = (
            "🌐 Choose your language / Выберите язык / Tilni tanlang\n\n"
            + t("choose_language", "en")
        )
        await update.effective_message.reply_text(
            text,
            reply_markup=_language_keyboard(),
        )

    return handler


def _language():
    async def handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not update.effective_user:
            return
        lang = await get_user_language(update.effective_user.id)
        if not lang:
            lang = "en"

        await update.effective_message.reply_text(
            t("choose_language", lang),
            reply_markup=_language_keyboard(),
        )

    return handler


def _language_callback():
    async def handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        query = update.callback_query
        if not query or not query.data:
            return

        await query.answer()

        data = query.data
        if not data.startswith(LANG_CALLBACK_PREFIX):
            return

        lang_code = data.split("_", 1)[1]
        if lang_code not in {"en", "ru", "uz"}:
            lang_code = "en"

        user = query.from_user
        if not user:
            return

        # Determine if this is the first time user sets a language.
        previous_lang = await get_user_language(user.id)

        # Persist language and subscribe/activate user.
        await set_user_language(user.id, lang_code)
        await add_user(user.id, user.username)

        # Always confirm the language change in the new language.
        await query.message.reply_text(
            t("language_set", lang_code),
        )

        if not previous_lang:
            # First-time setup (usually via /start): send welcome message.
            await query.message.reply_text(
                t("welcome", lang_code),
                parse_mode=ParseMode.MARKDOWN,
            )
        else:
            # Existing user changed language (e.g. via /language):
            # immediately show help in the new language so they see the switch.
            await query.message.reply_text(
                t("help_text", lang_code),
            )

    return handler


def _stop(db: Database):
    async def handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not update.effective_user:
            return

        lang = await _get_or_prompt_language(update)
        if not lang:
            return

        user = update.effective_user
        await db.conn.execute(
            "UPDATE users SET is_active = 0 WHERE telegram_id = ?",
            (user.id,),
        )
        await db.conn.commit()

        await update.effective_message.reply_text(
            t("unsubscribed", lang),
        )

    return handler


def _status(db: Database):
    async def handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        lang = await _get_or_prompt_language(update)
        if not lang:
            return

        # Channels monitored based on config.
        if settings.signal_channels:
            channels_monitored = len(settings.signal_channels)
            n_value: str | int = channels_monitored
        else:
            n_value = "N/A"

        # Signals today from `signals` table.
        cursor = await db.conn.execute(
            """
            SELECT COUNT(*) FROM signals
            WHERE DATE(timestamp) = DATE('now','localtime')
            """
        )
        row = await cursor.fetchone()
        signals_today = row[0] if row else 0

        text = t("status_message", lang).format(n=n_value, count=signals_today)
        await update.effective_message.reply_text(text)

    return handler


def _last(db: Database):
    async def handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        lang = await _get_or_prompt_language(update)
        if not lang:
            return

        # Fetch the most recent aggregate analysis.
        cursor = await db.conn.execute(
            """
            SELECT id, pair, conclusion, confidence, entry, sl, tp, reasoning, created_at
            FROM analyses
            ORDER BY created_at DESC
            LIMIT 1
            """
        )
        row = await cursor.fetchone()
        if not row:
            await update.effective_message.reply_text(
                t("no_signals_yet", lang)
            )
            return

        _id, pair, conclusion, confidence, entry, sl, tp, reasoning, created_at = row

        # Derive basic stats from underlying signals for this pair.
        stats_cursor = await db.conn.execute(
            """
            SELECT
                COUNT(DISTINCT channel) AS channels_analyzed,
                SUM(CASE WHEN UPPER(direction) = 'BUY' THEN 1 ELSE 0 END) AS buy_count,
                SUM(CASE WHEN UPPER(direction) = 'SELL' THEN 1 ELSE 0 END) AS sell_count
            FROM signals
            WHERE pair = ?
            """,
            (pair,),
        )
        stats_row = await stats_cursor.fetchone()
        if stats_row:
            channels_analyzed = stats_row[0] or 0
            buy_count = stats_row[1] or 0
            sell_count = stats_row[2] or 0
        else:
            channels_analyzed = 0
            buy_count = 0
            sell_count = 0

        try:
            conf_int = int(round(float(confidence)))
        except (TypeError, ValueError):
            conf_int = 0

        def fmt_price(value: Optional[float]) -> str:
            if value is None:
                return "N/A"
            try:
                if abs(value) >= 100:
                    return f"{value:,.0f}"
                return f"{value:,.4f}"
            except (TypeError, ValueError):
                return "N/A"

        entry_str = fmt_price(entry)
        sl_str = fmt_price(sl)
        tp_str = fmt_price(tp)

        pair_display = pair or "Unknown"
        safe_reasoning = escape_markdown(
            reasoning or "No reasoning provided.", version=1
        )

        template = t("signal_broadcast", lang)
        message = template.format(
            pair=pair_display,
            channels=channels_analyzed,
            buys=buy_count,
            sells=sell_count,
            conclusion=str(conclusion),
            confidence=conf_int,
            entry=entry_str,
            sl=sl_str,
            tp=tp_str,
            reasoning=safe_reasoning,
        )

        await update.effective_message.reply_text(
            message,
            parse_mode=ParseMode.MARKDOWN,
        )

    return handler


def _help():
    async def handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        lang = await _get_or_prompt_language(update)
        if not lang:
            return
        await update.effective_message.reply_text(t("help_text", lang))

    return handler

