"""Tests for Layer 2 — Structural Analyzer.

Verifies ten gods, interactions, strength, and 格局 detection
against known charts.
"""

import json
from datetime import datetime

from engine.pillars import compute_four_pillars
from engine.analyzer import analyze_structure


def _chart(y, m, d, h=12, mi=0, tz="Asia/Shanghai"):
    return compute_four_pillars(datetime(y, m, d, h, mi), tz)


# 庚午 辛巳 庚辰 癸未 — Day Master 庚 (金)
def test_day_master():
    fp = _chart(1990, 5, 15, 14, 30)
    s = analyze_structure(fp)
    assert s.day_master_stem == "庚"
    assert s.day_master_element == "金"
    assert s.day_master_yin_yang == "阳"


def test_ten_gods_count():
    fp = _chart(1990, 5, 15, 14, 30)
    s = analyze_structure(fp)
    main_gods = [tg for tg in s.ten_gods if not tg.is_hidden]
    assert len(main_gods) == 4  # one per pillar
    day_god = [tg for tg in main_gods if tg.position == "day"][0]
    assert day_god.ten_god_name == "日主"


def test_ten_gods_correct():
    fp = _chart(1990, 5, 15, 14, 30)
    s = analyze_structure(fp)
    main_gods = {tg.position: tg.ten_god_name for tg in s.ten_gods if not tg.is_hidden}
    # 庚 vs 庚 = 比肩, 辛 vs 庚 = 劫财, 癸 vs 庚 = 伤官
    assert main_gods["year"] == "比肩"    # 庚 vs 庚(日主)
    assert main_gods["month"] == "劫财"   # 辛 vs 庚
    assert main_gods["hour"] == "伤官"    # 癸 vs 庚


def test_hidden_ten_gods():
    fp = _chart(1990, 5, 15, 14, 30)
    s = analyze_structure(fp)
    hidden_gods = [tg for tg in s.ten_gods if tg.is_hidden]
    assert len(hidden_gods) > 0


def test_five_elements():
    fp = _chart(1990, 5, 15, 14, 30)
    s = analyze_structure(fp)
    assert s.five_elements["金"] > 0
    total = sum(s.five_elements.values())
    assert total > 0


def test_strength_assessment():
    fp = _chart(1990, 5, 15, 14, 30)
    s = analyze_structure(fp)
    assert s.strength.de_ling in ("旺", "相", "休", "囚", "死")
    assert 0 <= s.strength.score <= 1
    assert s.strength.label in ("极强", "偏强", "中和", "偏弱", "极弱")
    assert len(s.strength.rationale) > 0


def test_ge_ju():
    fp = _chart(1990, 5, 15, 14, 30)
    s = analyze_structure(fp)
    assert s.ge_ju is not None
    assert s.ge_ju.name != ""
    assert s.ge_ju.category in ("正格", "特殊格")


def test_interactions_detected():
    # 子午冲 chart: need a chart with 子 and 午 in branches
    # 2000-01-01 00:00 = 戊午日 壬子时 → day 午 vs hour 子 = 六冲
    fp = _chart(2000, 1, 1, 0, 0)
    s = analyze_structure(fp)
    chong = [ix for ix in s.interactions if ix.interaction_type == "六冲"]
    assert len(chong) > 0, f"Expected 六冲 for 午 vs 子, branches: day={fp.day.branch} hour={fp.hour.branch}"


def test_tags_generated():
    fp = _chart(1990, 5, 15, 14, 30)
    s = analyze_structure(fp)
    assert len(s.tags) > 0
    assert any("日主" in t for t in s.tags)


def test_json_serialization():
    fp = _chart(1990, 5, 15, 14, 30)
    s = analyze_structure(fp)
    j = s.to_json()
    serialized = json.dumps(j, ensure_ascii=False)
    assert "day_master" in serialized
    assert "ten_gods" in serialized
    assert "strength" in serialized


# Another known chart: 1985-10-08 06:00 (Asia/Shanghai)
# 乙丑 乙酉 庚辰 己卯
def test_chart_1985():
    fp = _chart(1985, 10, 8, 6, 0)
    s = analyze_structure(fp)
    assert s.day_master_stem == "庚"
    assert s.day_master_element == "金"


if __name__ == "__main__":
    test_day_master()
    test_ten_gods_count()
    test_ten_gods_correct()
    test_hidden_ten_gods()
    test_five_elements()
    test_strength_assessment()
    test_ge_ju()
    test_interactions_detected()
    test_tags_generated()
    test_json_serialization()
    test_chart_1985()
    print("All analyzer tests passed!")
