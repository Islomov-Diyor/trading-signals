from __future__ import annotations

from typing import Dict

TRANSLATIONS: Dict[str, Dict[str, str]] = {
    "en": {
        "choose_language": "🌐 Please choose your language:",
        "welcome": (
            "👋 Welcome to Signal Aggregator Bot!\n"
            "You are now subscribed to AI trading signals."
        ),
        "language_set": "✅ Language set to English",
        "subscribed": "✅ You are now subscribed to signals.",
        "already_subscribed": "ℹ️ You are already subscribed.",
        "unsubscribed": "❌ You have been unsubscribed.",
        "status_message": (
            "🟢 Bot is active\n"
            "📡 Monitoring {n} channels\n"
            "📊 Signals today: {count}"
        ),
        "last_signal": "📊 Last AI signal:",
        "no_signals_yet": "No analysis available yet. Waiting for signals...",
        "help_text": (
            "/start - Subscribe\n"
            "/stop - Unsubscribe\n"
            "/last - Last signal\n"
            "/status - Bot status\n"
            "/help - Help\n"
            "/language - Change language"
        ),
        "signal_broadcast": (
            "📊 *{pair} Signal Analysis*\n"
            "━━━━━━━━━━━━━━━\n"
            "📡 Channels analyzed: {channels}\n"
            "📈 Buy: {buys} | 📉 Sell: {sells}\n"
            "🤖 *AI Conclusion: {conclusion}*\n"
            "🎯 Confidence: {confidence}%\n"
            "💰 Entry: {entry}\n"
            "🛑 Stop Loss: {sl}\n"
            "✅ Take Profit: {tp}\n"
            "💬 _{reasoning}_\n"
            "━━━━━━━━━━━━━━━\n"
            "⚠️ Not financial advice"
        ),
        "not_financial_advice": "⚠️ Not financial advice",
        "select_language_first": (
            "🌐 Please choose your language first using /start or /language."
        ),
    },
    "ru": {
        "choose_language": "🌐 Пожалуйста, выберите язык:",
        "welcome": (
            "👋 Добро пожаловать в Signal Aggregator Bot!\n"
            "Вы подписаны на AI торговые сигналы."
        ),
        "language_set": "✅ Язык установлен: Русский",
        "subscribed": "✅ Вы подписаны на сигналы.",
        "already_subscribed": "ℹ️ Вы уже подписаны.",
        "unsubscribed": "❌ Вы отписались.",
        "status_message": (
            "🟢 Бот активен\n"
            "📡 Мониторинг {n} каналов\n"
            "📊 Сигналов сегодня: {count}"
        ),
        "last_signal": "📊 Последний AI сигнал:",
        "no_signals_yet": "Анализ ещё недоступен. Ожидание сигналов...",
        "help_text": (
            "/start - Подписаться\n"
            "/stop - Отписаться\n"
            "/last - Последний сигнал\n"
            "/status - Статус бота\n"
            "/help - Помощь\n"
            "/language - Сменить язык"
        ),
        "signal_broadcast": (
            "📊 *{pair} Анализ сигнала*\n"
            "━━━━━━━━━━━━━━━\n"
            "📡 Каналов проанализировано: {channels}\n"
            "📈 Покупка: {buys} | 📉 Продажа: {sells}\n"
            "🤖 *Вывод ИИ: {conclusion}*\n"
            "🎯 Уверенность: {confidence}%\n"
            "💰 Вход: {entry}\n"
            "🛑 Стоп-лосс: {sl}\n"
            "✅ Тейк-профит: {tp}\n"
            "💬 _{reasoning}_\n"
            "━━━━━━━━━━━━━━━\n"
            "⚠️ Не является финансовым советом"
        ),
        "not_financial_advice": "⚠️ Не является финансовым советом",
        "select_language_first": (
            "🌐 Пожалуйста, сначала выберите язык с помощью /start или /language."
        ),
    },
    "uz": {
        "choose_language": "🌐 Iltimos, tilni tanlang:",
        "welcome": (
            "👋 Signal Aggregator Bot ga xush kelibsiz!\n"
            "Siz AI savdo signallariga obuna bo'ldingiz."
        ),
        "language_set": "✅ Til o'rnatildi: O'zbek",
        "subscribed": "✅ Siz signallarga obuna bo'ldingiz.",
        "already_subscribed": "ℹ️ Siz allaqachon obuna bo'lgansiz.",
        "unsubscribed": "❌ Siz obunani bekor qildingiz.",
        "status_message": (
            "🟢 Bot faol\n"
            "📡 {n} ta kanal kuzatilmoqda\n"
            "📊 Bugungi signallar: {count}"
        ),
        "last_signal": "📊 Oxirgi AI signal:",
        "no_signals_yet": "Hozircha tahlil yo'q. Signallar kutilmoqda...",
        "help_text": (
            "/start - Obuna bo'lish\n"
            "/stop - Obunani bekor qilish\n"
            "/last - Oxirgi signal\n"
            "/status - Bot holati\n"
            "/help - Yordam\n"
            "/language - Tilni o'zgartirish"
        ),
        "signal_broadcast": (
            "📊 *{pair} Signal Tahlili*\n"
            "━━━━━━━━━━━━━━━\n"
            "📡 Tahlil qilingan kanallar: {channels}\n"
            "📈 Sotib olish: {buys} | 📉 Sotish: {sells}\n"
            "🤖 *AI Xulosasi: {conclusion}*\n"
            "🎯 Ishonch: {confidence}%\n"
            "💰 Kirish: {entry}\n"
            "🛑 Stop-loss: {sl}\n"
            "✅ Take-profit: {tp}\n"
            "💬 _{reasoning}_\n"
            "━━━━━━━━━━━━━━━\n"
            "⚠️ Bu moliyaviy maslahat emas"
        ),
        "not_financial_advice": "⚠️ Bu moliyaviy maslahat emas",
        "select_language_first": (
            "🌐 Iltimos, avval /start yoki /language orqali tilni tanlang."
        ),
    },
}


def t(key: str, lang: str) -> str:
    """
    Translate a key for the given language code, falling back to English.
    """
    return TRANSLATIONS.get(lang, TRANSLATIONS["en"]).get(key, key)

