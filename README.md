# Open Bazi Engine (OBE)

Deterministic, open-source Four Pillars (Bazi) engine + structural analyzer + daily overlay + AI interpretation layer, designed to run as a standalone library, an OpenClaw/OpenCore skill, and an optional web chat UI.

**Live demo:** [open-bazi-engine.vercel.app](https://open-bazi-engine.vercel.app)

![Open Bazi Engine screenshot](screenshot.png)

This repo focuses on:

- **Phase 1:** Deterministic Four Pillars Engine — **implemented** (via `lunar-python-zmt`)
- **Phase 2:** Structural Analyzer JSON — **implemented** (十神, 藏干, 合冲刑害破, 旺衰, 格局)
- **Phase 3:** Daily Overlay Engine — **implemented** (十神 + 五行 + 地支 interactions)

Code is Python-first and organized as:

```text
open-bazi-engine/
  engine/
    __init__.py
    reference.py         # Reference data loader + constants
    pillars.py           # Layer 1 – time engine (lunar_python)
    analyzer.py          # Layer 2 – structural analyzer (十神/藏干/合冲/旺衰/格局)
    daily.py             # Layer 3 – daily overlay
    luck.py              # Layer 3b – luck pillars (大运/流年)
    prompt_builder.py    # Layer 4 – LLM prompt builder
  tables/
    stems.json           # 天干 reference data
    branches.json        # 地支 + 月令旺衰
    hidden_stems.json    # 地支藏干 (本气/中气/余气)
    relations.json       # 六合/三合/三会/六冲/刑/害/破/五行生克
    cities.json          # City timezone/coordinate reference
  api/
    index.py             # Vercel serverless endpoint
  frontend/
    index.html           # Web UI (dark-themed, bilingual)
    app.py               # Local dev server (Uvicorn)
  skill/
    __init__.py
    opencloud_wrapper.py # Layer 5 – skill wrapper
  prompts/
    interpretation.txt   # LLM interpretation guidance
  tests/
    test_pillars.py
    test_analyzer.py
    test_daily.py
  requirements.txt
```

## Quick start

```bash
pip install -r requirements.txt
python -m tests.test_pillars
python -m tests.test_analyzer
python -m tests.test_daily
```

## Accuracy

Layer 1 uses `lunar-python-zmt` for astronomically correct sexagenary cycle calculations, including:
- Solar term (节气) boundaries for year/month pillar transitions
- 立春 as year boundary (not Jan 1)
- Continuous 60-cycle day count
- 五虎遁月 / 五鼠遁时 stem derivation

Layer 2 implements standard 命理学 structural analysis:
- 十神 (Ten Gods) for all stems + hidden stems
- 地支藏干 with weighted element counting (本气 0.6, 中气 0.3, 余气 0.1)
- 六合, 三合, 三会, 六冲, 刑, 害, 破 detection
- 天干合, 天干冲 detection
- 日主旺衰: 得令/得地/得生/得助 composite scoring
- 格局 recognition (正格 + 从格 special patterns)
- 纳音, 胎元, 命宫, 身宫

> NOTE: This is not a prediction engine; it is a time-structure modeling system.
