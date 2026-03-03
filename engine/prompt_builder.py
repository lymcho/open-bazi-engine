"""Layer 4 — LLM Prompt Builder.

Serializes deterministic chart data (FourPillars + StructureProfile, optionally
DailyProfile) into a compact, human-readable text block and combines it with the
system prompt from prompts/interpretation.txt.

The output is a single string ready to paste into any LLM chat interface.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

PROMPT_FILE = Path(__file__).resolve().parent.parent / "prompts" / "interpretation.txt"

POSITION_ORDER = ("hour", "day", "month", "year")
POSITION_CN = {"year": "年柱", "month": "月柱", "day": "日柱", "hour": "时柱"}


def _load_system_prompt() -> str:
    return PROMPT_FILE.read_text(encoding="utf-8").strip()


def _pad(text: str, width: int) -> str:
    """Pad a string to a fixed display width, accounting for wide CJK chars."""
    display_len = sum(2 if ord(c) > 0x7F else 1 for c in text)
    return text + " " * max(0, width - display_len)


def _fmt_pillar_table(fp: dict[str, Any]) -> str:
    """Format the four pillars as a compact aligned table."""
    cols = [fp[pos] for pos in POSITION_ORDER]
    labels = [POSITION_CN[pos] for pos in POSITION_ORDER]
    w = 10

    lines = [
        "".join(_pad(l, w) for l in [""] + labels),
        "".join(_pad(v, w) for v in ["天干"] + [c["stem"] for c in cols]),
        "".join(_pad(v, w) for v in ["地支"] + [c["branch"] for c in cols]),
        "".join(_pad(v, w) for v in ["藏干"] + ["".join(c["hidden_stems"]) for c in cols]),
        "".join(_pad(v, w) for v in ["纳音"] + [c["na_yin"] for c in cols]),
        "".join(_pad(v, w) for v in ["十神"] + [c["ten_god"] for c in cols]),
        "".join(_pad(v, w) for v in ["地势"] + [c["di_shi"] for c in cols]),
    ]
    return "\n".join(lines)


def _fmt_special_points(fp: dict[str, Any]) -> str:
    return (
        f"胎元: {fp['tai_yuan']} ({fp['tai_yuan_na_yin']})\n"
        f"命宫: {fp['ming_gong']} ({fp['ming_gong_na_yin']})\n"
        f"身宫: {fp['shen_gong']} ({fp['shen_gong_na_yin']})"
    )


def _fmt_five_elements(fe: dict[str, float]) -> str:
    order = ["木", "火", "土", "金", "水"]
    parts = [f"{el}: {fe.get(el, 0):.1f}" for el in order]
    return "  ".join(parts)


def _fmt_strength(s: dict[str, Any]) -> str:
    lines = [
        f"得令(季节): {s['de_ling']}  得地(藏干根): {s['de_di']}个  "
        f"得生(生我): {s['de_sheng']}个  得助(同类): {s['de_zhu']}个",
        f"综合分数: {s['score']:.3f} → {s['label']}",
    ]
    return "\n".join(lines)


def _fmt_ge_ju(gj: dict[str, Any] | None) -> str:
    if not gj:
        return "未能确定格局"
    lines = [f"{gj['name']} ({gj['category']})"]
    for r in gj.get("rationale", []):
        lines.append(f"  - {r}")
    return "\n".join(lines)


def _fmt_interactions(ixs: list[dict[str, Any]]) -> str:
    if not ixs:
        return "无明显合冲刑害破"
    lines = []
    for ix in ixs:
        positions = "·".join(POSITION_CN.get(p, p) for p in ix.get("positions", []))
        elements = " ".join(ix.get("elements", []))
        result = ix.get("result") or ix.get("sub_type") or ""
        lines.append(f"- {ix['type']}: {elements} ({positions}) {result}".strip())
    return "\n".join(lines)


def _fmt_ten_gods_summary(tgs: list[dict[str, Any]]) -> str:
    main = [tg for tg in tgs if not tg.get("is_hidden")]
    parts = []
    for tg in main:
        pos = POSITION_CN.get(tg["position"], tg["position"])
        parts.append(f"{pos} {tg['stem']}={tg['ten_god']}")
    return "  ".join(parts)


GENDER_LABELS = {"male": "男 (Male)", "female": "女 (Female)"}


def _fmt_luck(luck: dict[str, Any]) -> str:
    """Format 大运/流年 as a compact table for LLM consumption."""
    lines = []
    direction = "顺行 (Forward)" if luck.get("forward") else "逆行 (Backward)"
    lines.append(f"方向: {direction}")
    lines.append(
        f"起运: {luck['start_age_years']}岁{luck['start_age_months']}月"
        f"{luck['start_age_days']}日"
    )
    lines.append("")

    from datetime import datetime as _dt
    current_year = _dt.now().year

    for dy in luck.get("da_yun", []):
        gz = dy.get("gan_zhi", "")
        if not gz:
            continue
        marker = " ← 当前" if dy["start_year"] <= current_year <= dy["end_year"] else ""
        lines.append(
            f"- {gz} ({dy['ten_god']}) "
            f"age {dy['start_age']}-{dy['end_age']} "
            f"[{dy['start_year']}-{dy['end_year']}] "
            f"{dy['na_yin']}{marker}"
        )

        current_ln = None
        for ln in dy.get("liu_nian", []):
            if ln["year"] == current_year:
                current_ln = ln
                break

        if current_ln:
            lines.append(
                f"  → 今年流年: {current_ln['gan_zhi']} "
                f"({current_ln['ten_god']}) {current_ln['year']}"
            )

    return "\n".join(lines)


def serialize_chart(
    four_pillars: dict[str, Any],
    structure: dict[str, Any],
    daily_profile: dict[str, Any] | None = None,
    today_pillars: dict[str, Any] | None = None,
    gender: str = "male",
    luck: dict[str, Any] | None = None,
) -> str:
    """Convert chart JSON dicts into a compact text representation for LLM consumption."""
    dm = structure["day_master"]
    sections = []

    sections.append(f"## 性别 (Gender): {GENDER_LABELS.get(gender, gender)}\n\n")

    meta = four_pillars.get("meta", {})
    sc = meta.get("solar_time_correction")
    if sc:
        sections.append(
            f"## 真太阳时校正\n"
            f"钟表时间: {sc['clock_time']} → 真太阳时: {sc['true_solar_time']}\n"
            f"经度: {sc['longitude']}° (基准 {sc['reference_longitude']}°) "
            f"经度差 {sc['lng_correction_min']:+.1f}分 + 均时差 {sc['equation_of_time_min']:+.1f}分 "
            f"= 总校正 {sc['total_correction_min']:+.1f}分\n\n"
        )

    sections.append("## 四柱八字 (Four Pillars)\n")
    sections.append(_fmt_pillar_table(four_pillars))

    sections.append("\n\n## 特殊点\n")
    sections.append(_fmt_special_points(four_pillars))

    sections.append(f"\n\n## 日主 (Day Master)\n")
    sections.append(f"{dm['stem']} {dm['element']} ({dm['yin_yang']})")

    sections.append("\n\n## 五行分布 (Five Elements)\n")
    sections.append(_fmt_five_elements(structure["five_elements"]))

    sections.append("\n\n## 十神 (Ten Gods) — 天干\n")
    sections.append(_fmt_ten_gods_summary(structure["ten_gods"]))

    sections.append("\n\n## 日主旺衰 (Day Master Strength)\n")
    sections.append(_fmt_strength(structure["strength"]))

    sections.append("\n\n## 格局 (Pattern)\n")
    sections.append(_fmt_ge_ju(structure.get("ge_ju")))

    sections.append("\n\n## 合冲刑害破 (Interactions)\n")
    sections.append(_fmt_interactions(structure["interactions"]))

    sections.append("\n\n## 标签 (Tags)\n")
    sections.append(", ".join(structure["tags"]))

    if luck:
        sections.append("\n\n## 大运流年 (Luck Periods)\n")
        sections.append(_fmt_luck(luck))

    if daily_profile and today_pillars:
        dp = daily_profile
        sections.append("\n\n---\n## 今日运势 (Daily Overlay)\n")
        sections.append(
            f"今日日柱: {today_pillars['day']['stem']}{today_pillars['day']['branch']}\n"
            f"今日十神: {dp['ten_god_of_day']}\n"
            f"日主 vs 今日: {dp['natal_element']} vs {dp['today_element']}\n"
            f"助力指数: {dp['support_score']:.0%}  "
            f"阻力指数: {dp['conflict_score']:.0%}  "
            f"综合能量: {dp['energy_score']:.0%}"
        )
        if dp.get("opportunity_tags"):
            sections.append(f"\n宜: {', '.join(dp['opportunity_tags'])}")
        if dp.get("caution_tags"):
            sections.append(f"\n忌: {', '.join(dp['caution_tags'])}")
        if dp.get("interactions"):
            sections.append("\n今日互动:")
            for ix in dp["interactions"]:
                effect_marker = {"support": "+", "conflict": "-", "neutral": "~"}
                marker = effect_marker.get(ix.get("effect", ""), "~")
                sections.append(f"  [{marker}] {ix['description']}")

    return "".join(sections)


def build_prompt(
    four_pillars: dict[str, Any],
    structure: dict[str, Any],
    daily_profile: dict[str, Any] | None = None,
    today_pillars: dict[str, Any] | None = None,
    gender: str = "male",
    luck: dict[str, Any] | None = None,
) -> str:
    """Build a complete prompt: system instructions + serialized chart data.

    Returns a single string ready to paste into ChatGPT, Claude, Gemini, etc.
    """
    system = _load_system_prompt()
    chart_text = serialize_chart(
        four_pillars, structure, daily_profile, today_pillars,
        gender=gender, luck=luck,
    )
    return f"{system}\n\n{chart_text}"
