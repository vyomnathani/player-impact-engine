"""Build data/raw/laliga_player_seasons.csv: La Liga minutes, goals and assists per
player-season, 2014/15-2017/18, from Understat's league player tables.

The replacement-level baseline (mri/replacement.py) needs minutes played, which the
committed shot data does not carry. This script reads the Understat league tables
cached by mri.ingest (data/cache/league_La_Liga_<year>.json, gitignored) and writes
the small subset of columns the engine uses. The output CSV is committed.

Usage:
    python scripts/build_laliga_player_seasons.py
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "data" / "cache"
OUT = ROOT / "data" / "raw" / "laliga_player_seasons.csv"
SEASONS = ["2014", "2015", "2016", "2017"]
COLS = ["season", "player_id", "player", "team", "position",
        "games", "minutes", "goals", "assists"]


def main() -> int:
    rows = []
    for season in SEASONS:
        path = CACHE / f"league_La_Liga_{season}.json"
        if not path.exists():
            print(f"missing {path.relative_to(ROOT)}: run mri.ingest.league_players "
                  f"for {season} first (needs network)")
            return 1
        for p in json.loads(path.read_text(encoding="utf-8")):
            rows.append({"season": season, "player_id": p["id"], "player": p["player_name"],
                         "team": p["team_title"], "position": p["position"],
                         "games": int(p["games"]), "minutes": int(p["time"]),
                         "goals": int(p["goals"]), "assists": int(p["assists"])})
    rows.sort(key=lambda r: (r["season"], int(r["player_id"])))
    with OUT.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLS)
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {len(rows)} rows to {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
