"""Layer 2 — Structural Analyzer (命理分析).

Takes deterministic FourPillars and produces a comprehensive StructureProfile
covering: Ten Gods, hidden stems, five-element distribution, branch/stem
interactions, Day Master strength (旺衰), and 格局 (pattern) recognition.

No natural-language generation — only structured data.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TypedDict

from .pillars import FourPillars, Pillar
from .reference import (
    STEM_ELEMENT,
    STEM_YIN_YANG,
    BRANCH_ELEMENT,
    HIDDEN_STEMS_RAW,
    SHENG_CYCLE,
    KE_CYCLE,
    SHENG_BY,
    KE_BY,
    LIU_HE,
    SAN_HE,
    SAN_HUI,
    LIU_CHONG,
    LIU_XING,
    LIU_HAI,
    LIU_PO,
    STEM_COMBO,
    STEM_CLASH,
    MONTH_STRENGTH,
    STRENGTH_RANK,
    Element,
    hidden_stems as get_hidden_stems,
    main_qi,
    ten_god,
    element_season_strength,
)


POSITIONS = ("year", "month", "day", "hour")
POSITION_LABELS = {"year": "年柱", "month": "月柱", "day": "日柱", "hour": "时柱"}


# ── Data structures ────────────────────────────────────────────────


@dataclass(frozen=True)
class TenGodEntry:
    position: str
    stem: str
    ten_god_name: str
    is_hidden: bool
    hidden_rank: str | None  # 本气/中气/余气, None for main stem


@dataclass(frozen=True)
class Interaction:
    interaction_type: str   # 六合/三合/三会/六冲/刑/六害/六破/天干合/天干冲
    elements: tuple[str, ...]
    positions: tuple[str, ...]
    result: str | None      # e.g. "合化为土", None for clashes
    sub_type: str | None    # e.g. "无恩之刑" for 刑


@dataclass(frozen=True)
class StrengthAssessment:
    de_ling: str            # 旺/相/休/囚/死 — seasonal strength
    de_di: int              # count of root stems in branches
    de_sheng: int           # count of stems that generate Day Master element
    de_zhu: int             # count of same-element stems
    score: float            # composite 0.0–1.0
    label: str              # 极强/偏强/中和/偏弱/极弱
    rationale: list[str]


@dataclass(frozen=True)
class GeJu:
    name: str               # e.g. "正官格", "食神格", "从强格"
    category: str           # "正格" or "特殊格"
    month_main_qi: str | None
    month_ten_god: str | None
    rationale: list[str]


class FiveElementCounts(TypedDict):
    木: float
    火: float
    土: float
    金: float
    水: float


class StructureProfileJSON(TypedDict):
    day_master: dict
    five_elements: FiveElementCounts
    ten_gods: list[dict]
    interactions: list[dict]
    strength: dict
    ge_ju: dict | None
    special_points: dict
    tags: list[str]


@dataclass
class StructureProfile:
    day_master_stem: str
    day_master_element: Element
    day_master_yin_yang: str
    five_elements: FiveElementCounts
    ten_gods: list[TenGodEntry]
    interactions: list[Interaction]
    strength: StrengthAssessment
    ge_ju: GeJu | None
    special_points: dict
    tags: list[str]

    def to_json(self) -> StructureProfileJSON:
        return StructureProfileJSON(
            day_master={
                "stem": self.day_master_stem,
                "element": self.day_master_element,
                "yin_yang": self.day_master_yin_yang,
            },
            five_elements=dict(self.five_elements),
            ten_gods=[
                {
                    "position": tg.position,
                    "stem": tg.stem,
                    "ten_god": tg.ten_god_name,
                    "is_hidden": tg.is_hidden,
                    "hidden_rank": tg.hidden_rank,
                }
                for tg in self.ten_gods
            ],
            interactions=[
                {
                    "type": ix.interaction_type,
                    "elements": list(ix.elements),
                    "positions": list(ix.positions),
                    "result": ix.result,
                    "sub_type": ix.sub_type,
                }
                for ix in self.interactions
            ],
            strength={
                "de_ling": self.strength.de_ling,
                "de_di": self.strength.de_di,
                "de_sheng": self.strength.de_sheng,
                "de_zhu": self.strength.de_zhu,
                "score": self.strength.score,
                "label": self.strength.label,
                "rationale": list(self.strength.rationale),
            },
            ge_ju={
                "name": self.ge_ju.name,
                "category": self.ge_ju.category,
                "month_main_qi": self.ge_ju.month_main_qi,
                "month_ten_god": self.ge_ju.month_ten_god,
                "rationale": list(self.ge_ju.rationale),
            } if self.ge_ju else None,
            special_points=dict(self.special_points),
            tags=list(self.tags),
        )


# ── Analysis functions ─────────────────────────────────────────────


def _collect_all_stems(pillars: FourPillars) -> list[tuple[str, str, str | None]]:
    """Return (position, stem, hidden_rank_or_None) for every stem in the chart.

    Includes the 4 heavenly stems plus all hidden stems from the 4 branches.
    """
    result: list[tuple[str, str, str | None]] = []
    ranks = ("本气", "中气", "余气")
    for pos in POSITIONS:
        p: Pillar = getattr(pillars, pos)
        result.append((pos, p.stem, None))
        branch_hidden = HIDDEN_STEMS_RAW.get(p.branch, {})
        for rank in ranks:
            s = branch_hidden.get(rank)
            if s:
                result.append((pos, s, rank))
    return result


def _count_five_elements(pillars: FourPillars) -> FiveElementCounts:
    """Count five-element presence with weighted hidden-stem contributions.

    Main stems get weight 1.0. Hidden stems: 本气 0.6, 中气 0.3, 余气 0.1.
    """
    weights: dict[str | None, float] = {
        None: 1.0,   # main stem
        "本气": 0.6,
        "中气": 0.3,
        "余气": 0.1,
    }
    counts: FiveElementCounts = {"木": 0.0, "火": 0.0, "土": 0.0, "金": 0.0, "水": 0.0}
    for _pos, stem, rank in _collect_all_stems(pillars):
        el = STEM_ELEMENT.get(stem)
        if el:
            counts[el] += weights.get(rank, 0.1)
    return counts


def _compute_ten_gods(pillars: FourPillars) -> list[TenGodEntry]:
    """Compute Ten Gods for every stem relative to the Day Master."""
    dm = pillars.day.stem
    entries: list[TenGodEntry] = []
    for pos, stem, rank in _collect_all_stems(pillars):
        if pos == "day" and rank is None:
            name = "日主"
        else:
            name = ten_god(dm, stem)
        entries.append(TenGodEntry(
            position=pos,
            stem=stem,
            ten_god_name=name,
            is_hidden=rank is not None,
            hidden_rank=rank,
        ))
    return entries


def _get_pillar_branches(pillars: FourPillars) -> dict[str, str]:
    return {pos: getattr(pillars, pos).branch for pos in POSITIONS}


def _get_pillar_stems(pillars: FourPillars) -> dict[str, str]:
    return {pos: getattr(pillars, pos).stem for pos in POSITIONS}


def _detect_branch_interactions(pillars: FourPillars) -> list[Interaction]:
    """Detect all branch-level interactions: 六合, 三合, 三会, 六冲, 刑, 害, 破."""
    branches = _get_pillar_branches(pillars)
    pos_list = list(POSITIONS)
    branch_list = [branches[p] for p in pos_list]
    results: list[Interaction] = []

    # 六合 — pairwise
    for i in range(len(pos_list)):
        for j in range(i + 1, len(pos_list)):
            b1, b2 = branch_list[i], branch_list[j]
            for he in LIU_HE:
                pair = set(he["branches"])
                if {b1, b2} == pair:
                    results.append(Interaction(
                        interaction_type="六合",
                        elements=(b1, b2),
                        positions=(pos_list[i], pos_list[j]),
                        result=f"合化为{he['result']}",
                        sub_type=None,
                    ))

    # 三合 — any three branches present
    for san in SAN_HE:
        target = set(san["branches"])
        matched_pos = [p for p in pos_list if branches[p] in target]
        matched_branches = {branches[p] for p in matched_pos}
        if matched_branches == target and len(matched_pos) >= 3:
            results.append(Interaction(
                interaction_type="三合",
                elements=tuple(san["branches"]),
                positions=tuple(matched_pos[:3]),
                result=f"合化为{san['result']}局",
                sub_type=None,
            ))
        elif len(matched_branches) == 2 and len(matched_pos) >= 2:
            results.append(Interaction(
                interaction_type="三合(半合)",
                elements=tuple(sorted(matched_branches)),
                positions=tuple(matched_pos[:2]),
                result=f"半合{san['result']}局",
                sub_type=None,
            ))

    # 三会 — any three branches present
    for hui in SAN_HUI:
        target = set(hui["branches"])
        matched_pos = [p for p in pos_list if branches[p] in target]
        matched_branches = {branches[p] for p in matched_pos}
        if matched_branches == target and len(matched_pos) >= 3:
            results.append(Interaction(
                interaction_type="三会",
                elements=tuple(hui["branches"]),
                positions=tuple(matched_pos[:3]),
                result=f"会{hui['result']}局",
                sub_type=None,
            ))

    # 六冲 — pairwise
    for i in range(len(pos_list)):
        for j in range(i + 1, len(pos_list)):
            b1, b2 = branch_list[i], branch_list[j]
            for chong in LIU_CHONG:
                if {b1, b2} == set(chong):
                    results.append(Interaction(
                        interaction_type="六冲",
                        elements=(b1, b2),
                        positions=(pos_list[i], pos_list[j]),
                        result=None,
                        sub_type=None,
                    ))

    # 六刑 — pairwise (including self-punishment for duplicates)
    for xing_type, pairs in LIU_XING.items():
        for pair in pairs:
            for i in range(len(pos_list)):
                for j in range(i + 1, len(pos_list)):
                    if pair[0] == pair[1]:
                        # Self-punishment: same branch in two positions
                        if branch_list[i] == pair[0] and branch_list[j] == pair[0]:
                            results.append(Interaction(
                                interaction_type="刑",
                                elements=(pair[0], pair[1]),
                                positions=(pos_list[i], pos_list[j]),
                                result=None,
                                sub_type=xing_type,
                            ))
                    else:
                        if branch_list[i] == pair[0] and branch_list[j] == pair[1]:
                            results.append(Interaction(
                                interaction_type="刑",
                                elements=(pair[0], pair[1]),
                                positions=(pos_list[i], pos_list[j]),
                                result=None,
                                sub_type=xing_type,
                            ))

    # 六害 — pairwise
    for i in range(len(pos_list)):
        for j in range(i + 1, len(pos_list)):
            b1, b2 = branch_list[i], branch_list[j]
            for hai in LIU_HAI:
                if {b1, b2} == set(hai):
                    results.append(Interaction(
                        interaction_type="六害",
                        elements=(b1, b2),
                        positions=(pos_list[i], pos_list[j]),
                        result=None,
                        sub_type=None,
                    ))

    # 六破 — pairwise
    for i in range(len(pos_list)):
        for j in range(i + 1, len(pos_list)):
            b1, b2 = branch_list[i], branch_list[j]
            for po in LIU_PO:
                if {b1, b2} == set(po):
                    results.append(Interaction(
                        interaction_type="六破",
                        elements=(b1, b2),
                        positions=(pos_list[i], pos_list[j]),
                        result=None,
                        sub_type=None,
                    ))

    return results


def _detect_stem_interactions(pillars: FourPillars) -> list[Interaction]:
    """Detect heavenly stem combinations (天干合) and clashes (天干冲)."""
    stems = _get_pillar_stems(pillars)
    pos_list = list(POSITIONS)
    results: list[Interaction] = []

    for i in range(len(pos_list)):
        for j in range(i + 1, len(pos_list)):
            s1 = stems[pos_list[i]]
            s2 = stems[pos_list[j]]

            for combo in STEM_COMBO:
                if {s1, s2} == set(combo["stems"]):
                    results.append(Interaction(
                        interaction_type="天干合",
                        elements=(s1, s2),
                        positions=(pos_list[i], pos_list[j]),
                        result=f"合化为{combo['result']}",
                        sub_type=None,
                    ))

            for clash in STEM_CLASH:
                if {s1, s2} == set(clash):
                    results.append(Interaction(
                        interaction_type="天干冲",
                        elements=(s1, s2),
                        positions=(pos_list[i], pos_list[j]),
                        result=None,
                        sub_type=None,
                    ))

    return results


def _assess_strength(pillars: FourPillars, five_elements: FiveElementCounts) -> StrengthAssessment:
    """Assess Day Master strength via 得令/得地/得生/得助.

    Scoring:
        得令 (seasonal)   — up to 0.40 of total score
        得地 (root)       — up to 0.30
        得生 (generating) — up to 0.15
        得助 (same elem)  — up to 0.15
    """
    dm_stem = pillars.day.stem
    dm_element = STEM_ELEMENT[dm_stem]
    month_branch = pillars.month.branch

    # 得令 — seasonal strength of Day Master element
    de_ling = element_season_strength(dm_element, month_branch)
    de_ling_score = STRENGTH_RANK.get(de_ling, 2) / 4.0  # normalize to 0-1

    # 得地 — count root appearances in branch hidden stems (excluding day stem itself)
    de_di_count = 0
    rationale: list[str] = []
    for pos in POSITIONS:
        p: Pillar = getattr(pillars, pos)
        for hs in get_hidden_stems(p.branch):
            if STEM_ELEMENT.get(hs) == dm_element:
                de_di_count += 1
    if de_di_count > 0:
        rationale.append(f"日主{dm_element}在地支藏干中有{de_di_count}个根")

    # 得生 — stems whose element generates Day Master element
    generating_element = SHENG_BY[dm_element]
    de_sheng_count = 0
    for pos in POSITIONS:
        p = getattr(pillars, pos)
        if STEM_ELEMENT.get(p.stem) == generating_element:
            de_sheng_count += 1
    if de_sheng_count > 0:
        rationale.append(f"{generating_element}生{dm_element}: {de_sheng_count}个天干")

    # 得助 — stems of the same element (excluding Day Master itself)
    de_zhu_count = 0
    for pos in POSITIONS:
        if pos == "day":
            continue
        p = getattr(pillars, pos)
        if STEM_ELEMENT.get(p.stem) == dm_element:
            de_zhu_count += 1
    if de_zhu_count > 0:
        rationale.append(f"同元素{dm_element}天干: {de_zhu_count}个")

    rationale.insert(0, f"月令{month_branch}: 日主{dm_element}为{de_ling}")

    # Composite score
    de_di_norm = min(de_di_count / 4.0, 1.0)
    de_sheng_norm = min(de_sheng_count / 3.0, 1.0)
    de_zhu_norm = min(de_zhu_count / 3.0, 1.0)

    score = (
        de_ling_score * 0.40
        + de_di_norm * 0.30
        + de_sheng_norm * 0.15
        + de_zhu_norm * 0.15
    )

    if score >= 0.75:
        label = "极强"
    elif score >= 0.55:
        label = "偏强"
    elif score >= 0.40:
        label = "中和"
    elif score >= 0.25:
        label = "偏弱"
    else:
        label = "极弱"

    return StrengthAssessment(
        de_ling=de_ling,
        de_di=de_di_count,
        de_sheng=de_sheng_count,
        de_zhu=de_zhu_count,
        score=round(score, 3),
        label=label,
        rationale=rationale,
    )


def _determine_ge_ju(
    pillars: FourPillars,
    ten_gods: list[TenGodEntry],
    strength: StrengthAssessment,
) -> GeJu | None:
    """Determine the chart's 格局 (pattern).

    Standard method:
    1. Find the month branch's 本气 (main qi hidden stem).
    2. Check if it 透干 (appears as a heavenly stem in any pillar).
    3. Its Ten God relationship to the Day Master names the pattern.
    4. If 本气 doesn't appear, try 中气 then 余气.
    5. If nothing is transparent, use 本气 directly.

    Special patterns (从格) are detected based on extreme strength.
    """
    dm = pillars.day.stem
    month_branch = pillars.month.branch
    rationale: list[str] = []

    # Special patterns based on extreme strength
    if strength.label == "极强":
        helpers = sum(1 for tg in ten_gods
                      if tg.ten_god_name in ("比肩", "劫财", "偏印", "正印")
                      and not tg.is_hidden)
        controllers = sum(1 for tg in ten_gods
                          if tg.ten_god_name in ("正官", "七杀", "偏财", "正财")
                          and not tg.is_hidden and tg.position != "day")
        if controllers == 0:
            rationale.append("日主极强且天干无克泄财星")
            return GeJu(
                name="从强格",
                category="特殊格",
                month_main_qi=main_qi(month_branch),
                month_ten_god=None,
                rationale=rationale,
            )

    if strength.label == "极弱":
        helpers = sum(1 for tg in ten_gods
                      if tg.ten_god_name in ("比肩", "劫财", "偏印", "正印")
                      and not tg.is_hidden and tg.position != "day")
        if helpers == 0:
            dominant_god = _find_dominant_ten_god(ten_gods)
            rationale.append("日主极弱且天干无印比帮扶")
            if dominant_god in ("偏财", "正财"):
                name = "从财格"
            elif dominant_god in ("正官", "七杀"):
                name = "从杀格"
            elif dominant_god in ("食神", "伤官"):
                name = "从儿格"
            else:
                name = "从弱格"
            return GeJu(
                name=name,
                category="特殊格",
                month_main_qi=main_qi(month_branch),
                month_ten_god=None,
                rationale=rationale,
            )

    # Standard 格局: check month branch hidden stems for 透干
    hidden = HIDDEN_STEMS_RAW.get(month_branch, {})
    transparent_stem = None
    transparent_rank = None

    exposed_stems = {getattr(pillars, pos).stem for pos in POSITIONS if pos != "day"}

    for rank in ("本气", "中气", "余气"):
        hs = hidden.get(rank)
        if hs and hs in exposed_stems and hs != dm:
            transparent_stem = hs
            transparent_rank = rank
            break

    if transparent_stem is None:
        # Nothing is transparent; fall back to 本气
        transparent_stem = hidden.get("本气")
        transparent_rank = "本气"
        if transparent_stem == dm:
            transparent_stem = hidden.get("中气")
            transparent_rank = "中气"
        rationale.append(f"月支{month_branch}藏干未透, 取{transparent_rank}")
    else:
        rationale.append(f"月支{month_branch}{transparent_rank}{transparent_stem}透干")

    if transparent_stem is None:
        return None

    god = ten_god(dm, transparent_stem)
    rationale.append(f"{transparent_stem}为日主{dm}之{god}")

    GE_JU_MAP = {
        "正官": "正官格",
        "七杀": "七杀格",
        "正印": "正印格",
        "偏印": "偏印格",
        "正财": "正财格",
        "偏财": "偏财格",
        "食神": "食神格",
        "伤官": "伤官格",
        "比肩": "建禄格",
        "劫财": "阳刃格",
    }

    name = GE_JU_MAP.get(god, f"{god}格")

    return GeJu(
        name=name,
        category="正格",
        month_main_qi=main_qi(month_branch),
        month_ten_god=god,
        rationale=rationale,
    )


def _find_dominant_ten_god(ten_gods: list[TenGodEntry]) -> str:
    """Find the most frequently occurring non-日主 ten god among main stems."""
    from collections import Counter
    counts = Counter(
        tg.ten_god_name
        for tg in ten_gods
        if not tg.is_hidden and tg.ten_god_name != "日主"
    )
    if not counts:
        return "未知"
    return counts.most_common(1)[0][0]


def _generate_tags(
    dm_element: Element,
    five_elements: FiveElementCounts,
    strength: StrengthAssessment,
    interactions: list[Interaction],
    ge_ju: GeJu | None,
) -> list[str]:
    """Generate structural tags summarizing the chart's notable features."""
    tags: list[str] = []

    tags.append(f"日主{dm_element}")
    tags.append(f"身{strength.label}")

    # Dominant element
    max_el = max(five_elements, key=lambda k: five_elements[k])
    tags.append(f"{max_el}旺")

    # Missing or very weak elements
    for el, count in five_elements.items():
        if count == 0:
            tags.append(f"缺{el}")
        elif count < 0.5:
            tags.append(f"{el}弱")

    # Interaction summary tags
    interaction_types = {ix.interaction_type for ix in interactions}
    if "六冲" in interaction_types:
        tags.append("有冲")
    if "刑" in interaction_types:
        tags.append("有刑")
    if "六合" in interaction_types or "三合" in interaction_types:
        tags.append("有合")
    if "天干合" in interaction_types:
        tags.append("天干有合")

    if ge_ju:
        tags.append(ge_ju.name)

    return tags


# ── Public API ─────────────────────────────────────────────────────


def analyze_structure(pillars: FourPillars) -> StructureProfile:
    """Produce a comprehensive structural analysis of a Four Pillars chart."""

    dm_stem = pillars.day.stem
    dm_element = STEM_ELEMENT[dm_stem]
    dm_yy = STEM_YIN_YANG[dm_stem]

    five_elements = _count_five_elements(pillars)
    ten_gods = _compute_ten_gods(pillars)

    branch_interactions = _detect_branch_interactions(pillars)
    stem_interactions = _detect_stem_interactions(pillars)
    all_interactions = branch_interactions + stem_interactions

    strength = _assess_strength(pillars, five_elements)
    ge_ju = _determine_ge_ju(pillars, ten_gods, strength)

    tags = _generate_tags(dm_element, five_elements, strength, all_interactions, ge_ju)

    special_points = {
        "tai_yuan": pillars.tai_yuan,
        "tai_yuan_na_yin": pillars.tai_yuan_na_yin,
        "ming_gong": pillars.ming_gong,
        "ming_gong_na_yin": pillars.ming_gong_na_yin,
        "shen_gong": pillars.shen_gong,
        "shen_gong_na_yin": pillars.shen_gong_na_yin,
    }

    return StructureProfile(
        day_master_stem=dm_stem,
        day_master_element=dm_element,
        day_master_yin_yang=dm_yy,
        five_elements=five_elements,
        ten_gods=ten_gods,
        interactions=all_interactions,
        strength=strength,
        ge_ju=ge_ju,
        special_points=special_points,
        tags=tags,
    )
