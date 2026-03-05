import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent.parent

# Load environment variables from .env in project root if present
load_dotenv(BASE_DIR / ".env")


@dataclass(slots=True)
class Settings:
    telegram_bot_token: str = os.getenv("TELEGRAM_BOT_TOKEN") or os.getenv("BOT_TOKEN", "")
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")

    telethon_api_id: int = int(os.getenv("TELETHON_API_ID") or os.getenv("API_ID", "0"))
    telethon_api_hash: str = os.getenv("TELETHON_API_HASH") or os.getenv("API_HASH", "")
    telethon_session: str = os.getenv("TELETHON_SESSION", "signal-session")
    telethon_phone_number: str = os.getenv("TELETHON_PHONE_NUMBER") or os.getenv("PHONE_NUMBER", "")

    sqlite_db_path: str = os.getenv(
        "SQLITE_DB_PATH", str(BASE_DIR / "signals.db")
    )

    # Comma-separated list of channel usernames or IDs to listen to
    signal_channels: list[str] = None

    def __post_init__(self) -> None:
        channels_raw = os.getenv("SIGNAL_CHANNELS", "")
        self.signal_channels = [
            c.strip()
            for c in channels_raw.split(",")
            if c.strip()
        ]


settings = Settings()


def validate_config() -> None:
    """
    Validate that all required environment variables are present.
    Prints clear errors for missing values to help during setup.
    """
    required_keys = [
        "BOT_TOKEN",
        "API_ID",
        "API_HASH",
        "PHONE_NUMBER",
        "SIGNAL_CHANNELS",
        "OPENAI_API_KEY",
    ]

    missing: list[str] = []

    for key in required_keys:
        value = os.getenv(key)
        if not value:
            missing.append(key)

    # Also support legacy names if primary key missing.
    alias_map = {
        "BOT_TOKEN": "TELEGRAM_BOT_TOKEN",
        "API_ID": "TELETHON_API_ID",
        "API_HASH": "TELETHON_API_HASH",
        "PHONE_NUMBER": "TELETHON_PHONE_NUMBER",
    }

    still_missing: list[str] = []
    for key in missing:
        alias = alias_map.get(key)
        if alias and os.getenv(alias):
            continue
        still_missing.append(key)

    for key in still_missing:
        print(
            f"❌ Missing required config: {key}\n"
            "   Add it to your .env file and restart.",
        )


