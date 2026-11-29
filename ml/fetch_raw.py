"""Download raw official FPL data into data/raw/<snapshot-date>/."""
import json
import pathlib
import time
from datetime import date

import requests

BASE = "https://fantasy.premierleague.com/api"
HEADERS = {"User-Agent": "FantasyLab-student-project (academic use)"}
OUT = pathlib.Path("data/raw") / date.today().isoformat()
(OUT / "players").mkdir(parents=True, exist_ok=True)

session = requests.Session()
session.headers.update(HEADERS)


def get(path: str, retries: int = 3):
    for attempt in range(retries):
        r = session.get(f"{BASE}/{path}", timeout=30)
        if r.status_code == 200:
            return r.json()
        if r.status_code == 429:  # rate limited: back off
            time.sleep(5 * (attempt + 1))
            continue
        r.raise_for_status()
    raise RuntimeError(f"Failed after {retries} tries: {path}")


def save(name: str, data) -> None:
    (OUT / name).write_text(json.dumps(data), encoding="utf-8")
    print(f"saved {name}")


# 1. Players, teams, positions, gameweeks, current prices
bootstrap = get("bootstrap-static/")
save("bootstrap-static.json", bootstrap)

# 2. All fixtures for the season (with difficulty ratings)
save("fixtures.json", get("fixtures/"))

# 3. Per-player gameweek history + upcoming fixtures
players = bootstrap["elements"]
for i, p in enumerate(players, 1):
    target = OUT / "players" / f"{p['id']}.json"
    if target.exists():  # resume support
        continue
    target.write_text(json.dumps(get(f"element-summary/{p['id']}/")), encoding="utf-8")
    if i % 50 == 0:
        print(f"{i}/{len(players)} players")
    time.sleep(0.5)  # be polite to the server

# 4. Optional: live stats for each finished gameweek
for ev in bootstrap["events"]:
    if ev["finished"]:
        target = OUT / f"event-live-{ev['id']}.json"
        if not target.exists():
            save(target.name, get(f"event/{ev['id']}/live/"))
            time.sleep(0.5)

print("done ->", OUT)