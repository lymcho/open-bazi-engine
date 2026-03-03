"""Layer 4 — Luck Periods (大运 + 流年).

Computes the Major Luck Periods (大运) and Annual Luck (流年) for a given
birth datetime and gender. Gender determines the direction (顺行/逆行) and
starting age of the luck cycle.

Uses lunar_python's EightChar.getYun() → DaYun → LiuNian chain.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import TypedDict
from zoneinfo import ZoneInfo

from lunar_python import Solar

from .pillars import to_true_solar_time
from .reference import STEM_ELEMENT, STEM_YIN_YANG


# ── Data structures ────────────────────────────────────────────────


class LiuNianJSON(TypedDict):
    year: int
    age: int
    gan_zhi: str
    stem: str
    branch: str
    ten_god: str
    hidden_stems: list[str]
    hidden_ten_gods: list[str]


class DaYunJSON(TypedDict):
    index: int
    start_age: int
    end_age: int
    start_year: int
    end_year: int
    gan_zhi: str
    stem: str
    branch: str
    na_yin: str
    ten_god: str
    hidden_stems: list[str]
    hidden_ten_gods: list[str]
    liu_nian: list[LiuNianJSON]


class LuckProfileJSON(TypedDict):
    gender: str
    forward: bool
    start_age_years: int
    start_age_months: int
    start_age_days: int
    da_yun: list[DaYunJSON]


@dataclass(frozen=True)
class LiuNianEntry:
    year: int
    age: int
    gan_zhi: str
    ten_god: str
    hidden_stems: tuple[str, ...]
    hidden_ten_gods: tuple[str, ...]

    def to_json(self) -> LiuNianJSON:
        gz = self.gan_zhi
        return LiuNianJSON(
            year=self.year,
            age=self.age,
            gan_zhi=gz,
            stem=gz[0] if len(gz) >= 2 else "",
            branch=gz[1] if len(gz) >= 2 else "",
            ten_god=self.ten_god,
            hidden_stems=list(self.hidden_stems),
            hidden_ten_gods=list(self.hidden_ten_gods),
        )


@dataclass(frozen=True)
class DaYunEntry:
    index: int
    start_age: int
    end_age: int
    start_year: int
    end_year: int
    gan_zhi: str
    na_yin: str
    ten_god: str
    hidden_stems: tuple[str, ...]
    hidden_ten_gods: tuple[str, ...]
    liu_nian: tuple[LiuNianEntry, ...]

    def to_json(self) -> DaYunJSON:
        gz = self.gan_zhi
        return DaYunJSON(
            index=self.index,
            start_age=self.start_age,
            end_age=self.end_age,
            start_year=self.start_year,
            end_year=self.end_year,
            gan_zhi=gz,
            stem=gz[0] if len(gz) >= 2 else "",
            branch=gz[1] if len(gz) >= 2 else "",
            na_yin=self.na_yin,
            ten_god=self.ten_god,
            hidden_stems=list(self.hidden_stems),
            hidden_ten_gods=list(self.hidden_ten_gods),
            liu_nian=[ln.to_json() for ln in self.liu_nian],
        )


@dataclass(frozen=True)
class LuckProfile:
    gender: str
    forward: bool
    start_age_years: int
    start_age_months: int
    start_age_days: int
    da_yun: tuple[DaYunEntry, ...]

    def to_json(self) -> LuckProfileJSON:
        return LuckProfileJSON(
            gender=self.gender,
            forward=self.forward,
            start_age_years=self.start_age_years,
            start_age_months=self.start_age_months,
            start_age_days=self.start_age_days,
            da_yun=[dy.to_json() for dy in self.da_yun],
        )


# ── Computation ────────────────────────────────────────────────────

_GENDER_MAP = {"male": 1, "female": 0}


def compute_luck(
    dt_local: datetime,
    tz: str,
    gender: str = "male",
    *,
    longitude: float | None = None,
    sect: int = 1,
) -> LuckProfile:
    """Compute 大运 and 流年 for a birth datetime and gender.

    Args:
        dt_local: Birth datetime (naive or aware).
        tz: IANA timezone string.
        gender: "male" or "female".
        longitude: Birth location longitude for true solar time correction.
        sect: Day/night sect (1=day, 2=night).

    Returns:
        LuckProfile with all 大运 periods, each containing 10 流年.
    """
    if dt_local.tzinfo is None:
        dt_local = dt_local.replace(tzinfo=ZoneInfo(tz))
    else:
        dt_local = dt_local.astimezone(ZoneInfo(tz))

    effective_dt = dt_local
    if longitude is not None:
        effective_dt, _ = to_true_solar_time(dt_local, tz, longitude)

    solar = Solar.fromYmdHms(
        effective_dt.year, effective_dt.month, effective_dt.day,
        effective_dt.hour, effective_dt.minute, effective_dt.second,
    )
    lunar = solar.getLunar()
    ec = lunar.getEightChar()
    ec.setSect(sect)

    gender_code = _GENDER_MAP.get(gender, 1)
    yun = ec.getYun(gender_code)
    dm = ec.getDayGan()

    da_yun_entries: list[DaYunEntry] = []

    for dy in yun.getDaYun():
        gz = dy.getGanZhi()

        if gz:
            ten_god = dy.getShiShen(dm)
            hidden = tuple(dy.getCangGan())
            hidden_gods = tuple(dy.getCangGanShiShen(dm))
        else:
            ten_god = ""
            hidden = ()
            hidden_gods = ()

        liu_nian_entries: list[LiuNianEntry] = []
        for ln in dy.getLiuNian():
            ln_gz = ln.getGanZhi()
            liu_nian_entries.append(LiuNianEntry(
                year=ln.getYear(),
                age=ln.getAge(),
                gan_zhi=ln_gz,
                ten_god=ln.getShiShen(dm) if ln_gz else "",
                hidden_stems=tuple(ln.getCangGan()) if ln_gz else (),
                hidden_ten_gods=tuple(ln.getCangGanShiShen(dm)) if ln_gz else (),
            ))

        da_yun_entries.append(DaYunEntry(
            index=dy.getIndex(),
            start_age=dy.getStartAge(),
            end_age=dy.getEndAge(),
            start_year=dy.getStartYear(),
            end_year=dy.getEndYear(),
            gan_zhi=gz,
            na_yin=dy.getNaYin() if gz else "",
            ten_god=ten_god,
            hidden_stems=hidden,
            hidden_ten_gods=hidden_gods,
            liu_nian=tuple(liu_nian_entries),
        ))

    return LuckProfile(
        gender=gender,
        forward=yun.isForward(),
        start_age_years=yun.getStartYear(),
        start_age_months=yun.getStartMonth(),
        start_age_days=yun.getStartDay(),
        da_yun=tuple(da_yun_entries),
    )
