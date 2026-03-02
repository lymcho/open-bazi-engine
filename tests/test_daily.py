"""Tests for Layer 3 — Daily Overlay."""

import json
from datetime import datetime

from engine.pillars import compute_four_pillars
from engine.analyzer import analyze_structure
from engine.daily import compute_daily_overlay


def test_daily_overlay_basic():
    natal_fp = compute_four_pillars(datetime(1990, 5, 15, 14, 30), "Asia/Shanghai")
    natal = analyze_structure(natal_fp)

    today_fp = compute_four_pillars(datetime(2026, 2, 28, 12, 0), "Asia/Shanghai")
    daily = compute_daily_overlay(natal, today_fp)

    assert daily.natal_day_master == "庚"
    assert daily.natal_element == "金"
    assert daily.today_day_stem != ""
    assert daily.ten_god_of_day != ""
    assert 0 <= daily.support_score <= 1
    assert 0 <= daily.conflict_score <= 1
    assert 0 <= daily.energy_score <= 1
    assert len(daily.key_triggers) > 0


def test_daily_json_serialization():
    natal_fp = compute_four_pillars(datetime(1990, 5, 15, 14, 30), "Asia/Shanghai")
    natal = analyze_structure(natal_fp)
    today_fp = compute_four_pillars(datetime(2026, 2, 28, 12, 0), "Asia/Shanghai")
    daily = compute_daily_overlay(natal, today_fp)

    j = daily.to_json()
    serialized = json.dumps(j, ensure_ascii=False)
    assert "ten_god_of_day" in serialized
    assert "support_score" in serialized


def test_daily_overlay_different_days():
    natal_fp = compute_four_pillars(datetime(1990, 5, 15, 14, 30), "Asia/Shanghai")
    natal = analyze_structure(natal_fp)

    day1_fp = compute_four_pillars(datetime(2026, 3, 1, 12, 0), "Asia/Shanghai")
    day2_fp = compute_four_pillars(datetime(2026, 3, 2, 12, 0), "Asia/Shanghai")
    d1 = compute_daily_overlay(natal, day1_fp)
    d2 = compute_daily_overlay(natal, day2_fp)

    # Different days should produce different overlays (different day stems)
    assert d1.today_day_stem != d2.today_day_stem or d1.today_day_branch != d2.today_day_branch


if __name__ == "__main__":
    test_daily_overlay_basic()
    test_daily_json_serialization()
    test_daily_overlay_different_days()
    print("All daily tests passed!")
