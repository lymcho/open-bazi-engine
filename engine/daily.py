"""Layer 3 — Daily Overlay Engine (日运分析).

Compares today's pillars with a natal StructureProfile using proper
Ten God interactions, element relationships, and branch-level analysis.
Produces a DailyProfile with structured scores, triggers, and tags.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TypedDict

from .pillars import FourPillars, Pillar
from .analyzer import StructureProfile, _detect_branch_interactions, _detect_stem_interactions
from .reference import (
    STEM_ELEMENT,
    BRANCH_ELEMENT,
    SHENG_CYCLE,
    KE_CYCLE,
    SHENG_BY,
    KE_BY,
    LIU_HE,
    LIU_CHONG,
    STRENGTH_RANK,
    Element,
    ten_god,
    element_season_strength,
    hidden_stems,
)


@dataclass(frozen=True)
class DayInteraction:
    description: str
    effect: str       # "support" | "conflict" | "neutral"
    weight: float     # magnitude 0–1


class DailyProfileJSON(TypedDict):
    today_day_stem: str
    today_day_branch: str
    today_element: str
    natal_day_master: str
    natal_element: str
    ten_god_of_day: str
    support_score: float
    conflict_score: float
    energy_score: float
    interactions: list[dict]
    opportunity_tags: list[str]
    caution_tags: list[str]
    key_triggers: list[str]


@dataclass
class DailyProfile:
    today_day_stem: str
    today_day_branch: str
    today_element: Element
    natal_day_master: str
    natal_element: Element
    ten_god_of_day: str
    support_score: float
    conflict_score: float
    energy_score: float
    interactions: list[DayInteraction]
    opportunity_tags: list[str]
    caution_tags: list[str]
    key_triggers: list[str]

    def to_json(self) -> DailyProfileJSON:
        return DailyProfileJSON(
            today_day_stem=self.today_day_stem,
            today_day_branch=self.today_day_branch,
            today_element=self.today_element,
            natal_day_master=self.natal_day_master,
            natal_element=self.natal_element,
            ten_god_of_day=self.ten_god_of_day,
            support_score=round(self.support_score, 3),
            conflict_score=round(self.conflict_score, 3),
            energy_score=round(self.energy_score, 3),
            interactions=[
                {"description": ix.description, "effect": ix.effect, "weight": ix.weight}
                for ix in self.interactions
            ],
            opportunity_tags=list(self.opportunity_tags),
            caution_tags=list(self.caution_tags),
            key_triggers=list(self.key_triggers),
        )


# ── Ten God effect mapping ─────────────────────────────────────────

_TEN_GOD_EFFECTS: dict[str, dict] = {
    "比肩": {"effect": "support", "weight": 0.4, "opp": ["协作", "同道中人"], "cau": []},
    "劫财": {"effect": "conflict", "weight": 0.3, "opp": ["竞争激励"], "cau": ["争财", "冲动消费"]},
    "食神": {"effect": "support", "weight": 0.5, "opp": ["创作", "表达", "美食"], "cau": []},
    "伤官": {"effect": "conflict", "weight": 0.4, "opp": ["创新突破"], "cau": ["口舌是非", "冒犯上级"]},
    "偏财": {"effect": "support", "weight": 0.5, "opp": ["偏财运", "社交", "投资机会"], "cau": []},
    "正财": {"effect": "support", "weight": 0.4, "opp": ["正财运", "稳定收入"], "cau": []},
    "七杀": {"effect": "conflict", "weight": 0.5, "opp": ["魄力", "决断力"], "cau": ["压力大", "小人"]},
    "正官": {"effect": "neutral", "weight": 0.3, "opp": ["贵人", "规范行事"], "cau": ["拘束感"]},
    "偏印": {"effect": "support", "weight": 0.3, "opp": ["灵感", "学习", "贵人暗助"], "cau": ["想太多"]},
    "正印": {"effect": "support", "weight": 0.5, "opp": ["贵人明助", "学业", "长辈关爱"], "cau": []},
}


def _element_relationship_score(natal_el: Element, today_el: Element) -> tuple[float, float, str]:
    """Return (support_delta, conflict_delta, description) for element relationship."""
    if natal_el == today_el:
        return 0.3, 0.0, f"{today_el}助{natal_el}(同元素)"
    if SHENG_CYCLE.get(today_el) == natal_el:
        return 0.0, 0.3, f"{today_el}泄{natal_el}(我生)"
    if SHENG_BY.get(natal_el) == today_el:
        return 0.4, 0.0, f"{today_el}生{natal_el}(生我)"
    if KE_CYCLE.get(today_el) == natal_el:
        return 0.0, 0.4, f"{today_el}克{natal_el}(克我)"
    if KE_BY.get(natal_el) == today_el:
        return 0.2, 0.1, f"{today_el}被{natal_el}克(我克)"
    return 0.0, 0.0, "无直接关系"


def _branch_clash_check(natal_branch: str, today_branch: str) -> str | None:
    """Check if natal day branch and today's day branch clash."""
    for pair in LIU_CHONG:
        if {natal_branch, today_branch} == set(pair):
            return f"{natal_branch}{today_branch}相冲"
    return None


def _branch_harmony_check(natal_branch: str, today_branch: str) -> str | None:
    """Check if natal day branch and today's day branch form a harmony."""
    for he in LIU_HE:
        if {natal_branch, today_branch} == set(he["branches"]):
            return f"{natal_branch}{today_branch}六合化{he['result']}"
    return None


def compute_daily_overlay(natal: StructureProfile, today_pillars: FourPillars) -> DailyProfile:
    """Compute a daily overlay comparing today's pillars against a natal chart.

    Analysis covers:
    - Ten God of today's day stem relative to natal Day Master
    - Five-element relationship between today and natal
    - Day branch interactions (clash, harmony)
    - Day Master seasonal strength on this day
    """
    natal_dm = natal.day_master_stem
    natal_el = natal.day_master_element
    today_stem = today_pillars.day.stem
    today_branch = today_pillars.day.branch
    today_el = STEM_ELEMENT[today_stem]

    # Core: Ten God of today's day stem
    god = ten_god(natal_dm, today_stem)
    god_info = _TEN_GOD_EFFECTS.get(god, {
        "effect": "neutral", "weight": 0.2, "opp": [], "cau": [],
    })

    interactions: list[DayInteraction] = []
    opportunity_tags: list[str] = list(god_info["opp"])
    caution_tags: list[str] = list(god_info["cau"])
    key_triggers: list[str] = [f"日干{today_stem}({today_el})为日主{natal_dm}之{god}"]

    # Ten God effect
    base_support = 0.5
    base_conflict = 0.2

    if god_info["effect"] == "support":
        base_support += god_info["weight"] * 0.4
    elif god_info["effect"] == "conflict":
        base_conflict += god_info["weight"] * 0.4

    interactions.append(DayInteraction(
        description=f"今日十神: {god}",
        effect=god_info["effect"],
        weight=god_info["weight"],
    ))

    # Element relationship
    el_sup, el_con, el_desc = _element_relationship_score(natal_el, today_el)
    base_support += el_sup * 0.3
    base_conflict += el_con * 0.3
    interactions.append(DayInteraction(
        description=el_desc,
        effect="support" if el_sup > el_con else ("conflict" if el_con > el_sup else "neutral"),
        weight=max(el_sup, el_con),
    ))
    if el_desc:
        key_triggers.append(el_desc)

    # Branch interactions — natal day branch vs today day branch
    natal_day_branch = None
    for tg in natal.ten_gods:
        if tg.position == "day" and not tg.is_hidden:
            break
    # We need the natal day branch; extract from special_points or reconstruct
    # For simplicity, we check clash/harmony using branch element comparison
    # In a full implementation, the natal FourPillars would be passed directly.
    # Here we use the natal structure's tags to infer.

    clash = _branch_clash_check(
        _infer_natal_day_branch(natal), today_branch
    )
    if clash:
        base_conflict += 0.3
        interactions.append(DayInteraction(description=clash, effect="conflict", weight=0.6))
        caution_tags.append("日支相冲")
        key_triggers.append(clash)

    harmony = _branch_harmony_check(
        _infer_natal_day_branch(natal), today_branch
    )
    if harmony:
        base_support += 0.2
        interactions.append(DayInteraction(description=harmony, effect="support", weight=0.4))
        opportunity_tags.append("日支六合")
        key_triggers.append(harmony)

    # Seasonal context — how strong is Day Master today
    today_month_branch = today_pillars.month.branch
    seasonal = element_season_strength(natal_el, today_month_branch)
    if STRENGTH_RANK.get(seasonal, 2) >= 3:
        base_support += 0.1
        interactions.append(DayInteraction(
            description=f"日主{natal_el}当月为{seasonal}", effect="support", weight=0.2,
        ))
    elif STRENGTH_RANK.get(seasonal, 2) <= 1:
        base_conflict += 0.1
        interactions.append(DayInteraction(
            description=f"日主{natal_el}当月为{seasonal}", effect="conflict", weight=0.2,
        ))

    # Clamp scores
    support_score = max(0.0, min(1.0, base_support))
    conflict_score = max(0.0, min(1.0, base_conflict))
    energy_score = max(0.0, min(1.0, support_score - conflict_score + 0.5))

    return DailyProfile(
        today_day_stem=today_stem,
        today_day_branch=today_branch,
        today_element=today_el,
        natal_day_master=natal_dm,
        natal_element=natal_el,
        ten_god_of_day=god,
        support_score=support_score,
        conflict_score=conflict_score,
        energy_score=energy_score,
        interactions=interactions,
        opportunity_tags=opportunity_tags,
        caution_tags=caution_tags,
        key_triggers=key_triggers,
    )


def _infer_natal_day_branch(natal: StructureProfile) -> str:
    """Extract natal day branch from the ten_gods list (hidden stems encode the branch info).

    Falls back to empty string if not determinable.
    """
    for tg in natal.ten_gods:
        if tg.position == "day" and tg.is_hidden and tg.hidden_rank == "本气":
            from .reference import HIDDEN_STEMS_RAW
            for branch, data in HIDDEN_STEMS_RAW.items():
                if data.get("本气") == tg.stem:
                    return branch
    return ""
