"""Reference data loader and constants for the Bazi engine.

Loads canonical 命理学 tables from tables/ JSON and exposes them
as typed Python structures for use by pillars, analyzer, and daily modules.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

Element = Literal["木", "火", "土", "金", "水"]

_TABLES_DIR = Path(__file__).resolve().parent.parent / "tables"


def _load(name: str) -> dict:
    with open(_TABLES_DIR / name, encoding="utf-8") as f:
        return json.load(f)


_stems_data = _load("stems.json")
_branches_data = _load("branches.json")
_hidden_data = _load("hidden_stems.json")
_relations_data = _load("relations.json")

# ── Heavenly Stems (天干) ──────────────────────────────────────────

TIAN_GAN: list[str] = _stems_data["天干"]
STEM_YIN_YANG: dict[str, str] = _stems_data["阴阳"]
STEM_ELEMENT: dict[str, Element] = _stems_data["五行"]

STEM_COMBO: list[dict] = _stems_data["天干五合"]
STEM_CLASH: list[list[str]] = _stems_data["天干冲"]

# ── Earthly Branches (地支) ────────────────────────────────────────

DI_ZHI: list[str] = _branches_data["地支"]
BRANCH_YIN_YANG: dict[str, str] = _branches_data["阴阳"]
BRANCH_ELEMENT: dict[str, Element] = _branches_data["五行"]
MONTH_STRENGTH: dict[str, dict[str, str]] = _branches_data["月令五行旺衰"]

# ── Hidden Stems (地支藏干) ────────────────────────────────────────

HIDDEN_STEMS_RAW: dict[str, dict] = _hidden_data


def hidden_stems(branch: str) -> list[str]:
    """Return the hidden stems for a branch, ordered 本气 → 中气 → 余气."""
    entry = HIDDEN_STEMS_RAW.get(branch, {})
    return [v for v in [entry.get("本气"), entry.get("中气"), entry.get("余气")] if v]


def main_qi(branch: str) -> str | None:
    """Return the 本气 (main qi) hidden stem for a branch."""
    return HIDDEN_STEMS_RAW.get(branch, {}).get("本气")

# ── Branch Relations (地支关系) ────────────────────────────────────

LIU_HE: list[dict] = _relations_data["六合"]
SAN_HE: list[dict] = _relations_data["三合"]
SAN_HUI: list[dict] = _relations_data["三会"]
LIU_CHONG: list[list[str]] = _relations_data["六冲"]
LIU_XING: dict[str, list] = _relations_data["六刑"]
LIU_HAI: list[list[str]] = _relations_data["六害"]
LIU_PO: list[list[str]] = _relations_data["六破"]

SHENG_CYCLE: dict[str, str] = _relations_data["五行相生"]
KE_CYCLE: dict[str, str] = _relations_data["五行相克"]

# ── Reverse lookups ────────────────────────────────────────────────

# What generates this element
SHENG_BY: dict[str, str] = {v: k for k, v in SHENG_CYCLE.items()}
# What controls this element
KE_BY: dict[str, str] = {v: k for k, v in KE_CYCLE.items()}


# ── Ten Gods (十神) ────────────────────────────────────────────────

def ten_god(day_master: str, other_stem: str) -> str:
    """Derive the Ten God (十神) relationship of other_stem relative to day_master.

    Uses the standard element + yin/yang polarity rules.
    """
    if day_master == other_stem:
        return "比肩"

    dm_el = STEM_ELEMENT[day_master]
    dm_yy = STEM_YIN_YANG[day_master]
    ot_el = STEM_ELEMENT[other_stem]
    ot_yy = STEM_YIN_YANG[other_stem]

    same_polarity = dm_yy == ot_yy

    if dm_el == ot_el:
        return "比肩" if same_polarity else "劫财"
    if SHENG_CYCLE[dm_el] == ot_el:
        return "食神" if same_polarity else "伤官"
    if SHENG_BY[dm_el] == ot_el:
        return "偏印" if same_polarity else "正印"
    if KE_CYCLE[dm_el] == ot_el:
        return "偏财" if same_polarity else "正财"
    if KE_BY[dm_el] == ot_el:
        return "七杀" if same_polarity else "正官"

    return "未知"


# ── Strength helpers ───────────────────────────────────────────────

STRENGTH_RANK = {"旺": 4, "相": 3, "休": 2, "囚": 1, "死": 0}


def element_season_strength(element: Element, month_branch: str) -> str:
    """Return 旺/相/休/囚/死 for an element in a given month branch."""
    mapping = MONTH_STRENGTH.get(month_branch, {})
    for rank, el in mapping.items():
        if el == element:
            return rank
    return "休"
