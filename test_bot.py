from __future__ import annotations

import asyncio
from typing import Dict, List

from db.database import (
    init_db,
    set_user_language,
    get_users_by_language,
)
from locales.translations import TRANSLATIONS, t


async def _test_translations() -> bool:
    print("=== Translation keys check ===")
    langs = list(TRANSLATIONS.keys())
    base_lang = "en"
    base_keys = set(TRANSLATIONS[base_lang].keys())
    ok = True

    for lang in langs:
        keys = set(TRANSLATIONS[lang].keys())
        missing = base_keys - keys
        extra = keys - base_keys
        if missing or extra:
            ok = False
            print(f"FAIL: Language '{lang}' key mismatch.")
            if missing:
                print(f"  Missing keys: {sorted(missing)}")
            if extra:
                print(f"  Extra keys: {sorted(extra)}")
        else:
            print(f"PASS: Language '{lang}' has all keys.")

    print()
    return ok


async def _test_t_function() -> bool:
    print("=== t() fallback behavior check ===")
    ok = True

    # Existing key, known lang
    val = t("welcome", "en")
    if "Welcome" not in val:
        ok = False
        print("FAIL: t('welcome', 'en') did not return English welcome.")
    else:
        print("PASS: t('welcome', 'en') OK.")

    # Existing key, unknown lang -> should fall back to English.
    val_unknown = t("welcome", "de")
    if val_unknown != t("welcome", "en"):
        ok = False
        print("FAIL: t('welcome', 'de') did not fall back to English.")
    else:
        print("PASS: t('welcome', 'de') falls back to English.")

    # Missing key -> should return key name.
    missing = t("nonexistent_key_123", "en")
    if missing != "nonexistent_key_123":
        ok = False
        print("FAIL: t() did not return key name for missing key.")
    else:
        print("PASS: t() returns key name for missing key.")

    print()
    return ok


async def _test_user_languages() -> bool:
    print("=== User language storage check ===")
    await init_db()

    # Insert / update three test users.
    test_users = [
        (111111, "test_en", "en"),
        (222222, "test_ru", "ru"),
        (333333, "test_uz", "uz"),
    ]

    for telegram_id, username, lang in test_users:
        await set_user_language(telegram_id, lang)

    ok = True
    # Ensure grouping by language returns at least these users.
    for lang in ("en", "ru", "uz"):
        users = await get_users_by_language(lang)
        ids: List[int] = [u["telegram_id"] for u in users]
        expected_ids = [u[0] for u in test_users if u[2] == lang]
        if not all(eid in ids for eid in expected_ids):
            ok = False
            print(
                f"FAIL: get_users_by_language('{lang}') missing expected IDs "
                f"{expected_ids}, got {ids}"
            )
        else:
            print(
                f"PASS: get_users_by_language('{lang}') contains expected IDs {expected_ids}."
            )

    print()
    return ok


async def main() -> None:
    overall_ok = True

    if not await _test_translations():
        overall_ok = False
    if not await _test_t_function():
        overall_ok = False
    if not await _test_user_languages():
        overall_ok = False

    print("=== Summary ===")
    if overall_ok:
        print("ALL TESTS PASS")
    else:
        print("SOME TESTS FAILED")


if __name__ == "__main__":
    asyncio.run(main())

