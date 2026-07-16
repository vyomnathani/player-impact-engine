"""
Reproducible head-to-head:

    python -m mri.compare "messi" "ronaldo"
    python -m mri.compare "bale" "neymar"
    python -m mri.compare "luis suarez" "griezmann"

LA LIGA (2014/15–2017/18) works for ANY player, FULLY OFFLINE — sourced from the
committed La Liga shot dataset (`mri/laliga.py`, no Understat API). Names resolve by
substring with whole-word preference ("bale" → Gareth Bale). It reports, with no xG:
goals, assists, the realised league points their goals+assists added, and where
their club would have finished WITHOUT them (remove their goals+assists, re-rank).

ALL COMPETITIONS (combined weighted swing + Champions League trophy counterfactual)
needs the bundled per-goal logs (`data/raw/*_goals.csv`), which ship for Messi and
Ronaldo; for other players only the La Liga section runs.
"""
from __future__ import annotations

import sys

import pandas as pd

from . import laliga, decisive, cl_results, ingest, career_totals

GOAL_LOGS = {"lionel messi": "data/raw/messi_goals.csv",
             "cristiano ronaldo": "data/raw/ronaldo_goals.csv"}
CAREER_TOTALS = {"lionel messi": "data/raw/career_totals_messi.csv",
                 "cristiano ronaldo": "data/raw/career_totals_ronaldo.csv"}
_SEASON_OF = {"2014": "14/15", "2015": "15/16", "2016": "16/17", "2017": "17/18"}
_SEASONS = ["14/15", "15/16", "16/17", "17/18"]


def _ord(n: int) -> str:
    if 11 <= n % 100 <= 13:
        return f"{n}th"
    return f"{n}{ {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th') }"


def build_positions() -> dict:
    """La Liga + big-5 final positions for opponent weighting, from the committed
    standings CSV (offline — no Understat)."""
    import csv
    by = {}   # (league, season) -> {team: points}  — rank WITHIN each league
    with open("data/raw/league_standings.csv", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            by.setdefault((row["league"], row["season"]), {})[row["team"]] = int(row["points"])
    pos = {}
    for (_league, season), pts in by.items():
        label = _SEASON_OF.get(season)
        if not label:
            continue
        for i, (team, _) in enumerate(sorted(pts.items(), key=lambda kv: -kv[1]), 1):
            pos[(label, team)] = i
    return pos


def all_comps(name: str, positions: dict) -> dict | None:
    path = GOAL_LOGS.get(name.lower())
    if not path:
        return None
    gdf = decisive.normalize_goals(pd.read_csv(path), positions)
    counts = decisive.ASSIST_COUNTS.get("Messi" if "messi" in name.lower() else "Ronaldo", {})
    swing = decisive.combined_swing(gdf, counts)
    matches, groups = cl_results.load_matches(), cl_results.load_groups()
    club = "barcelona" if "messi" in name.lower() else "real madrid"
    won = {("barcelona", "14/15"), ("real madrid", "15/16"),
           ("real madrid", "16/17"), ("real madrid", "17/18")}
    ucl = {}
    for season in _SEASONS:
        _, cfpos = cl_results.group_finish(groups, season, club, cl_results.player_group_goals(gdf, season))
        ties = [t for t in cl_results.club_ties(matches, club) if t["season"] == season]
        actual = "won" if (club, season) in won else next(
            (f"out {t['stage']}" for t in ties
             if cl_results.tie_result([l["gf"] for l in t["legs"]], [l["ga"] for l in t["legs"]],
                                      [l["venue"] for l in t["legs"]]) == "OUT"), "—")
        if cfpos > 2:
            cf = f"{_ord(cfpos)} in group (out in group stage)"
        else:
            ex = None
            for t in ties:
                a, c = cl_results.counterfactual_tie(t, cl_results.player_tie_goals(gdf, season, t["stage"], t["opponent"]))
                if a == "ADV" and c != "ADV" and ex is None:
                    ex = (t["stage"], c)
            cf = (f"out in {ex[0]}" + (" (to pens)" if ex and ex[1] == "PENS" else "")) if ex else f"same ({actual})"
        ucl[season] = (actual, cf)
    return {"combined_swing": swing["combined_swing"], "ucl": ucl}


def main(argv=None):
    argv = argv or sys.argv[1:]
    if len(argv) != 2:
        print('usage: python -m mri.compare "<player A>" "<player B>"')
        return
    try:
        reps = [laliga.report(a) for a in argv]
    except LookupError as e:
        print(f"Player not found: {e}")
        return

    # Complete career totals (Tier 2) — the neutral, sourced headline, for players we have.
    tot_paths = [CAREER_TOTALS.get(r["name"].lower()) for r in reps]
    if all(tot_paths):
        print("=" * 70)
        print("CAREER TOTALS — elite clubs + country, sourced (Inter Miami/Al-Nassr excluded, to July 2026)")
        print("=" * 70)
        sums = [career_totals.career_summary(career_totals.load_totals(p)) for p in tot_paths]
        print(f"{'':<22}{reps[0]['name']:<24}{reps[1]['name']}")
        for label, key in (("goals", "goals"), ("assists", "assists"), ("goals + assists", "ga")):
            print(f"{label:<22}{sums[0][key]:<24}{sums[1][key]}")
        for label, ck, qk in (("  club/country G", "club_goals", "country_goals"),
                              ("  club/country A", "club_assists", "country_assists")):
            c0, q0 = sums[0][ck], sums[0][qk]
            c1, q1 = sums[1][ck], sums[1][qk]
            print(f"{label:<22}{f'{c0} / {q0}':<24}{f'{c1} / {q1}'}")
        print()

    print("=" * 70)
    print(f"LA LIGA 2014/15-2017/18 (realised, no xG)   {reps[0]['name']}  vs  {reps[1]['name']}")
    print("=" * 70)
    print(f"{'goals':<26}{reps[0]['goals']:<22}{reps[1]['goals']}")
    print(f"{'assists':<26}{reps[0]['assists']:<22}{reps[1]['assists']}")
    print(f"{'league points added':<26}{reps[0]['points_added']:<22}{reps[1]['points_added']}")
    print("\nWhere their club finishes WITHOUT them (remove goals+assists, re-rank):")
    for season in _SEASONS:
        cells = []
        for r in reps:
            s = r["seasons"].get(season)
            cells.append(f"{r['seasons'][season]['team'][:10]:<11}{_ord(s['actual_position'])}->{_ord(s['cf_position'])} (+{s['added']})"
                         if s else "—")
        print(f"  {season}  {cells[0]:<34}{cells[1]}")

    if not any(GOAL_LOGS.get(r["name"].lower()) for r in reps):
        print("\n(all-competition swing & UCL counterfactual ship for Messi & Ronaldo only)")
        return
    try:
        positions = build_positions()
        alls = [all_comps(r["name"], positions) for r in reps]
    except (ingest.FetchError, FileNotFoundError) as e:
        print(f"\n(all-competition section unavailable: {e})")
        return
    print("\n" + "=" * 70)
    print("ALL COMPETITIONS — combined weighted swing & UCL trophy counterfactual")
    print("=" * 70)
    print(f"{'COMBINED SWING (score)':<26}"
          f"{(alls[0]['combined_swing'] if alls[0] else '—'):<22}{alls[1]['combined_swing'] if alls[1] else '—'}")
    print("\nUCL — actual finish -> finish WITHOUT his goals:")
    for season in _SEASONS:
        for r, a in zip(reps, alls):
            if a:
                print(f"  {season} {r['name'].split()[-1]:<9}: {a['ucl'][season][0]} -> {a['ucl'][season][1]}")


if __name__ == "__main__":
    main()
