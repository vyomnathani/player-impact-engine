"""Replacement-level baseline for the title counterfactuals.

Removing a player's goals and assists and re-running the league assumes his team
gets nothing from whoever plays instead. That overstates his value. Here the
stand-in is a replacement-level player: someone at the `quantile` of goals +
assists per 90 among La Liga regulars (at least `min_minutes`) in the same
position group that season. Default: the 25th percentile of regulars.

The replacement is credited with that rate over the minutes the player actually
played. His expected goal involvements are spread evenly over the team's league
matches and added as Poisson-distributed team goals, so each match yields an
expected points total rather than a fixed result.

Data: data/raw/laliga_player_seasons.csv (Understat league tables, minutes per
player-season; built by scripts/build_laliga_player_seasons.py).
"""
from __future__ import annotations

import csv
import functools
import math

import numpy as np

DATA = "data/raw/laliga_player_seasons.csv"
REPLACEMENT_Q = 0.25      # default replacement level: 25th percentile of regulars
MIN_MINUTES = 900         # a "regular" played at least ten full matches
_GROUPS = ("GK", "F", "M", "D")
_MAX_GOALS = 12           # Poisson sum truncation; the tail mass goes to the last term


@functools.lru_cache(maxsize=1)
def player_seasons() -> tuple[dict, ...]:
    with open(DATA, encoding="utf-8") as fh:
        rows = []
        for r in csv.DictReader(fh):
            for k in ("games", "minutes", "goals", "assists"):
                r[k] = int(r[k])
            rows.append(r)
    return tuple(rows)


def position_group(position: str) -> str | None:
    """Understat lists every position a player was used in ('F M S'). The most
    attacking listed outfield role decides the group; 'S' (substitute) alone is
    not a group."""
    tokens = str(position).split()
    for g in _GROUPS:
        if g in tokens:
            return g
    return None


def season_row(player_id: str, season: str) -> dict | None:
    for r in player_seasons():
        if r["player_id"] == str(player_id) and r["season"] == season:
            return r
    return None


@functools.lru_cache(maxsize=None)
def replacement_rate(season: str, group: str, q: float = REPLACEMENT_Q,
                     min_minutes: int = MIN_MINUTES, goals_only: bool = False) -> float:
    """Per-90 rate at quantile q among regulars of a position group in a season.
    goals_only=False -> goals + assists; True -> goals."""
    if q <= 0:
        return 0.0
    vals = [((r["goals"] if goals_only else r["goals"] + r["assists"]) / r["minutes"]) * 90
            for r in player_seasons()
            if r["season"] == season and r["minutes"] >= min_minutes
            and position_group(r["position"]) == group]
    if not vals:
        raise LookupError(f"no {group} regulars in {season}")
    return float(np.quantile(vals, q))


def poisson_pmf(lam: float) -> list[float]:
    """P(X=k) for k = 0.._MAX_GOALS, with the tail folded into the last entry."""
    if lam <= 0:
        return [1.0] + [0.0] * _MAX_GOALS
    p = [math.exp(-lam) * lam ** k / math.factorial(k) for k in range(_MAX_GOALS)]
    p.append(max(0.0, 1.0 - sum(p)))
    return p


def _match_points(gf: int, ga: int) -> int:
    return 3 if gf > ga else (1 if gf == ga else 0)


def expected_points(gf: int, ga: int, lam: float) -> float:
    """Expected league points when the team scores gf + X, X ~ Poisson(lam)."""
    return sum(pk * _match_points(gf + k, ga) for k, pk in enumerate(poisson_pmf(lam)))


def tie_advance_probability(legs: list[dict], removed_by_venue: dict, lam_per_leg: float,
                            tie_result) -> float:
    """P(club advances) in a knockout tie after removing a player's goals and giving
    each leg X ~ Poisson(lam_per_leg) replacement goals. A level tie (extra time /
    penalties) counts as 0.5. `tie_result` is cl_results.tie_result."""
    gf = [max(0, l["gf"] - removed_by_venue.get(l["venue"], 0)) for l in legs]
    ga = [l["ga"] for l in legs]
    venues = [l["venue"] for l in legs]
    pmf = poisson_pmf(lam_per_leg)
    total = 0.0

    def rec(i, added, prob):
        nonlocal total
        if i == len(legs):
            res = tie_result([g + a for g, a in zip(gf, added)], ga, venues)
            total += prob * (1.0 if res == "ADV" else 0.5 if res == "PENS" else 0.0)
            return
        for k, pk in enumerate(pmf):
            if pk > 0:
                rec(i + 1, added + [k], prob * pk)

    rec(0, [], 1.0)
    return total
