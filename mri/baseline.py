"""
Replacement / comparison baseline.

You wanted "how much better than a good-but-worse player" -- but naming a single
player (Coutinho, Bale, ...) imports that player's own context noise, and two of
the four you named were actually *teammates* of the target, which makes them
useless as a counterfactual. The defensible version is a distribution: take
every attacker in the same league-seasons, build the per-90 distribution, and
locate the player against a percentile.

  "above replacement" -> value over the ~median qualifying attacker
  "above elite"       -> value over the 75th-percentile attacker

Use named players only as illustrative anchors, and only ones who were NOT
teammates of either target (e.g. Griezmann at Atletico).
"""
from __future__ import annotations

import pandas as pd

from .metrics import per90

# Understat position tokens are GK / D / M / F / S, where **S = Substitute**,
# NOT "striker". Only "F" marks a forward. The old token set ("F","FW","S")
# matched "S", which let in every defender, midfielder and backup keeper who
# ever came off the bench: it inflated the "attacker" pool to ~580 players, ~60%
# of them non-forwards, dragging the baseline's median npxG/90 down to a
# defender-like ~0.07 and overstating the targets' edge by 25-37%. "FW" never
# appears in Understat. Match "F" only; the npxG/90 floor below still admits
# genuine goal threats coded as midfielders/wingers.
DEFAULT_ATTACKER_TOKENS = ("F",)


def _is_attacker(position: str, npxg90: float, tokens=DEFAULT_ATTACKER_TOKENS) -> bool:
    pos_tokens = set(str(position).replace(",", " ").split())
    if pos_tokens & set(tokens):
        return True
    return npxg90 >= 0.20   # fallback: clear goal threat even if position is odd


def attacker_distribution(player_seasons: pd.DataFrame, min_minutes: float = 900) -> pd.DataFrame:
    """Per-90 distribution over qualifying attackers, aggregated per player across
    the supplied league-seasons (minutes-weighted)."""
    df = player_seasons.copy()
    df = df[df["minutes"] > 0]
    agg = (
        df.groupby(["player_id", "player"])
        .agg(minutes=("minutes", "sum"), npxg=("npxg", "sum"), xa=("xa", "sum"),
             npg=("npg", "sum"), assists=("assists", "sum"), xgchain=("xgchain", "sum"))
        .reset_index()
    )
    agg = agg[agg["minutes"] >= min_minutes].copy()
    agg["npxg90"] = agg.apply(lambda r: per90(r["npxg"], r["minutes"]), axis=1)
    agg["xa90"] = agg.apply(lambda r: per90(r["xa"], r["minutes"]), axis=1)
    agg["npg90"] = agg.apply(lambda r: per90(r["npg"], r["minutes"]), axis=1)
    agg["ast90"] = agg.apply(lambda r: per90(r["assists"], r["minutes"]), axis=1)
    agg["creation90"] = agg.apply(lambda r: per90(r["npxg"] + r["xa"], r["minutes"]), axis=1)
    agg["xgchain90"] = agg.apply(lambda r: per90(r["xgchain"], r["minutes"]), axis=1)
    # A player's recorded position can vary by season; use the UNION of tokens
    # across his seasons (a forward stays a forward even if one season lists him
    # as "M S"), rather than whichever season happened to sort first.
    pos_by_player = (
        df.groupby("player_id")["position"]
        .apply(lambda s: " ".join(sorted({tok for v in s.astype(str) for tok in v.split()})))
    )
    agg = agg[agg.apply(
        lambda r: _is_attacker(pos_by_player.get(r["player_id"], ""), r["npxg90"]), axis=1)]
    return agg.reset_index(drop=True)


def percentile_of(dist: pd.DataFrame, col: str, value: float) -> float:
    """Percentile rank of `value` within dist[col] (0-100)."""
    s = dist[col].dropna()
    if s.empty:
        return float("nan")
    return float((s < value).mean() * 100.0)


def value_over(dist: pd.DataFrame, col: str, value: float, q: float = 0.5) -> float:
    s = dist[col].dropna()
    if s.empty:
        return float("nan")
    return float(value - s.quantile(q))
