"""
Normalisation layer. This is the ONLY module that knows Understat's raw field
names, so if Understat changes its schema (or you swap data providers) this is
the single place to fix. Everything downstream consumes the tidy frames below.

Understat raw shot fields (verified against the public schema):
    id, minute, result, X, Y, xG, player, h_a, player_id, situation, season,
    shotType, match_id, home_team, away_team, home_goals, away_goals, date,
    player_assisted, lastAction
  result      in {Goal, MissedShots, SavedShot, BlockedShot, ShotOnPost, OwnGoal}
  situation   in {OpenPlay, FromCorner, SetPiece, Penalty, DirectFreekick}
  h_a         in {h, a}  (whether the shooter's team was home or away)

Understat raw player-season aggregate fields:
    id, player_name, games, time, goals, xG, assists, xA, shots, key_passes,
    yellow_cards, red_cards, position, team_title/team, npg, npxG, xGChain,
    xGBuildup, season
"""
from __future__ import annotations

import pandas as pd

GOAL_RESULTS = {"Goal"}
OWNGOAL_RESULTS = {"OwnGoal"}

# internal shot columns
SHOT_COLS = [
    "shot_id", "minute", "result", "situation", "xg", "player", "player_id",
    "team_side", "player_assisted", "last_action", "shot_type", "match_id",
    "home_team", "away_team", "home_goals", "away_goals", "date", "season",
    "league", "is_goal", "is_owngoal", "is_penalty",
]


def _to_float(x, default=0.0):
    try:
        return float(x)
    except (TypeError, ValueError):
        return default


def _to_int(x, default=0):
    try:
        return int(float(x))
    except (TypeError, ValueError):
        return default


def normalize_shots(raw_shots: list[dict], league: str | None = None) -> pd.DataFrame:
    """Raw Understat shot dicts -> tidy shot DataFrame (internal schema)."""
    rows = []
    for s in raw_shots:
        result = s.get("result", "")
        situation = s.get("situation", "")
        assisted = s.get("player_assisted")
        assisted = assisted if assisted not in (None, "", "null") else None
        rows.append({
            "shot_id": s.get("id"),
            "minute": _to_int(s.get("minute")),
            "result": result,
            "situation": situation,
            "xg": _to_float(s.get("xG")),
            "player": s.get("player"),
            "player_id": str(s.get("player_id")) if s.get("player_id") is not None else None,
            "team_side": s.get("h_a"),
            "player_assisted": assisted,
            "last_action": s.get("lastAction"),
            "shot_type": s.get("shotType"),
            "match_id": str(s.get("match_id")) if s.get("match_id") is not None else None,
            "home_team": s.get("home_team") or s.get("h_team"),
            "away_team": s.get("away_team") or s.get("a_team"),
            "home_goals": _to_int(s.get("home_goals") or s.get("h_goals")),
            "away_goals": _to_int(s.get("away_goals") or s.get("a_goals")),
            "date": s.get("date"),
            "season": str(s.get("season")) if s.get("season") is not None else None,
            "league": league,
            "is_goal": result in GOAL_RESULTS,
            "is_owngoal": result in OWNGOAL_RESULTS,
            "is_penalty": situation == "Penalty",
        })
    df = pd.DataFrame(rows, columns=SHOT_COLS)
    return df


def normalize_player_seasons(raw: list[dict], league: str | None = None) -> pd.DataFrame:
    """Raw Understat player-season aggregates -> tidy DataFrame."""
    rows = []
    for p in raw:
        rows.append({
            "player_id": str(p.get("id")) if p.get("id") is not None else None,
            "player": p.get("player_name"),
            "season": str(p.get("season")) if p.get("season") is not None else None,
            "team": p.get("team_title") or p.get("team"),
            "position": p.get("position", ""),
            "games": _to_int(p.get("games")),
            "minutes": _to_float(p.get("time")),
            "goals": _to_int(p.get("goals")),
            "npg": _to_int(p.get("npg")),
            "xg": _to_float(p.get("xG")),
            "npxg": _to_float(p.get("npxG")),
            "assists": _to_int(p.get("assists")),
            "xa": _to_float(p.get("xA")),
            "shots": _to_int(p.get("shots")),
            "key_passes": _to_int(p.get("key_passes")),
            "xgchain": _to_float(p.get("xGChain")),
            "xgbuildup": _to_float(p.get("xGBuildup")),
            "league": league,
        })
    return pd.DataFrame(rows)
