from __future__ import annotations

import json
from dataclasses import asdict
from typing import Any, Dict, List, Sequence

from openai import AsyncOpenAI

from ..config.settings import settings
from ..db.database import Database
from ..db.models import Signal


class SignalAnalyzer:
    def __init__(self, db: Database) -> None:
        if not settings.openai_api_key:
            raise RuntimeError("OPENAI_API_KEY is not configured.")
        self._client = AsyncOpenAI(api_key=settings.openai_api_key)
        self._db = db

    async def analyze_and_store(self, signal: Signal) -> int:
        analysis = await self._analyze_signal(signal)

        extra = {
            "raw_model_response": analysis.get("raw_model_response"),
        }
        extra_json = json.dumps(extra, ensure_ascii=False)

        analysis_id = await self._db.create_analysis(
            signal_id=signal.id or 0,
            summary=analysis["summary"],
            risk_score=analysis["risk_score"],
            confidence=analysis["confidence"],
            extra_json=extra_json,
        )
        return analysis_id

    async def _analyze_signal(self, signal: Signal) -> Dict[str, Any]:
        # Basic prompt for structured evaluation of a single trading signal.
        content = (
            "You are a trading assistant. Analyze the following trading signal.\n\n"
            f"Signal data (JSON):\n{json.dumps(asdict(signal), default=str, ensure_ascii=False)}\n\n"
            "Respond with a short summary, a numeric risk score 0-1 "
            "(0=low risk, 1=high risk), and a numeric confidence 0-1 "
            "for how reliable the signal seems based on its structure and content."
        )

        response = await self._client.chat.completions.create(
            model="gpt-4.1-mini",
            messages=[
                {
                    "role": "system",
                    "content": "You respond with strict JSON only. No explanations.",
                },
                {"role": "user", "content": content},
            ],
            response_format={
                "type": "json_schema",
                "json_schema": {
                    "name": "signal_analysis",
                    "schema": {
                        "type": "object",
                        "properties": {
                            "summary": {"type": "string"},
                            "risk_score": {"type": "number"},
                            "confidence": {"type": "number"},
                        },
                        "required": ["summary", "risk_score", "confidence"],
                        "additionalProperties": False,
                    },
                    "strict": True,
                },
            },
            temperature=0.2,
        )

        message = response.choices[0].message

        if not message.parsed:
            raise RuntimeError("OpenAI response did not contain parsed JSON.")

        parsed = message.parsed
        # Attach raw model response for optional debugging.
        parsed["raw_model_response"] = response.model_dump()
        return parsed


def _fallback_aggregate(signals: Sequence[Dict[str, Any]], reason: str) -> Dict[str, Any]:
    """
    Build a conservative fallback result if model parsing fails.
    """
    pairs = {s.get("pair") for s in signals if s.get("pair")}
    pair = pairs.pop() if len(pairs) == 1 else ""

    buy_count = sum(
        1 for s in signals if str(s.get("direction", "")).upper() == "BUY"
    )
    sell_count = sum(
        1 for s in signals if str(s.get("direction", "")).upper() == "SELL"
    )

    return {
        "pair": pair,
        "conclusion": "NEUTRAL",
        "confidence": 0,
        "suggested_entry": 0.0,
        "stop_loss": 0.0,
        "take_profit": 0.0,
        "reasoning": reason,
        "buy_count": buy_count,
        "sell_count": sell_count,
    }


def _extract_json_from_content(content: str) -> str:
    """
    Strip common markdown fences and isolate the JSON payload.
    """
    text = content.strip()

    # Remove markdown code fences if present.
    if text.startswith("```"):
        # Split on fences and pick the first non-empty block.
        parts = text.split("```")
        for part in parts:
            stripped = part.strip()
            if not stripped:
                continue
            # Drop optional 'json' language tag.
            if stripped.lower().startswith("json"):
                stripped = stripped[4:].lstrip("\n\r")
            return stripped.strip()

    # Fallback: try to slice from first '{' to last '}'.
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        return text[start : end + 1]

    return text


async def analyze_signals(signals: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Aggregate multiple parsed signal dicts into a single recommendation.

    Uses OpenAI gpt-4o-mini via AsyncOpenAI, requesting a strict JSON
    response with the following shape:

    {
      "pair": "BTCUSDT",
      "conclusion": "BUY" | "SELL" | "NEUTRAL",
      "confidence": 0-100,
      "suggested_entry": float,
      "stop_loss": float,
      "take_profit": float,
      "reasoning": "short explanation",
      "buy_count": int,
      "sell_count": int
    }
    """
    if not settings.openai_api_key:
        raise RuntimeError("OPENAI_API_KEY is not configured.")

    if not signals:
        return _fallback_aggregate(signals, "No signals provided.")

    client = AsyncOpenAI(api_key=settings.openai_api_key)

    example_json = {
        "pair": "BTCUSDT",
        "conclusion": "BUY",
        "confidence": 75,
        "suggested_entry": 42800.0,
        "stop_loss": 42100.0,
        "take_profit": 44000.0,
        "reasoning": "Most channels are bullish with similar entries.",
        "buy_count": 3,
        "sell_count": 1,
    }

    serialized_signals = json.dumps(signals, ensure_ascii=False, indent=2)

    user_content = (
        "You are an expert trading analyst. You are given multiple parsed trading "
        "signals from different channels as a JSON list.\n\n"
        "Your task:\n"
        "1. Look at all signals together.\n"
        "2. Decide whether the overall conclusion is BUY, SELL, or NEUTRAL.\n"
        "3. Estimate a confidence score between 0 and 100.\n"
        "4. Suggest a single reasonable entry, stop loss, and take profit level "
        "based on the clustered signals.\n"
        "5. Count how many input signals are BUY vs SELL.\n\n"
        "Return ONLY a single JSON object with this exact schema and field names:\n"
        f"{json.dumps(example_json, ensure_ascii=False, indent=2)}\n\n"
        "Important:\n"
        "- Do NOT include any markdown or code fences.\n"
        "- Do NOT include explanations outside the JSON.\n"
        "- All numeric fields must be numbers, not strings.\n\n"
        f"Here are the input signals (JSON):\n{serialized_signals}"
    )

    try:
        response = await client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You return ONLY raw JSON. "
                        "No markdown, no code fences, no backticks."
                    ),
                },
                {"role": "user", "content": user_content},
            ],
            temperature=0.2,
        )

        content = response.choices[0].message.content or ""
        json_str = _extract_json_from_content(content)
        parsed = json.loads(json_str)

        # Basic shape validation; if missing keys, fall back conservatively.
        required_keys = {
            "pair",
            "conclusion",
            "confidence",
            "suggested_entry",
            "stop_loss",
            "take_profit",
            "reasoning",
            "buy_count",
            "sell_count",
        }
        if not isinstance(parsed, dict) or not required_keys.issubset(parsed.keys()):
            return _fallback_aggregate(
                signals,
                "Model response was missing required keys; using fallback.",
            )

        return parsed
    except Exception as exc:
        return _fallback_aggregate(
            signals,
            f"Error during model call or JSON parsing: {exc}",
        )

