from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass(slots=True)
class Signal:
    id: Optional[int]
    source_channel: str
    message_id: int
    symbol: str
    direction: str  # "buy" / "sell" / etc.
    raw_text: str
    created_at: datetime


@dataclass(slots=True)
class Analysis:
    id: Optional[int]
    signal_id: int
    summary: str
    risk_score: float
    confidence: float
    extra_json: str
    created_at: datetime


@dataclass(slots=True)
class User:
    id: Optional[int]
    telegram_user_id: int
    is_active: bool
    created_at: datetime


CREATE_TABLE_SIGNAL = """
CREATE TABLE IF NOT EXISTS signal (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_channel TEXT NOT NULL,
    message_id INTEGER NOT NULL,
    symbol TEXT NOT NULL,
    direction TEXT NOT NULL,
    raw_text TEXT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (source_channel, message_id)
);
"""


CREATE_TABLE_ANALYSIS = """
CREATE TABLE IF NOT EXISTS analysis (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    signal_id INTEGER NOT NULL REFERENCES signal(id) ON DELETE CASCADE,
    summary TEXT NOT NULL,
    risk_score REAL NOT NULL,
    confidence REAL NOT NULL,
    extra_json TEXT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


CREATE_TABLE_USER = """
CREATE TABLE IF NOT EXISTS user (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    telegram_user_id INTEGER NOT NULL UNIQUE,
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


# New schema for aggregated signal storage (richer parsed data).

CREATE_TABLE_SIGNALS = """
CREATE TABLE IF NOT EXISTS signals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    channel TEXT NOT NULL,
    pair TEXT,
    direction TEXT,
    entry REAL,
    sl REAL,
    tp TEXT,
    raw_text TEXT NOT NULL,
    timestamp TIMESTAMP NOT NULL
);
"""


CREATE_TABLE_ANALYSES_AGG = """
CREATE TABLE IF NOT EXISTS analyses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pair TEXT NOT NULL,
    conclusion TEXT NOT NULL,
    confidence REAL NOT NULL,
    entry REAL,
    sl REAL,
    tp REAL,
    reasoning TEXT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


CREATE_TABLE_USERS = """
CREATE TABLE IF NOT EXISTS users (
    telegram_id INTEGER PRIMARY KEY,
    username TEXT,
    subscribed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    is_active INTEGER NOT NULL DEFAULT 1,
    language TEXT NOT NULL DEFAULT 'en'
);
"""

