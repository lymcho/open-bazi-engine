"""FastAPI backend for the Open Bazi Engine web UI."""

from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from engine.pillars import compute_four_pillars, four_pillars_to_json
from engine.analyzer import analyze_structure
from engine.daily import compute_daily_overlay
from engine.luck import compute_luck
from engine.prompt_builder import build_prompt

app = FastAPI(title="Open Bazi Engine")

FRONTEND_DIR = Path(__file__).resolve().parent
TABLES_DIR = Path(__file__).resolve().parent.parent / "tables"

_cities_cache: list | None = None


def _load_cities() -> list:
    global _cities_cache
    if _cities_cache is None:
        with open(TABLES_DIR / "cities.json", encoding="utf-8") as f:
            _cities_cache = json.load(f)
    return _cities_cache


class ChartRequest(BaseModel):
    birth_datetime: str
    timezone: str
    birthplace: str | None = None
    gender: str = "male"
    longitude: float | None = None


class DailyRequest(BaseModel):
    birth_datetime: str
    timezone: str
    today_datetime: str
    today_timezone: str
    longitude: float | None = None


class PromptRequest(BaseModel):
    birth_datetime: str
    timezone: str
    birthplace: str | None = None
    gender: str = "male"
    longitude: float | None = None
    include_daily: bool = False
    today_datetime: str | None = None
    today_timezone: str | None = None


@app.get("/", response_class=HTMLResponse)
async def index():
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/api/cities")
async def get_cities():
    return JSONResponse(_load_cities())


@app.post("/api/chart")
async def get_chart(req: ChartRequest):
    try:
        dt = datetime.fromisoformat(req.birth_datetime)
    except ValueError:
        raise HTTPException(400, "Invalid datetime format. Use ISO 8601.")

    try:
        fp = compute_four_pillars(
            dt, req.timezone, req.birthplace, longitude=req.longitude,
        )
    except Exception as e:
        raise HTTPException(400, f"Pillar computation failed: {e}")

    structure = analyze_structure(fp)
    luck = compute_luck(dt, req.timezone, req.gender, longitude=req.longitude)

    return {
        "four_pillars": four_pillars_to_json(fp),
        "structure": structure.to_json(),
        "luck": luck.to_json(),
    }


@app.post("/api/daily")
async def get_daily(req: DailyRequest):
    try:
        dt_birth = datetime.fromisoformat(req.birth_datetime)
        dt_today = datetime.fromisoformat(req.today_datetime)
    except ValueError:
        raise HTTPException(400, "Invalid datetime format.")

    try:
        natal_fp = compute_four_pillars(
            dt_birth, req.timezone, longitude=req.longitude,
        )
        natal_structure = analyze_structure(natal_fp)
        today_fp = compute_four_pillars(dt_today, req.today_timezone)
        daily = compute_daily_overlay(natal_structure, today_fp)
    except Exception as e:
        raise HTTPException(400, f"Computation failed: {e}")

    return {
        "today_pillars": four_pillars_to_json(today_fp),
        "daily_profile": daily.to_json(),
    }


@app.post("/api/prompt")
async def get_prompt(req: PromptRequest):
    try:
        dt_birth = datetime.fromisoformat(req.birth_datetime)
    except ValueError:
        raise HTTPException(400, "Invalid datetime format. Use ISO 8601.")

    try:
        fp = compute_four_pillars(
            dt_birth, req.timezone, req.birthplace, longitude=req.longitude,
        )
    except Exception as e:
        raise HTTPException(400, f"Pillar computation failed: {e}")

    structure = analyze_structure(fp)
    luck = compute_luck(
        dt_birth, req.timezone, req.gender, longitude=req.longitude,
    )
    fp_json = four_pillars_to_json(fp)
    struct_json = structure.to_json()
    luck_json = luck.to_json()

    daily_json = None
    today_json = None

    if req.include_daily:
        today_dt_str = req.today_datetime
        today_tz = req.today_timezone or req.timezone
        if not today_dt_str:
            from datetime import timezone as tz_mod
            now = datetime.now(tz_mod.utc)
            today_dt_str = now.isoformat()
        try:
            dt_today = datetime.fromisoformat(today_dt_str)
            today_fp = compute_four_pillars(dt_today, today_tz)
            daily = compute_daily_overlay(structure, today_fp)
            daily_json = daily.to_json()
            today_json = four_pillars_to_json(today_fp)
        except Exception:
            pass

    prompt = build_prompt(
        fp_json, struct_json, daily_json, today_json,
        gender=req.gender, luck=luck_json,
    )
    return {"prompt": prompt}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8888)
