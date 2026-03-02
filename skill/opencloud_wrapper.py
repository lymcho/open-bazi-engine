"""OpenClaw/OpenCore skill wrapper for Open Bazi Engine.

Public API surface for integration:
- register_user_profile
- get_natal_structure
- get_daily_overlay
- ask_bazi_question (structure-only; no LLM here)
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict

from engine.pillars import compute_four_pillars, four_pillars_to_json, FourPillars
from engine.analyzer import analyze_structure, StructureProfile
from engine.daily import compute_daily_overlay


_USER_STORE: dict[str, dict[str, Any]] = {}


def register_user_profile(
    user_id: str,
    *,
    birth_datetime_iso: str,
    timezone: str,
    birthplace: str | None = None,
) -> Dict[str, Any]:
    """Register a user's natal chart.

    Computes four pillars and structural analysis from birth data,
    stores both the raw FourPillars and the StructureProfile.
    """
    dt = datetime.fromisoformat(birth_datetime_iso)
    fp = compute_four_pillars(dt, timezone, birthplace)
    structure = analyze_structure(fp)

    payload = {
        "birth_datetime_iso": birth_datetime_iso,
        "timezone": timezone,
        "birthplace": birthplace,
        "four_pillars": fp,
        "structure": structure,
        "profile_json": {
            "four_pillars": four_pillars_to_json(fp),
            "structure": structure.to_json(),
        },
    }
    _USER_STORE[user_id] = payload
    return payload["profile_json"]


def get_natal_structure(user_id: str) -> Dict[str, Any]:
    """Return the stored natal profile JSON for a user."""
    entry = _USER_STORE.get(user_id)
    if not entry:
        raise KeyError(f"user '{user_id}' not registered")
    return entry["profile_json"]


def get_daily_overlay(user_id: str, *, today_iso: str, timezone: str) -> Dict[str, Any]:
    """Compute today's overlay against a user's natal chart.

    Uses the stored natal StructureProfile (not re-derived from today's date).
    """
    entry = _USER_STORE.get(user_id)
    if not entry:
        raise KeyError(f"user '{user_id}' not registered")

    natal_structure: StructureProfile = entry["structure"]

    dt_today = datetime.fromisoformat(today_iso)
    today_fp = compute_four_pillars(dt_today, timezone)
    daily = compute_daily_overlay(natal_structure, today_fp)

    return {
        "today_pillars": four_pillars_to_json(today_fp),
        "daily_profile": daily.to_json(),
    }


def ask_bazi_question(user_id: str, question: str) -> Dict[str, Any]:
    """Return raw structural JSON that an LLM can use to answer.

    Does not perform language generation. Bundles relevant structured
    data so an outer agent/LLM can answer grounded in facts.
    """
    entry = _USER_STORE.get(user_id)
    if not entry:
        raise KeyError(f"user '{user_id}' not registered")

    return {
        "question": question,
        "natal_profile": entry["profile_json"],
    }
