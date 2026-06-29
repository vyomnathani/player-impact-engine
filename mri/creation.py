"""
Creation & recipient-finishing diagnostic.

The headline creation metric is xA (expected assists) -- the summed xG of the
shots a player set up -- which is *independent of whether the teammate scored*.
That is the principled fix for the Suarez-vs-Benzema worry: evaluating creation
on xA removes the teammate-finishing luck automatically.

This module then measures that teammate effect explicitly, because it's
interesting in its own right: for every chance the creator laid on, who finished
it and by how much did they beat (or miss) the expected goals of that chance?

    finishing_delta(recipient) = goals(recipient) - xA(chances from creator)
        > 0  -> recipient over-finished the creator's chances (a Suarez)
        < 0  -> recipient under-finished them              (a Benzema)

    assists - xA (creator total) = how much the creator's *recorded* assists
        ran ahead of / behind the quality of chances he actually created.

Requires the creator's TEAM shot data (all team players' shots), because a
shot's `player_assisted` field lives on the shooter's row, not the creator's.
"""
from __future__ import annotations

import pandas as pd


def recipient_finishing(team_shots: pd.DataFrame, creator_name: str) -> tuple[pd.DataFrame, dict]:
    chances = team_shots[team_shots["player_assisted"] == creator_name].copy()
    if chances.empty:
        empty = pd.DataFrame(columns=["recipient", "chances", "xa", "goals", "finishing_delta"])
        return empty, {"creator": creator_name, "chances_created": 0, "xa": 0.0,
                       "assists": 0, "assists_minus_xa": 0.0}

    chances["goal"] = chances["is_goal"].astype(int)
    by_recipient = (
        chances.groupby("player")
        .agg(chances=("xg", "size"), xa=("xg", "sum"), goals=("goal", "sum"))
        .reset_index()
        .rename(columns={"player": "recipient"})
    )
    by_recipient["finishing_delta"] = by_recipient["goals"] - by_recipient["xa"]
    by_recipient = by_recipient.sort_values("xa", ascending=False).reset_index(drop=True)

    total_xa = float(chances["xg"].sum())
    total_assists = int(chances["goal"].sum())
    summary = {
        "creator": creator_name,
        "chances_created": int(len(chances)),
        "xa": round(total_xa, 3),
        "assists": total_assists,
        "assists_minus_xa": round(total_assists - total_xa, 3),
    }
    return by_recipient.round(3), summary
