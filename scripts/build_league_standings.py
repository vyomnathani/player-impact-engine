"""Rebuild data/raw/league_standings.csv from public-domain match results.

Source: footballcsv/cache.footballdata (CC0-1.0), a mirror of football-data.co.uk
results. For each big-five league and season 2014/15-2017/18 the script sums
3/1/0 points over every match and writes one row per team.

Team names are written in the spelling the rest of the engine already uses
(`mri/decisive.py`, `mri/compare.py`), via the NAMES table below.

Usage:
    python scripts/build_league_standings.py            # fetch and overwrite the CSV
    python scripts/build_league_standings.py --check    # fetch and compare, write nothing

Needs network access. The output CSV is committed, so nothing else in the repo does.
"""
from __future__ import annotations

import argparse
import csv
import io
import sys
import urllib.request
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "raw" / "league_standings.csv"
BASE = "https://raw.githubusercontent.com/footballcsv/cache.footballdata/master"

LEAGUES = {"Bundesliga": "de.1", "EPL": "eng.1", "La_Liga": "es.1",
           "Ligue_1": "fr.1", "Serie_A": "it.1"}
SEASONS = ["2014", "2015", "2016", "2017"]   # start year; 2014 = 2014/15

# football-data spelling -> engine spelling (only names that differ)
NAMES = {
    ("Bundesliga", "Dortmund"): "Borussia Dortmund",
    ("Bundesliga", "Ein Frankfurt"): "Eintracht Frankfurt",
    ("Bundesliga", "FC Koln"): "FC Cologne",
    ("Bundesliga", "Hamburg"): "Hamburger SV",
    ("Bundesliga", "Hannover"): "Hannover 96",
    ("Bundesliga", "Hertha"): "Hertha Berlin",
    ("Bundesliga", "Leverkusen"): "Bayer Leverkusen",
    ("Bundesliga", "M'gladbach"): "Borussia M.Gladbach",
    ("Bundesliga", "Mainz"): "Mainz 05",
    ("Bundesliga", "RB Leipzig"): "RasenBallsport Leipzig",
    ("Bundesliga", "Stuttgart"): "VfB Stuttgart",
    ("EPL", "Man City"): "Manchester City",
    ("EPL", "Man United"): "Manchester United",
    ("EPL", "Newcastle"): "Newcastle United",
    ("EPL", "QPR"): "Queens Park Rangers",
    ("EPL", "West Brom"): "West Bromwich Albion",
    ("La_Liga", "Ath Bilbao"): "Athletic Club",
    ("La_Liga", "Ath Madrid"): "Atletico Madrid",
    ("La_Liga", "Betis"): "Real Betis",
    ("La_Liga", "Celta"): "Celta Vigo",
    ("La_Liga", "Espanol"): "Espanyol",
    ("La_Liga", "La Coruna"): "Deportivo La Coruna",
    ("La_Liga", "Sociedad"): "Real Sociedad",
    ("La_Liga", "Sp Gijon"): "Sporting Gijon",
    ("La_Liga", "Vallecano"): "Rayo Vallecano",
    ("Ligue_1", "Ajaccio GFCO"): "GFC Ajaccio",
    ("Ligue_1", "Bastia"): "SC Bastia",
    ("Ligue_1", "Paris SG"): "Paris Saint Germain",
    ("Ligue_1", "St Etienne"): "Saint-Etienne",
    ("Serie_A", "Milan"): "AC Milan",
    ("Serie_A", "Spal"): "SPAL 2013",
}


def season_dir(start: str) -> str:
    return f"{start}-{str(int(start) + 1)[2:]}"


def fetch(league: str, start: str) -> list[dict]:
    url = f"{BASE}/{season_dir(start)}/{LEAGUES[league]}.csv"
    with urllib.request.urlopen(url, timeout=30) as resp:
        return list(csv.DictReader(io.StringIO(resp.read().decode("utf-8"))))


def table(league: str, matches: list[dict]) -> Counter:
    pts: Counter = Counter()
    for m in matches:
        home = NAMES.get((league, m["Team 1"]), m["Team 1"])
        away = NAMES.get((league, m["Team 2"]), m["Team 2"])
        hg, ag = (int(x) for x in m["FT"].split("-"))
        pts[home] += 3 if hg > ag else (1 if hg == ag else 0)
        pts[away] += 3 if ag > hg else (1 if hg == ag else 0)
    return pts


def build() -> list[tuple[str, str, str, int]]:
    rows = []
    for league in LEAGUES:
        for start in SEASONS:
            for team, p in table(league, fetch(league, start)).items():
                rows.append((league, start, team, p))
    return sorted(rows)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="compare with the committed CSV only")
    args = ap.parse_args(argv)
    rows = build()
    if args.check:
        with OUT.open(encoding="utf-8") as fh:
            current = sorted((r["league"], r["season"], r["team"], int(r["points"]))
                             for r in csv.DictReader(fh))
        if current == rows:
            print(f"{OUT.relative_to(ROOT)} matches the source ({len(rows)} rows)")
            return 0
        for r in sorted(set(current) ^ set(rows)):
            print(("committed " if r in current else "source    ") + ",".join(map(str, r)))
        return 1
    with OUT.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["league", "season", "team", "points"])
        w.writerows(rows)
    print(f"wrote {len(rows)} rows to {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
