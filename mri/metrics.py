"""
Finishing & shot-origin decomposition.

This operationalises the part of the question that is genuinely answerable from
shot data:

  finishing premium = non-penalty goals - non-penalty xG
      -> "would a worse player have scored these?" A league-average finisher
         converts ~xG; the gap is the player's own finishing skill. (Caveat in
         the README: pre-shot xG underrates elite finishers, so this is a floor.)

  self-created vs assisted xG
      -> how teammate-dependent his chances were. A player who dribbles himself
         into high-xG positions (unassisted) is less teammate-reliant than one
         who finishes cut-backs (assisted).

Penalties are excluded from the "np" (non-penalty) figures throughout, matching
Understat's own npg/npxG convention.
"""
from __future__ import annotations

import pandas as pd


def per90(value: float, minutes: float) -> float:
    return value * 90.0 / minutes if minutes and minutes > 0 else float("nan")


def _assisted_mask(shots: pd.DataFrame) -> pd.Series:
    pa = shots["player_assisted"]
    return pa.notna() & (pa.astype(str).str.len() > 0)


def finishing_profile(shots: pd.DataFrame, minutes: float | None = None) -> dict:
    np_shots = shots[~shots["is_penalty"]]
    pen = shots[shots["is_penalty"]]

    np_goals = int(np_shots["is_goal"].sum())
    np_xg = float(np_shots["xg"].sum())

    assisted = np_shots[_assisted_mask(np_shots)]
    selfmade = np_shots[~_assisted_mask(np_shots)]

    out = {
        "np_shots": int(len(np_shots)),
        "np_goals": np_goals,
        "np_xg": round(np_xg, 3),
        "finishing_premium": round(np_goals - np_xg, 3),
        "overperformance_ratio": round(np_goals / np_xg, 3) if np_xg > 0 else float("nan"),
        "np_xg_per_shot": round(np_xg / len(np_shots), 4) if len(np_shots) else float("nan"),
        "assisted_np_xg": round(float(assisted["xg"].sum()), 3),
        "assisted_np_goals": int(assisted["is_goal"].sum()),
        "selfmade_np_xg": round(float(selfmade["xg"].sum()), 3),
        "selfmade_np_goals": int(selfmade["is_goal"].sum()),
        "selfmade_xg_share": (
            round(float(selfmade["xg"].sum()) / np_xg, 3) if np_xg > 0 else float("nan")
        ),
        "penalty_goals": int(pen["is_goal"].sum()),
        "penalty_attempts": int(len(pen)),
    }
    if minutes is not None:
        out["np_goals_per90"] = round(per90(np_goals, minutes), 3)
        out["np_xg_per90"] = round(per90(np_xg, minutes), 3)
        out["minutes"] = float(minutes)
    return out
