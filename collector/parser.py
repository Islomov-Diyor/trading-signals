from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass(slots=True)
class ParsedSignal:
    symbol: str
    direction: str


@dataclass(slots=True)
class ParsedSignalEvent(ParsedSignal):
    channel: str
    timestamp: datetime


_DIRECTION_RE = re.compile(r"\b(?P<dir>buy|sell|long|short)\b", re.IGNORECASE)
_SYMBOL_RE = re.compile(r"\b([A-Z]{2,10})\/?(USDT|USD|PERP)?\b")


def parse_signal_text(text: str) -> Optional[ParsedSignal]:
    """
    Very lightweight parser for common signal formats.

    This is intentionally simple and should be adapted to the
    specific channels you aggregate from.
    """
    direction_match = _DIRECTION_RE.search(text)
    symbol_match = _SYMBOL_RE.search(text)

    if not direction_match or not symbol_match:
        return None

    direction_raw = direction_match.group("dir").lower()
    direction = "buy" if direction_raw in {"buy", "long"} else "sell"

    symbol = symbol_match.group(1)

    return ParsedSignal(symbol=symbol, direction=direction)


def parse_signal_event(
    text: str, channel: str, timestamp: datetime
) -> Optional[ParsedSignalEvent]:
    """
    Parse a full message event (text + channel + timestamp).
    """
    base = parse_signal_text(text)
    if not base:
        return None

    return ParsedSignalEvent(
        symbol=base.symbol,
        direction=base.direction,
        channel=channel,
        timestamp=timestamp,
    )


def parse_signal(raw_text: str) -> dict:
    """
    Parse a raw signal message into a normalized dictionary.

    Returns a dict with:
        direction: "BUY" | "SELL" | "UNKNOWN"
        pair: e.g. "BTCUSDT"
        entry: float | None
        stop_loss: float | None
        take_profit: list[float] | None
        raw_text: original message
    """
    text = raw_text.strip()
    upper = text.upper()

    # --- Direction ---
    direction = "UNKNOWN"
    if re.search(r"\b(SELL|SHORT)\b", upper):
        direction = "SELL"
    elif re.search(r"\b(BUY|LONG)\b", upper):
        direction = "BUY"

    # --- Pair (symbol) ---
    pair = None
    pair_patterns = [
        # #BTCUSDT, BTCUSDT, ETHUSD, etc.
        r"#?([A-Z]{2,10})(USDT|USD|PERP)\b",
        # BTC / USDT, ETH / USD ...
        r"\b([A-Z]{2,10})\s*/\s*(USDT|USD|PERP)\b",
    ]
    for pattern in pair_patterns:
        m = re.search(pattern, upper)
        if m:
            pair = f"{m.group(1)}{m.group(2)}"
            break

    # --- Entry price ---
    entry = None
    entry_patterns = [
        r"\bENTRY[: ]*\s*(\d+(\.\d+)?)",
        r"@\s*(\d+(\.\d+)?)",
    ]
    for pattern in entry_patterns:
        m = re.search(pattern, upper)
        if m:
            try:
                entry = float(m.group(1))
            except ValueError:
                entry = None
            if entry is not None:
                break

    # --- Stop loss ---
    stop_loss = None
    sl_patterns = [
        r"\bSL[: ]*\s*(\d+(\.\d+)?)",
        r"\bSTOP\s*LOSS[: ]*\s*(\d+(\.\d+)?)",
        r"\bSTOP[: ]*\s*(\d+(\.\d+)?)",
    ]
    for pattern in sl_patterns:
        m = re.search(pattern, upper)
        if m:
            try:
                stop_loss = float(m.group(1))
            except ValueError:
                stop_loss = None
            if stop_loss is not None:
                break

    # --- Take profit levels ---
    take_profit: Optional[list[float]] = None

    def _append_tps_from_segment(segment: str, acc: list[float]) -> None:
        for num in re.findall(r"(\d+(\.\d+)?)", segment):
            try:
                acc.append(float(num[0]))
            except ValueError:
                continue

    tp_values: list[float] = []

    # Patterns like: TP1 43500, TP2: 44000, TP 44000
    for m in re.finditer(r"\bTP\d*\s*[: ]\s*(\d+(\.\d+)?)", upper):
        try:
            tp_values.append(float(m.group(1)))
        except ValueError:
            continue

    # Patterns like: TP: 44000 44500, TARGET: 44000 44500
    for key in ("TP", "TARGET", "TARGETS"):
        pattern = rf"\b{key}s?\b\s*[: ]\s*([0-9\.\s,]+)"
        m = re.search(pattern, upper)
        if m:
            _append_tps_from_segment(m.group(1), tp_values)

    if tp_values:
        # Preserve order, but de-duplicate consecutive identical values.
        deduped: list[float] = []
        for v in tp_values:
            if not deduped or deduped[-1] != v:
                deduped.append(v)
        take_profit = deduped

    return {
        "direction": direction,
        "pair": pair,
        "entry": entry,
        "stop_loss": stop_loss,
        "take_profit": take_profit,
        "raw_text": raw_text,
    }


if __name__ == "__main__":
    tests = [
        "🟢 BUY BTC/USDT @ 42800 SL: 42100 TP: 44000 44500",
        "SELL ETH entry 2200 stop 2300 target 2000",
        "LONG #BTCUSDT Entry: 42850 SL 42100 TP1 43500 TP2 44000",
        "Short XRPUSDT @ 0.52 sl 0.50 tp 0.55 0.57",
        "Random text without clear structure",
    ]

    for i, t in enumerate(tests, start=1):
        print(f"Test {i}: {t}")
        print(parse_signal(t))
        print("-" * 40)

