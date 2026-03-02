"""FastAPI backend for the Open Bazi Engine web UI."""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from engine.pillars import compute_four_pillars, four_pillars_to_json
from engine.analyzer import analyze_structure
from engine.daily import compute_daily_overlay

app = FastAPI(title="Open Bazi Engine")

FRONTEND_DIR = Path(__file__).resolve().parent


class ChartRequest(BaseModel):
    birth_datetime: str  # ISO format: "1990-05-15T14:30:00"
    timezone: str        # IANA: "Asia/Shanghai"
    birthplace: str | None = None


class DailyRequest(BaseModel):
    birth_datetime: str
    timezone: str
    today_datetime: str
    today_timezone: str


@app.get("/", response_class=HTMLResponse)
async def index():
    return FileResponse(FRONTEND_DIR / "index.html")


@app.post("/api/chart")
async def get_chart(req: ChartRequest):
    try:
        dt = datetime.fromisoformat(req.birth_datetime)
    except ValueError:
        raise HTTPException(400, "Invalid datetime format. Use ISO 8601.")

    try:
        fp = compute_four_pillars(dt, req.timezone, req.birthplace)
    except Exception as e:
        raise HTTPException(400, f"Pillar computation failed: {e}")

    structure = analyze_structure(fp)

    return {
        "four_pillars": four_pillars_to_json(fp),
        "structure": structure.to_json(),
    }


@app.post("/api/daily")
async def get_daily(req: DailyRequest):
    try:
        dt_birth = datetime.fromisoformat(req.birth_datetime)
        dt_today = datetime.fromisoformat(req.today_datetime)
    except ValueError:
        raise HTTPException(400, "Invalid datetime format.")

    try:
        natal_fp = compute_four_pillars(dt_birth, req.timezone)
        natal_structure = analyze_structure(natal_fp)
        today_fp = compute_four_pillars(dt_today, req.today_timezone)
        daily = compute_daily_overlay(natal_structure, today_fp)
    except Exception as e:
        raise HTTPException(400, f"Computation failed: {e}")

    return {
        "today_pillars": four_pillars_to_json(today_fp),
        "daily_profile": daily.to_json(),
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8888)
