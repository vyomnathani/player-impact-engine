"""
Opponent strength — rate every La Liga team's attack and defence per season, so a
goal can be weighted by how hard it was to score against that defence, and a WOWY
split can be corrected for the quality of opponents faced.

Defensive rating uses npxGA per game (expected non-penalty goals conceded) — less
noisy than actual goals conceded. The per-goal factor is normalised so that a goal
against a league-AVERAGE defence is unchanged (factor 1.0); a goal against a stingy
defence is worth >1, against a leaky one <1.
"""
from __future__ import annotations


def team_ratings(team_data_by_season: dict) -> dict:
    """{season: <league get_team_data dict>} -> {(season, title): {games, npxga_pg,
    npxg_pg, gd_pg}}."""
    ratings = {}
    for season, data in team_data_by_season.items():
        for t in data.values():
            h = t.get("history", [])
            g = len(h)
            if not g:
                continue
            npxga = sum(float(m["npxGA"]) for m in h)
            npxg = sum(float(m["npxG"]) for m in h)
            scored = sum(int(m["scored"]) for m in h)
            missed = sum(int(m["missed"]) for m in h)
            ratings[(season, t["title"])] = {
                "games": g,
                "npxga_pg": npxga / g,
                "npxg_pg": npxg / g,
                "gd_pg": (scored - missed) / g,
            }
    return ratings


def league_avg_npxga(ratings: dict, season: str) -> float:
    vals = [r["npxga_pg"] for (s, _), r in ratings.items() if s == season]
    return sum(vals) / len(vals) if vals else float("nan")


def defensive_factor(ratings: dict, season: str, team: str, league_avg: float) -> float:
    """league_avg_npxGA / team_npxGA: >1 for tougher-than-average defences, 1.0 for
    average, <1 for leaky. Unknown team -> 1.0 (no adjustment)."""
    r = ratings.get((season, team))
    if not r or r["npxga_pg"] <= 0 or league_avg != league_avg:   # NaN guard
        return 1.0
    return league_avg / r["npxga_pg"]


def opponent_gd_pg(ratings: dict, season: str, team: str) -> float:
    """The opponent's season goal-difference per game (their overall strength).
    Used to correct WOWY: outperformance vs an average team = actual_GD + opp_GDpg."""
    r = ratings.get((season, team))
    return r["gd_pg"] if r else 0.0
