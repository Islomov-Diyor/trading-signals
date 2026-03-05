from __future__ import annotations

import json
from datetime import datetime
from typing import Any, Dict, List, Optional

import aiosqlite
from aiosqlite import Connection

from .models import (
    Signal,
    Analysis,
    User,
    CREATE_TABLE_SIGNAL,
    CREATE_TABLE_ANALYSIS,
    CREATE_TABLE_USER,
    CREATE_TABLE_SIGNALS,
    CREATE_TABLE_ANALYSES_AGG,
    CREATE_TABLE_USERS,
)
from ..config.settings import settings


class Database:
    def __init__(self, path: str) -> None:
        self._path = path
        self._conn: Optional[Connection] = None

    @property
    def conn(self) -> Connection:
        if self._conn is None:
            raise RuntimeError("Database not initialized. Call init() first.")
        return self._conn

    async def init(self) -> None:
        self._conn = await aiosqlite.connect(self._path)
        await self.conn.execute("PRAGMA foreign_keys = ON;")

        # Legacy tables plus new aggregated schemas.
        await self.conn.executescript(
            CREATE_TABLE_SIGNAL
            + CREATE_TABLE_ANALYSIS
            + CREATE_TABLE_USER
            + CREATE_TABLE_SIGNALS
            + CREATE_TABLE_ANALYSES_AGG
            + CREATE_TABLE_USERS
        )
        await self.conn.commit()

    async def close(self) -> None:
        if self._conn is not None:
            await self._conn.close()
            self._conn = None

    # --- Legacy helpers (still used by other modules) ---

    async def create_signal(
        self,
        source_channel: str,
        message_id: int,
        symbol: str,
        direction: str,
        raw_text: str,
    ) -> int:
        cursor = await self.conn.execute(
            """
            INSERT OR IGNORE INTO signal (source_channel, message_id, symbol, direction, raw_text)
            VALUES (?, ?, ?, ?, ?)
            """,
            (source_channel, message_id, symbol, direction, raw_text),
        )
        await self.conn.commit()
        return cursor.lastrowid or 0

    async def get_recent_signals(self, limit: int = 20) -> List[Signal]:
        cursor = await self.conn.execute(
            """
            SELECT id, source_channel, message_id, symbol, direction, raw_text, created_at
            FROM signal
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (limit,),
        )
        rows = await cursor.fetchall()
        return [
            Signal(
                id=row[0],
                source_channel=row[1],
                message_id=row[2],
                symbol=row[3],
                direction=row[4],
                raw_text=row[5],
                created_at=datetime.fromisoformat(row[6]),
            )
            for row in rows
        ]

    async def create_analysis(
        self,
        signal_id: int,
        summary: str,
        risk_score: float,
        confidence: float,
        extra_json: str,
    ) -> int:
        cursor = await self.conn.execute(
            """
            INSERT INTO analysis (signal_id, summary, risk_score, confidence, extra_json)
            VALUES (?, ?, ?, ?, ?)
            """,
            (signal_id, summary, risk_score, confidence, extra_json),
        )
        await self.conn.commit()
        return cursor.lastrowid

    async def get_latest_analysis_for_signal(
        self, signal_id: int
    ) -> Optional[Analysis]:
        cursor = await self.conn.execute(
            """
            SELECT id, signal_id, summary, risk_score, confidence, extra_json, created_at
            FROM analysis
            WHERE signal_id = ?
            ORDER BY created_at DESC
            LIMIT 1
            """,
            (signal_id,),
        )
        row = await cursor.fetchone()
        if not row:
            return None
        return Analysis(
            id=row[0],
            signal_id=row[1],
            summary=row[2],
            risk_score=row[3],
            confidence=row[4],
            extra_json=row[5],
            created_at=datetime.fromisoformat(row[6]),
        )

    async def upsert_user(self, telegram_user_id: int, is_active: bool = True) -> int:
        cursor = await self.conn.execute(
            """
            INSERT INTO user (telegram_user_id, is_active)
            VALUES (?, ?)
            ON CONFLICT(telegram_user_id) DO UPDATE SET is_active = excluded.is_active
            """,
            (telegram_user_id, int(is_active)),
        )
        await self.conn.commit()
        return cursor.lastrowid or telegram_user_id

    async def get_user(self, telegram_user_id: int) -> Optional[User]:
        cursor = await self.conn.execute(
            """
            SELECT id, telegram_user_id, is_active, created_at
            FROM user
            WHERE telegram_user_id = ?
            """,
            (telegram_user_id,),
        )
        row = await cursor.fetchone()
        if not row:
            return None
        return User(
            id=row[0],
            telegram_user_id=row[1],
            is_active=bool(row[2]),
            created_at=datetime.fromisoformat(row[3]),
        )


# --- High-level async helpers requested in spec ---

_default_db: Optional[Database] = None


async def init_db() -> Database:
    """
    Initialize the default database connection and create all tables.
    Uses the path from settings.sqlite_db_path.
    """
    global _default_db
    if _default_db is None:
        db = Database(settings.sqlite_db_path)
        await db.init()
        _default_db = db
    return _default_db


async def _get_db() -> Database:
    if _default_db is None:
        return await init_db()
    return _default_db


async def save_signal(signal: Dict[str, Any]) -> int:
    """
    Save a parsed signal dict into the `signals` table.

    Expected keys (best effort, missing fields allowed):
      - channel
      - pair
      - direction
      - entry
      - sl or stop_loss
      - tp or take_profit (list or single float)
      - raw_text
      - timestamp (datetime or ISO string)
    """
    db = await _get_db()

    channel = str(signal.get("channel", ""))
    pair = signal.get("pair")
    direction = signal.get("direction")
    entry = signal.get("entry")

    sl = signal.get("sl", signal.get("stop_loss"))

    tp_value = signal.get("tp", signal.get("take_profit"))
    if isinstance(tp_value, (list, tuple)):
        tp_serialized = json.dumps(tp_value, ensure_ascii=False)
    elif tp_value is None:
        tp_serialized = None
    else:
        tp_serialized = json.dumps([tp_value], ensure_ascii=False)

    raw_text = signal.get("raw_text", "")
    ts = signal.get("timestamp")
    if isinstance(ts, datetime):
        ts_str = ts.isoformat()
    elif ts is None:
        ts_str = datetime.utcnow().isoformat()
    else:
        ts_str = str(ts)

    cursor = await db.conn.execute(
        """
        INSERT INTO signals (channel, pair, direction, entry, sl, tp, raw_text, timestamp)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (channel, pair, direction, entry, sl, tp_serialized, raw_text, ts_str),
    )
    await db.conn.commit()
    return cursor.lastrowid


async def save_analysis(analysis: Dict[str, Any]) -> int:
    """
    Save an AI analysis dict into the `analyses` table.
    """
    db = await _get_db()

    pair = analysis.get("pair") or ""
    conclusion = analysis.get("conclusion") or "NEUTRAL"
    try:
        confidence = float(analysis.get("confidence", 0))
    except (TypeError, ValueError):
        confidence = 0.0

    entry = analysis.get("suggested_entry")
    sl = analysis.get("stop_loss")
    tp = analysis.get("take_profit")
    reasoning = analysis.get("reasoning") or ""

    cursor = await db.conn.execute(
        """
        INSERT INTO analyses (pair, conclusion, confidence, entry, sl, tp, reasoning)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (pair, conclusion, confidence, entry, sl, tp, reasoning),
    )
    await db.conn.commit()
    return cursor.lastrowid


async def add_user(telegram_id: int, username: Optional[str]) -> None:
    """
    Insert or reactivate a bot subscriber in the `users` table.
    """
    db = await _get_db()
    await db.conn.execute(
        """
        INSERT INTO users (telegram_id, username, language, is_active)
        VALUES (?, ?, COALESCE(?, 'en'), 1)
        ON CONFLICT(telegram_id) DO UPDATE SET
            username = excluded.username,
            is_active = 1
        """,
        (telegram_id, username, None),
    )
    await db.conn.commit()


async def get_active_users() -> List[Dict[str, Any]]:
    """
    Return a list of active subscribers from the `users` table.
    """
    db = await _get_db()
    cursor = await db.conn.execute(
        """
        SELECT telegram_id, username, subscribed_at
        FROM users
        WHERE is_active = 1
        ORDER BY subscribed_at DESC
        """
    )
    rows = await cursor.fetchall()
    return [
        {
            "telegram_id": row[0],
            "username": row[1],
            "subscribed_at": row[2],
        }
        for row in rows
    ]


async def get_recent_analyses(pair: str, limit: int = 5) -> List[Dict[str, Any]]:
    """
    Return the most recent analyses for a given pair.
    """
    db = await _get_db()
    cursor = await db.conn.execute(
        """
        SELECT id, pair, conclusion, confidence, entry, sl, tp, reasoning, created_at
        FROM analyses
        WHERE pair = ?
        ORDER BY created_at DESC
        LIMIT ?
        """,
        (pair, limit),
    )
    rows = await cursor.fetchall()
    return [
        {
            "id": row[0],
            "pair": row[1],
            "conclusion": row[2],
            "confidence": row[3],
            "entry": row[4],
            "sl": row[5],
            "tp": row[6],
            "reasoning": row[7],
            "created_at": row[8],
        }
        for row in rows
    ]


async def get_channel_stats() -> Dict[str, Dict[str, Any]]:
    """
    Placeholder: compute basic stats per channel from the `signals` table.

    Currently returns, per channel:
        {
          "total_signals": int,
          "win_rate": float  # placeholder, always 0.0 for now
        }
    """
    db = await _get_db()
    cursor = await db.conn.execute(
        """
        SELECT channel, COUNT(*) as cnt
        FROM signals
        GROUP BY channel
        """
    )
    rows = await cursor.fetchall()
    return {
        row[0]: {
            "total_signals": row[1],
            "win_rate": 0.0,
        }
        for row in rows
    }


async def set_user_language(telegram_id: int, language_code: str) -> None:
    """
    Set or update the interface language for a given user.
    """
    db = await _get_db()
    await db.conn.execute(
        """
        INSERT INTO users (telegram_id, username, language, is_active)
        VALUES (?, NULL, ?, 1)
        ON CONFLICT(telegram_id) DO UPDATE SET
            language = excluded.language
        """,
        (telegram_id, language_code),
    )
    await db.conn.commit()


async def get_user_language(telegram_id: int) -> str:
    """
    Return the stored language for a user.

    If the user has no record yet, return an empty string so that
    callers can decide whether to prompt for language selection.
    """
    db = await _get_db()
    cursor = await db.conn.execute(
        """
        SELECT language
        FROM users
        WHERE telegram_id = ?
        """,
        (telegram_id,),
    )
    row = await cursor.fetchone()
    if not row:
        return ""
    return str(row[0] or "")


async def get_users_by_language(language_code: str) -> List[Dict[str, Any]]:
    """
    Return a list of active users for a given language code.
    """
    db = await _get_db()
    cursor = await db.conn.execute(
        """
        SELECT telegram_id, username, subscribed_at
        FROM users
        WHERE is_active = 1 AND language = ?
        ORDER BY subscribed_at DESC
        """,
        (language_code,),
    )
    rows = await cursor.fetchall()
    return [
        {
            "telegram_id": row[0],
            "username": row[1],
            "subscribed_at": row[2],
        }
        for row in rows
    ]


