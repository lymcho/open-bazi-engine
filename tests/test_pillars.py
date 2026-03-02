"""Tests for Layer 1 — Four Pillars engine.

Verifies pillar calculations against known charts.
Reference charts cross-checked with traditional 万年历 sources.
"""

import json
from datetime import datetime

from engine.pillars import compute_four_pillars, four_pillars_to_json


# Known chart: 1990-05-15 14:30 (Asia/Shanghai)
# Expected: 庚午 辛巳 庚辰 癸未
def test_known_chart_1990():
    fp = compute_four_pillars(datetime(1990, 5, 15, 14, 30), "Asia/Shanghai")
    assert fp.year.stem == "庚" and fp.year.branch == "午"
    assert fp.month.stem == "辛" and fp.month.branch == "巳"
    assert fp.day.stem == "庚" and fp.day.branch == "辰"
    assert fp.hour.stem == "癸" and fp.hour.branch == "未"


# Known chart: 2000-01-01 00:00 (Asia/Shanghai)
# Before 立春 so still 己卯 year
# Expected: 己卯 丙子 戊午 壬子
def test_known_chart_2000_new_year():
    fp = compute_four_pillars(datetime(2000, 1, 1, 0, 0), "Asia/Shanghai")
    assert fp.year.stem == "己" and fp.year.branch == "卯"
    assert fp.month.stem == "丙" and fp.month.branch == "子"
    assert fp.day.stem == "戊" and fp.day.branch == "午"


# Test that Li Chun boundary works: Feb 4 2000 is Li Chun for 庚辰 year
# Someone born Feb 3 should still be 己卯 year
def test_li_chun_boundary():
    before = compute_four_pillars(datetime(2000, 2, 3, 12, 0), "Asia/Shanghai")
    assert before.year.stem == "己", f"Expected 己 before Li Chun, got {before.year.stem}"

    after = compute_four_pillars(datetime(2000, 2, 5, 12, 0), "Asia/Shanghai")
    assert after.year.stem == "庚", f"Expected 庚 after Li Chun, got {after.year.stem}"


# Hidden stems should be populated from lunar_python
def test_hidden_stems_populated():
    fp = compute_four_pillars(datetime(1990, 5, 15, 14, 30), "Asia/Shanghai")
    assert len(fp.day.hidden_stems) > 0, "Day pillar should have hidden stems"
    # 辰 contains 戊乙癸
    assert "戊" in fp.day.hidden_stems
    assert "乙" in fp.day.hidden_stems
    assert "癸" in fp.day.hidden_stems


# Ten gods should be set
def test_ten_gods_populated():
    fp = compute_four_pillars(datetime(1990, 5, 15, 14, 30), "Asia/Shanghai")
    assert fp.day.ten_god == "日主"
    assert fp.year.ten_god != ""
    assert fp.month.ten_god != ""
    assert fp.hour.ten_god != ""


# Na Yin
def test_na_yin():
    fp = compute_four_pillars(datetime(1990, 5, 15, 14, 30), "Asia/Shanghai")
    assert fp.year.na_yin == "路旁土"


# Special points
def test_special_points():
    fp = compute_four_pillars(datetime(1990, 5, 15, 14, 30), "Asia/Shanghai")
    assert fp.tai_yuan == "壬申"
    assert fp.ming_gong != ""
    assert fp.shen_gong != ""


# JSON serialization round-trip
def test_json_serialization():
    fp = compute_four_pillars(datetime(1990, 5, 15, 14, 30), "Asia/Shanghai")
    j = four_pillars_to_json(fp)
    # Should be JSON-serializable
    serialized = json.dumps(j, ensure_ascii=False)
    assert "庚" in serialized
    assert "午" in serialized


# Different timezone
def test_timezone_handling():
    fp_shanghai = compute_four_pillars(datetime(1990, 5, 15, 14, 30), "Asia/Shanghai")
    fp_ny = compute_four_pillars(datetime(1990, 5, 15, 2, 30), "America/New_York")
    # Same UTC moment should give same pillars
    assert fp_shanghai.day.stem == fp_ny.day.stem


# Zi hour test (23:00-01:00)
def test_zi_hour():
    fp = compute_four_pillars(datetime(1990, 5, 15, 23, 30), "Asia/Shanghai")
    assert fp.hour.branch == "子"


if __name__ == "__main__":
    test_known_chart_1990()
    test_known_chart_2000_new_year()
    test_li_chun_boundary()
    test_hidden_stems_populated()
    test_ten_gods_populated()
    test_na_yin()
    test_special_points()
    test_json_serialization()
    test_timezone_handling()
    test_zi_hour()
    print("All pillar tests passed!")
