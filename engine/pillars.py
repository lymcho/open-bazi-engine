"""Layer 1 — Deterministic Four Pillars (Bazi) engine.

Uses lunar_python (lunar-python-zmt) for astronomically accurate sexagenary
cycle calculations including solar term boundaries for year/month transitions.

Pure and deterministic: no network calls, no LLMs, no fuzzy interpretation.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal, TypedDict
from zoneinfo import ZoneInfo

from lunar_python import Solar, EightChar

ZiHourRule = Literal["early_zi_next_day", "early_zi_same_day"]
PrecisionMode = Literal["standard", "true_solar_time"]


@dataclass(frozen=True)
class Pillar:
    stem: str
    branch: str
    hidden_stems: tuple[str, ...]
    wu_xing: str          # e.g. "金火" (stem element + branch element)
    na_yin: str           # 纳音 e.g. "路旁土"
    di_shi: str           # 长生十二宫 e.g. "沐浴"
    ten_god: str          # 十神 relative to Day Master ("日主" for day pillar)
    hidden_ten_gods: tuple[str, ...]  # 十神 for each hidden stem


@dataclass(frozen=True)
class FourPillars:
    year: Pillar
    month: Pillar
    day: Pillar
    hour: Pillar

    tai_yuan: str         # 胎元
    tai_yuan_na_yin: str
    ming_gong: str        # 命宫
    ming_gong_na_yin: str
    shen_gong: str        # 身宫
    shen_gong_na_yin: str

    meta: dict = field(default_factory=dict)


class PillarJSON(TypedDict):
    stem: str
    branch: str
    hidden_stems: list[str]
    wu_xing: str
    na_yin: str
    di_shi: str
    ten_god: str
    hidden_ten_gods: list[str]


class FourPillarsJSON(TypedDict):
    year: PillarJSON
    month: PillarJSON
    day: PillarJSON
    hour: PillarJSON
    tai_yuan: str
    tai_yuan_na_yin: str
    ming_gong: str
    ming_gong_na_yin: str
    shen_gong: str
    shen_gong_na_yin: str
    meta: dict


@dataclass(frozen=True)
class TimeEngineOptions:
    zi_hour_rule: ZiHourRule = "early_zi_next_day"
    precision_mode: PrecisionMode = "standard"
    sect: int = 1  # 1 = day sect (昼生), 2 = night sect (夜生); affects 大运 direction


def _build_pillar(ec: EightChar, position: str) -> Pillar:
    """Extract a single pillar from the EightChar object."""
    getters = {
        "year": (ec.getYearGan, ec.getYearZhi, ec.getYearHideGan,
                 ec.getYearWuXing, ec.getYearNaYin, ec.getYearDiShi,
                 ec.getYearShiShenGan, ec.getYearShiShenZhi),
        "month": (ec.getMonthGan, ec.getMonthZhi, ec.getMonthHideGan,
                  ec.getMonthWuXing, ec.getMonthNaYin, ec.getMonthDiShi,
                  ec.getMonthShiShenGan, ec.getMonthShiShenZhi),
        "day": (ec.getDayGan, ec.getDayZhi, ec.getDayHideGan,
                ec.getDayWuXing, ec.getDayNaYin, ec.getDayDiShi,
                ec.getDayShiShenGan, ec.getDayShiShenZhi),
        "hour": (ec.getTimeGan, ec.getTimeZhi, ec.getTimeHideGan,
                 ec.getTimeWuXing, ec.getTimeNaYin, ec.getTimeDiShi,
                 ec.getTimeShiShenGan, ec.getTimeShiShenZhi),
    }
    gan, zhi, hide, wx, ny, ds, sg, sz = getters[position]
    return Pillar(
        stem=gan(),
        branch=zhi(),
        hidden_stems=tuple(hide()),
        wu_xing=wx(),
        na_yin=ny(),
        di_shi=ds(),
        ten_god=sg(),
        hidden_ten_gods=tuple(sz()),
    )


def compute_four_pillars(
    dt_local: datetime,
    tz: str,
    birthplace: str | None = None,
    *,
    options: TimeEngineOptions | None = None,
) -> FourPillars:
    """Compute the four pillars for a given local datetime.

    Args:
        dt_local: Naive or timezone-aware local datetime of birth/event.
        tz: IANA timezone string (e.g. "Asia/Shanghai").
        birthplace: Optional free-text birthplace (kept in meta only).
        options: Engine options controlling Zi hour rule, precision, and sect.

    Returns:
        FourPillars with full pillar detail including hidden stems,
        ten gods, na yin, and special points.
    """
    opts = options or TimeEngineOptions()

    if dt_local.tzinfo is None:
        dt_local = dt_local.replace(tzinfo=ZoneInfo(tz))
    else:
        dt_local = dt_local.astimezone(ZoneInfo(tz))

    solar = Solar.fromYmdHms(
        dt_local.year, dt_local.month, dt_local.day,
        dt_local.hour, dt_local.minute, dt_local.second,
    )
    lunar = solar.getLunar()
    ec = lunar.getEightChar()
    ec.setSect(opts.sect)

    year = _build_pillar(ec, "year")
    month = _build_pillar(ec, "month")
    day = _build_pillar(ec, "day")
    hour = _build_pillar(ec, "hour")

    meta = {
        "rule_version": "v1_lunar_python",
        "tz": tz,
        "birthplace": birthplace,
        "zi_hour_rule": opts.zi_hour_rule,
        "precision_mode": opts.precision_mode,
        "sect": opts.sect,
        "solar_date": solar.toYmd(),
        "lunar_date": str(lunar),
        "source": "open-bazi-engine + lunar-python-zmt",
    }

    return FourPillars(
        year=year,
        month=month,
        day=day,
        hour=hour,
        tai_yuan=ec.getTaiYuan(),
        tai_yuan_na_yin=ec.getTaiYuanNaYin(),
        ming_gong=ec.getMingGong(),
        ming_gong_na_yin=ec.getMingGongNaYin(),
        shen_gong=ec.getShenGong(),
        shen_gong_na_yin=ec.getShenGongNaYin(),
        meta=meta,
    )


def four_pillars_to_json(fp: FourPillars) -> FourPillarsJSON:
    """Convert FourPillars dataclass to a plain JSON-serializable dict."""

    def _pillar(p: Pillar) -> PillarJSON:
        return PillarJSON(
            stem=p.stem,
            branch=p.branch,
            hidden_stems=list(p.hidden_stems),
            wu_xing=p.wu_xing,
            na_yin=p.na_yin,
            di_shi=p.di_shi,
            ten_god=p.ten_god,
            hidden_ten_gods=list(p.hidden_ten_gods),
        )

    return FourPillarsJSON(
        year=_pillar(fp.year),
        month=_pillar(fp.month),
        day=_pillar(fp.day),
        hour=_pillar(fp.hour),
        tai_yuan=fp.tai_yuan,
        tai_yuan_na_yin=fp.tai_yuan_na_yin,
        ming_gong=fp.ming_gong,
        ming_gong_na_yin=fp.ming_gong_na_yin,
        shen_gong=fp.shen_gong,
        shen_gong_na_yin=fp.shen_gong_na_yin,
        meta=dict(fp.meta),
    )
