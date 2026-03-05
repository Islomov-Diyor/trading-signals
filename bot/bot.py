from __future__ import annotations

from typing import Any, Dict, Optional

from telegram.constants import ParseMode
from telegram.ext import Application, ApplicationBuilder
from telegram.helpers import escape_markdown

from ..config.settings import settings
from ..db.database import Database, get_users_by_language
from ..locales.translations import t
from .handlers import register_handlers


def create_application(db: Database) -> Application:
    """
    Build the python-telegram-bot v20+ async Application and register handlers.
    """
    if not settings.telegram_bot_token:
        raise RuntimeError("TELEGRAM_BOT_TOKEN is not configured.")

    application = (
        ApplicationBuilder()
        .token(settings.telegram_bot_token)
        .build()
    )

    register_handlers(application, db)
    return application


async def broadcast_analysis_to_users(
    application: Application,
    db: Database,
    analysis: Dict[str, Any],
) -> None:
    """
    Broadcast a newly generated AI analysis to all active users,
    grouped by language.
    """
    pair = analysis.get("pair") or ""
    conclusion = analysis.get("conclusion") or "NEUTRAL"
    confidence = analysis.get("confidence", 0)
    entry = analysis.get("suggested_entry")
    sl = analysis.get("stop_loss")
    tp = analysis.get("take_profit")
    reasoning = analysis.get("reasoning") or ""

    # Derive per-pair stats from `signals` if possible.
    if pair:
        cursor = await db.conn.execute(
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
        row = await cursor.fetchone()
    else:
        row = None

    if row:
        channels_analyzed = row[0] or 0
        buy_count = row[1] or 0
        sell_count = row[2] or 0
    else:
        channels_analyzed = int(analysis.get("channels_analyzed", 0) or 0)
        buy_count = int(analysis.get("buy_count", 0) or 0)
        sell_count = int(analysis.get("sell_count", 0) or 0)

    try:
        conf_int = int(round(float(confidence)))
    except (TypeError, ValueError):
        conf_int = 0

    concl_upper = conclusion.upper()
    if conf_int >= 70:
        strength = "STRONG"
    elif conf_int >= 40:
        strength = "MODERATE"
    elif conf_int > 0:
        strength = "WEAK"
    else:
        strength = "NEUTRAL"

    if concl_upper == "NEUTRAL":
        conclusion_label = "NEUTRAL"
    else:
        conclusion_label = f"{strength} {concl_upper}"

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

    safe_reasoning = escape_markdown(reasoning or "No reasoning provided.", version=1)
    pair_display = pair or "Unknown"

    # Broadcast per language group.
    for lang in ("en", "ru", "uz"):
        users = await get_users_by_language(lang)
        if not users:
            continue

        template = t("signal_broadcast", lang)
        message = template.format(
            pair=pair_display,
            channels=channels_analyzed,
            buys=buy_count,
            sells=sell_count,
            conclusion=conclusion_label,
            confidence=conf_int,
            entry=entry_str,
            sl=sl_str,
            tp=tp_str,
            reasoning=safe_reasoning,
        )

        for user in users:
            chat_id = user["telegram_id"]
            try:
                await application.bot.send_message(
                    chat_id=chat_id,
                    text=message,
                    parse_mode=ParseMode.MARKDOWN,
                )
            except Exception:
                continue

