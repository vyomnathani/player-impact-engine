"""
Data ingestion from Understat (the ONLY part that touches the network).

Run this locally where you have internet. Everything is cached to disk as JSON
so Understat is hit once; re-runs read the cache. The analysis modules never
import this -- they consume the tidy frames from schema.py -- so the whole
analytical core is testable offline (see tests/ and selftest.py).

Dependencies: understatapi (`pip install understatapi`), pandas.

NOTE ON SCHEMA: field names below were verified against Understat's public
output as of mid-2026. If understatapi changes, fix it here and in schema.py
only. Player IDs are resolved by name at runtime (no hard-coded guesses); the
known fallbacks are Messi=2097, Ronaldo=2371 (from understat.com/player/<id>).
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

import pandas as pd

from . import schema

CACHE = Path(os.environ.get("MRI_CACHE", "data/cache"))
CACHE.mkdir(parents=True, exist_ok=True)

# Understat league code for La Liga
LA_LIGA = "La_Liga"
# season is the START year as a string: "2014".."2017"
SEASONS = ["2014", "2015", "2016", "2017"]


def _client():
    from understatapi import UnderstatClient  # imported lazily so offline tests don't need it
    return UnderstatClient()


class FetchError(RuntimeError):
    """Understat could not be reached after retries (network reset / throttle)."""


def _retry(fn, attempts=4, base=1.5):
    """Understat regularly resets/throttles connections; retry with backoff."""
    last = None
    for i in range(attempts):
        try:
            return fn()
        except Exception as e:                      # transient: reset, timeout, throttle
            last = e
            if i < attempts - 1:
                time.sleep(base * (2 ** i))         # 1.5s, 3s, 6s
    raise FetchError(f"Understat fetch failed after {attempts} tries: {last}") from last


def _cached(path: Path, fn):
    if path.exists():
        return json.loads(path.read_text())
    data = _retry(fn)
    path.write_text(json.dumps(data))
    time.sleep(1.0)   # be polite to Understat
    return data


def league_players(season: str, league: str = LA_LIGA) -> list[dict]:
    def fetch():
        with _client() as c:
            return c.league(league=league).get_player_data(season=season)
    raw = _cached(CACHE / f"league_{league}_{season}.json", fetch)
    for p in raw:
        p.setdefault("season", season)
    return raw


def resolve_player_id(name: str, season: str = "2016", league: str = LA_LIGA) -> str:
    for p in league_players(season, league):
        if p.get("player_name", "").lower() == name.lower():
            return str(p["id"])
    raise LookupError(f"{name!r} not found in {league} {season}; check spelling/season.")


def player_shots(player_id: str) -> list[dict]:
    """All shots the player has taken on Understat (every season/league)."""
    def fetch():
        with _client() as c:
            return c.player(player=player_id).get_shot_data()
    return _cached(CACHE / f"shots_player_{player_id}.json", fetch)


def match_shots(match_id: str) -> list[dict]:
    """All shots in a match (both teams), flattened from Understat's {h:[],a:[]}."""
    def fetch():
        with _client() as c:
            data = c.match(match=match_id).get_shot_data()
        if isinstance(data, dict):       # {"h": [...], "a": [...]}
            return list(data.get("h", [])) + list(data.get("a", []))
        return list(data)
    return _cached(CACHE / f"match_{match_id}.json", fetch)


def team_match_ids(team: str, season: str) -> list[str]:
    def fetch():
        with _client() as c:
            return c.team(team=team).get_match_data(season=season)
    raw = _cached(CACHE / f"team_{team}_{season}.json", fetch)
    return [str(m["id"]) for m in raw]


def team_results(team: str, season: str) -> list[dict]:
    """Per-match goals-for / goals-against for the team in a season (League)."""
    def fetch():
        with _client() as c:
            return c.team(team=team).get_match_data(season=season)
    raw = _cached(CACHE / f"team_{team}_{season}.json", fetch)
    out = []
    for m in raw:
        side = m["side"]
        opp = "a" if side == "h" else "h"
        out.append({"match_id": str(m["id"]), "season": season,
                    "gf": int(m["goals"][side]), "ga": int(m["goals"][opp]),
                    "opponent": m[opp]["title"]})
    return out


def player_match_data(player_id: str) -> list[dict]:
    """Every match the player appeared in (all seasons/competitions), with minutes
    (`time`). Used to split a team's matches into played-vs-missed for WOWY."""
    def fetch():
        with _client() as c:
            return c.player(player=player_id).get_match_data()
    return _cached(CACHE / f"playermatches_{player_id}.json", fetch)


def league_team_data(season: str, league: str = LA_LIGA) -> dict:
    """Every team's per-match history for a league-season (incl. npxG / npxGA),
    used to rate each team's attack & defence for opponent adjustment."""
    def fetch():
        with _client() as c:
            return c.league(league=league).get_team_data(season=season)
    return _cached(CACHE / f"leagueteams_{league}_{season}.json", fetch)


# ---- tidy-frame builders --------------------------------------------------

def player_shots_df(player_id: str, league: str = LA_LIGA, seasons=tuple(SEASONS)) -> pd.DataFrame:
    df = schema.normalize_shots(player_shots(player_id), league=league)
    if seasons:
        df = df[df["season"].isin(set(seasons))]
    return df.reset_index(drop=True)


def league_attacker_seasons_df(seasons=tuple(SEASONS), league: str = LA_LIGA) -> pd.DataFrame:
    frames = [schema.normalize_player_seasons(league_players(s, league), league=league)
              for s in seasons]
    return pd.concat(frames, ignore_index=True)


def team_shots_df(team: str, seasons=tuple(SEASONS), league: str = LA_LIGA) -> pd.DataFrame:
    """All shots by all of a team's players across the given seasons (for the
    recipient-finishing diagnostic). Heavy: one request per match, cached."""
    frames = []
    for s in seasons:
        for mid in team_match_ids(team, s):
            frames.append(schema.normalize_shots(match_shots(mid), league=league))
    if not frames:
        return schema.normalize_shots([], league=league)
    df = pd.concat(frames, ignore_index=True)
    if seasons:
        df = df[df["season"].isin(set(seasons))]
    return df.reset_index(drop=True)
