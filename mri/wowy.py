"""
WOWY — "with or without you". The team-results-level team-mate control: how did
the team do in matches the player PLAYED versus matches he MISSED?

This is the only view here that captures TOTAL impact (defence, pressing, gravity,
off-ball) rather than just on-ball shot/creation output, and it controls for the
supporting cast automatically — the "off" games are the same squad minus the
player.

HEAVY CAVEATS (read before quoting):
  * Elite players miss very few games, so the "off" sample is small -> wide error
    bars; treat the delta as directional, not precise.
  * Missed games are non-random: rest/rotation often coincides with weaker
    opponents or dead rubbers, and injuries cluster. A proper version adjusts for
    opponent strength and home/away; this is the raw split.
  * Binary on/off (any minutes = "on"); a refinement would weight by minutes.
"""
from __future__ import annotations


def _points(gf: int, ga: int) -> int:
    return 3 if gf > ga else (1 if gf == ga else 0)


def _agg(rows: list[dict]) -> dict:
    n = len(rows)
    if not n:
        return {"games": 0, "ppg": float("nan"), "gd_per_game": float("nan"),
                "gf_per_game": float("nan"), "ga_per_game": float("nan"),
                "adj_gd_per_game": float("nan"), "opp_gd_pg": float("nan")}
    # opponent-adjusted GD: outperformance vs what an AVERAGE team would manage
    # against the same opponents = actual_GD + opponent's season GD-per-game.
    opp = [r.get("opp_gd_pg", 0.0) for r in rows]
    adj = [(r["gf"] - r["ga"]) + r.get("opp_gd_pg", 0.0) for r in rows]
    return {
        "games": n,
        "ppg": round(sum(_points(r["gf"], r["ga"]) for r in rows) / n, 3),
        "gd_per_game": round(sum(r["gf"] - r["ga"] for r in rows) / n, 3),
        "gf_per_game": round(sum(r["gf"] for r in rows) / n, 3),
        "ga_per_game": round(sum(r["ga"] for r in rows) / n, 3),
        "adj_gd_per_game": round(sum(adj) / n, 3),     # opponent-adjusted
        "opp_gd_pg": round(sum(opp) / n, 3),           # avg opponent strength faced
    }


def on_off(team_results: list[dict], played_match_ids: set) -> dict:
    """team_results: [{match_id, gf, ga, opp_gd_pg?}]; played_match_ids: matches the
    player featured in. Returns the team's per-game record on vs off, with raw and
    opponent-adjusted deltas. If rows carry `opp_gd_pg`, the adjusted figures
    correct for the strength of opponents faced in each split."""
    on = [r for r in team_results if r["match_id"] in played_match_ids]
    off = [r for r in team_results if r["match_id"] not in played_match_ids]
    o, f = _agg(on), _agg(off)
    has_off = f["games"] > 0
    return {
        "on": o,
        "off": f,
        "ppg_delta": round(o["ppg"] - f["ppg"], 3) if has_off else float("nan"),
        "gd_delta": round(o["gd_per_game"] - f["gd_per_game"], 3) if has_off else float("nan"),
        "adj_gd_delta": round(o["adj_gd_per_game"] - f["adj_gd_per_game"], 3) if has_off else float("nan"),
    }
