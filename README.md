# FantasyLab

**An Explainable Decision-Support System for Fantasy Football Optimisation**

FantasyLab helps Fantasy Premier League (FPL) managers make squad and transfer
decisions. It predicts player points with an uncertainty estimate, then uses
integer linear programming to build the best squad under official FPL rules
(budget, squad structure, max 3 players per club, transfer limits).

Managers can **lock** players into the squad or **exclude** them. FantasyLab
re-optimises around those choices and reports the expected-points difference
against the unrestricted optimum, so the cost of a preference is visible.

> Academic project for 6CS007 Project and Professionalism, Herald College Kathmandu.
> Student: Aaditya Acharya (2510333) | Supervisor: Kaushal Kishor Mishra

## Features

- Historical FPL data ingestion and cleaning
- Player points prediction with uncertainty
- Squad and transfer optimisation
- Player lock / exclusion with opportunity-cost analysis
- Natural-language explanations of recommendations
- Back-testing against baseline strategies

## Tech stack

Python, Pandas, Scikit-Learn, PostgreSQL, FastAPI, React

Install dependencies and development tools with:

```powershell
python -m pip install -e ".[dev]"
```

Run the end-to-end data workflow with:

```powershell
python -m scripts.run_pipeline --season 2026-27
```

## Run the backend

```powershell
python -m uvicorn src.app.main:app --reload
```

## Run the frontend

With the backend running, start the React prediction dashboard in a second
terminal:

```powershell
cd frontend
npm install
npm run dev
```

The dashboard reads player forecasts from `GET /predictions`; the Vite
development server proxies `/api/predictions` to this endpoint. The API uses
the current model and season history to forecast the next five upcoming
gameweeks. It returns the season, available gameweeks, and player forecast
rows. The endpoint is implemented in separate route, controller, service,
repository, and response model modules under `src/api/`.
The player detail screen uses `GET /predictions/players/{player_code}` with a
`gameweek` query parameter for recent form, underlying numbers, and the next
four fixture forecasts.

## Run tests

```powershell
python -m pytest
```

## Train the first points model

The training script tunes a gradient-boosting model on an earlier full season,
then tests the tuned model on the newest complete season. It also compares the
result with a five-match rolling-points baseline. Features use pre-match context
and past player form.

```powershell
python -m src.ml.train
```

The trained model and evaluation metrics are saved under
`models/`. Use `--test-season` to choose a specific held-out
season or `--data` to provide another feature parquet file.

## Leakage-safe walk-forward prediction

The expanded pipeline in `src/ml/` loads the 2022-23 through 2026-27
`merged_gw.csv` and `players_raw.csv` files, maps season-local element IDs to
the stable player `code`, removes assistant managers, and collapses double
gameweeks. It tunes Ridge, Random Forest, and HistGradientBoosting settings on
2025-26 with chronological four-gameweek refits, then tests on 2026-27 with
the same refit schedule. It compares each model with a last-five-gameweek
points baseline and estimates a 10th-to-90th percentile interval.

Player form features are shifted by one player-gameweek before rolling. Team
opponent strength uses each opponent's previous five gameweeks, never the
current game's results. For 2022-23 and 2023-24, which lack per-gameweek starts
in the merged file, starts are approximated as 60 or more minutes.

```powershell
python -m src.ml.evaluate --target-season 2026-27 --validation-season 2025-26
```

The command writes optimizer-ready expected points and interval bounds to
`models/predictions_2026-27.csv`; per-gameweek metrics and
validation details are written beside it.

## Status

In development. See the project board and milestones for progress.
