"""
Leverage layer.

Understat shot rows carry the *final* scoreline, not the running one, so to know
the game state before a given goal we replay every goal in the match in minute
order. For each goal the target player scored we record the margin (from his
team's perspective) immediately before it, then ask the win-probability model
how much that goal swung the result.

This is what turns "60 goals a season" into "how much did those goals actually
matter": a 4-0 tap-in in the 85th gets ~0 credit, a 1-1 equaliser or a late
go-ahead goal gets a lot.
"""
from __future__ import annotations

import pandas as pd

from . import winprob


def reconstruct_goal_events(match_shots: pd.DataFrame) -> list[dict]:
    """Replay one match's goals in minute order and tag each with the game state
    immediately before it. The single source of truth for both scorer credit
    (leverage) and assister credit (points_added.creation_points).

    Each event carries the pre-goal margin FROM THE SCORING SIDE'S PERSPECTIVE
    (so it is directly the margin the scorer/assister faced), plus who scored,
    who assisted, and whether it was a penalty / own goal.

    Own goals are credited to the opponent of the side that conceded them.
    Same-minute goals are ordered stably (Understat's listing order); the rare
    tie barely moves the margin and never the minute.
    """
    if match_shots.empty:
        return []
    goals = (
        match_shots[match_shots["is_goal"] | match_shots["is_owngoal"]]
        .sort_values("minute", kind="stable")
        .reset_index(drop=True)
    )

    home, away = 0, 0
    events: list[dict] = []
    for _, g in goals.iterrows():
        if g["is_owngoal"]:
            scoring_side = "a" if g["team_side"] == "h" else "h"
        else:
            scoring_side = g["team_side"]
        pre_margin = (home - away) if scoring_side == "h" else (away - home)

        events.append({
            "match_id": g.get("match_id"),
            "minute": int(g["minute"]),
            "pre_margin": int(pre_margin),
            "scoring_side": scoring_side,
            "scorer_id": None if g["is_owngoal"] else g["player_id"],
            "assister": (None if g["is_owngoal"]
                         else (g["player_assisted"] if g["player_assisted"] else None)),
            "is_penalty": bool(g["is_penalty"]),
            "is_owngoal": bool(g["is_owngoal"]),
            "xg": float(g["xg"]),
            "home_team": g.get("home_team"),
            "away_team": g.get("away_team"),
            "season": g.get("season"),
        })

        if scoring_side == "h":
            home += 1
        else:
            away += 1
    return events


def reconstruct_pre_goal_margins(match_shots: pd.DataFrame, scorer_id: str) -> list[dict]:
    """Pre-goal margin/minute for each NON-PENALTY goal by scorer_id.

    Penalties still advance the scoreline inside reconstruct_goal_events (they
    change the game state for later goals) but are not credited to the scorer
    here, to stay consistent with the non-penalty framing used by every other
    metric (folding in penalty volume/conversion would distort the comparison).
    """
    return [
        {"match_id": e["match_id"], "minute": e["minute"], "pre_margin": e["pre_margin"]}
        for e in reconstruct_goal_events(match_shots)
        if e["scorer_id"] == scorer_id and not e["is_penalty"] and not e["is_owngoal"]
    ]


def score_goals(pre_goal_records: list[dict], **wp_kwargs) -> pd.DataFrame:
    """Attach win-probability-added (and expected-points-added) to each goal."""
    rows = []
    for r in pre_goal_records:
        rows.append({
            **r,
            "wpa": winprob.wpa_for_goal(r["pre_margin"], r["minute"], value="win", **wp_kwargs),
            "xpts_added": winprob.wpa_for_goal(r["pre_margin"], r["minute"], value="xpts", **wp_kwargs),
        })
    df = pd.DataFrame(rows)
    if not df.empty:
        # garbage time: moved neither win prob nor expected points (e.g. 4-0, 85')
        df["garbage_time"] = (df["wpa"] < 0.02) & (df["xpts_added"] < 0.05)
        # clutch: late (70'+) goal scored while level or behind that swung the
        # result hard -- captures both go-ahead goals (P(win) jumps) and
        # equalisers (P(win) barely moves but expected points jump), via xPts.
        df["clutch"] = (df["minute"] >= 70) & (df["pre_margin"] <= 0) & (df["xpts_added"] >= 0.5)
    return df


def leverage_summary(scored: pd.DataFrame) -> dict:
    if scored.empty:
        return {"goals": 0, "total_wpa": 0.0, "wpa_per_goal": float("nan"),
                "total_xpts_added": 0.0, "garbage_goals": 0, "clutch_goals": 0}
    return {
        "goals": int(len(scored)),
        "total_wpa": float(scored["wpa"].sum()),
        "wpa_per_goal": float(scored["wpa"].mean()),
        "total_xpts_added": float(scored["xpts_added"].sum()),
        "garbage_goals": int(scored["garbage_time"].sum()),
        "clutch_goals": int(scored["clutch"].sum()),
    }
