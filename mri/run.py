"""
End-to-end run. Execute locally (needs internet for the first run; cached after).

    python -m mri.run

Produces, for Messi (Barcelona) and Ronaldo (Real Madrid), La Liga 2014/15-2017/18:
  1. Finishing profile        (np goals vs npxG, self-created vs assisted share)
  2. Leverage profile         (WPA per goal, garbage-time & clutch goal counts)
  3. Recipient-finishing       (who finished their chances; Suarez vs Benzema)
  4. Percentile baseline       (npxG90 / xa90 vs the La Liga attacker distribution)
and writes per-shot and per-goal CSVs to data/out/.

Whole-career or different-season views: change SEASONS in mri.ingest and re-run.
Remember the confound disclosure in the README before reading any single number.
"""
from __future__ import annotations

import os
from pathlib import Path

import pandas as pd

from . import ingest, metrics, leverage, creation, baseline, points_added, wowy, opponent_strength

OUT = Path(os.environ.get("MRI_OUT", "data/out"))
OUT.mkdir(parents=True, exist_ok=True)

PLAYERS = {
    "Lionel Messi": "Barcelona",
    "Cristiano Ronaldo": "Real Madrid",
}


def _minutes_from_seasons(seasons_df: pd.DataFrame, player_id: str) -> float:
    return float(seasons_df.loc[seasons_df["player_id"] == player_id, "minutes"].sum())


def analyse_player(name: str, team: str, seasons_df: pd.DataFrame,
                   dist: pd.DataFrame, ratings: dict, league_avg: dict,
                   do_recipient: bool = True) -> dict:
    pid = ingest.resolve_player_id(name)
    shots = ingest.player_shots_df(pid)
    minutes = _minutes_from_seasons(seasons_df, pid)

    fin = metrics.finishing_profile(shots, minutes=minutes)

    # replay EVERY match he took a shot in (all cached once team data is pulled),
    # so we have the pre-shot margin for every shot — needed for finishing value
    # over all shots, not just goals.
    all_events: list[dict] = []
    match_shots_by_id: dict = {}
    pen_shots = shots[shots["is_penalty"]]
    for mid in shots["match_id"].dropna().unique():
        ms = ingest.schema.normalize_shots(ingest.match_shots(mid))
        match_shots_by_id[mid] = ms
        all_events += leverage.reconstruct_goal_events(ms)
    scored_records = [
        {"match_id": e["match_id"], "minute": e["minute"], "pre_margin": e["pre_margin"]}
        for e in all_events
        if e["scorer_id"] == pid and not e["is_penalty"] and not e["is_owngoal"]
    ]
    scored = leverage.score_goals(scored_records)
    lev = leverage.leverage_summary(scored)
    if not scored.empty:
        scored.to_csv(OUT / f"goals_{name.replace(' ', '_')}.csv", index=False)
    shots.to_csv(OUT / f"shots_{name.replace(' ', '_')}.csv", index=False)

    # minute-neutral points: own goals (split by game state) and penalties
    # (scored/missed valued as edge over an average 78% taker; won = external).
    goal_pts = points_added.goal_points(all_events, pid)
    pen_pts = points_added.penalty_points(points_added.penalty_records(pen_shots, match_shots_by_id))
    his_shots = points_added.shots_with_margin(shots, match_shots_by_id)   # for teammate-adjusted

    # involvement totals (key passes / xGChain / xGBuildup, from season aggregates)
    prows = seasons_df[seasons_df["player_id"] == pid]
    involvement = {
        "key_passes": int(prows["key_passes"].sum()),
        "xgchain": round(float(prows["xgchain"].sum()), 2),
        "xgbuildup": round(float(prows["xgbuildup"].sum()), 2),
    }

    # opponent-adjusted open-play goal points (goal weighted by defence faced)
    goal_pts_oppadj = points_added.goal_points_opponent_adjusted(all_events, pid, ratings, league_avg)

    # WOWY: team's record in matches he played vs missed (team-mate control),
    # corrected for opponent strength (each game tagged with opponent GD/game).
    played_ids = {str(m["id"]) for m in ingest.player_match_data(pid)
                  if m.get("season") in set(ingest.SEASONS) and int(float(m.get("time", 0) or 0)) > 0}
    team_res = [r for s in ingest.SEASONS for r in ingest.team_results(team.replace(" ", "_"), s)]
    for r in team_res:
        r["opp_gd_pg"] = opponent_strength.opponent_gd_pg(ratings, r["season"], r["opponent"])
    wowy_res = wowy.on_off(team_res, played_ids)

    # percentile baseline
    base = {
        "npxg90": fin.get("np_xg_per90"),
        "npxg90_pct": baseline.percentile_of(dist, "npxg90", fin.get("np_xg_per90")),
        "npxg90_vs_median": baseline.value_over(dist, "npxg90", fin.get("np_xg_per90"), 0.5),
        "npxg90_vs_p75": baseline.value_over(dist, "npxg90", fin.get("np_xg_per90"), 0.75),
    }

    rec_summary, rec_table, creation_pts, ctx, ta = None, None, None, None, None
    if do_recipient:
        team_shots = ingest.team_shots_df(team.replace(" ", "_"))
        rec_table, rec_summary = creation.recipient_finishing(team_shots, name)
        if rec_table is not None and not rec_table.empty:
            rec_table.to_csv(OUT / f"recipients_{name.replace(' ', '_')}.csv", index=False)
        # creation_points.neutral = value of chances he made for others, on xG
        creation_pts = points_added.creation_points(team_shots, name)
        ctx = points_added.teammate_context(shots, team_shots, name)
        ctx["cast"] = points_added.cast_quality(team_shots, name, team)   # team-mates' general output
        # teammate-adjusted components (creator_share=1.0; spectrum derived in report)
        ta = points_added.teammate_adjusted_points(his_shots, creation_pts["neutral_points"])

    return {"name": name, "finishing": fin, "leverage": lev, "baseline": base,
            "recipient_summary": rec_summary, "recipient_table": rec_table,
            "events": all_events, "minutes": minutes, "goal_points": goal_pts,
            "goal_points_oppadj": goal_pts_oppadj,
            "penalty_points": pen_pts, "creation_points": creation_pts,
            "involvement": involvement, "wowy": wowy_res,
            "teammate_context": ctx, "teammate_adjusted": ta}


def main(do_recipient: bool = True):
    seasons_df = ingest.league_attacker_seasons_df()
    dist = baseline.attacker_distribution(seasons_df)
    print(f"Baseline pool: {len(dist)} qualifying La Liga attackers "
          f"(>=900 min) across 2014/15-2017/18\n")

    # --- inspect the attacker pool (who is the model comparing against?) ---
    pool = dist[["player", "minutes", "npxg90"]].sort_values("npxg90")
    pd.set_option("display.max_rows", None, "display.width", 120)
    print("Lowest npxG/90 in pool (bottom 20):")
    print(pool.head(20).to_string(index=False))
    print("\nHighest npxG/90 in pool (top 20):")
    print(pool.tail(20).to_string(index=False))
    print()

    # opponent strength ratings (every La Liga team's attack/defence per season)
    ratings = opponent_strength.team_ratings(
        {s: ingest.league_team_data(s) for s in ingest.SEASONS})
    league_avg = {s: opponent_strength.league_avg_npxga(ratings, s) for s in ingest.SEASONS}

    results = {}
    for name, team in PLAYERS.items():
        results[name] = analyse_player(name, team, seasons_df, dist, ratings, league_avg, do_recipient)

    # league-average value of a goal, estimated from the matches we replayed
    ppg = points_added.league_points_per_goal(
        [e for r in results.values() for e in r["events"]])
    print(f"League points-per-goal (sample estimate): {ppg:.3f}  "
          f"[prices replacement-level volume]\n")

    for r in results.values():
        print("=" * 72)
        print(r["name"])
        print("-" * 72)
        print("Finishing:", r["finishing"])
        print("Leverage :", r["leverage"])
        print("Baseline :", r["baseline"])

        gp, cp, pp = r["goal_points"], r["creation_points"], r["penalty_points"]
        goal_p = gp["points"]
        crea_p = cp["realized_points"] if cp else 0.0
        pen_p = pp["net_points"]
        openplay_p = goal_p + crea_p           # compared to replacement
        total_p = openplay_p + pen_p           # penalties are already net-of-average-taker
        print("Points (league-points currency, minute-neutral):")
        print(f"  open-play goals = {goal_p:6.2f}   trailing {gp['points_trailing']} "
              f"/ level {gp['points_level']} / leading {gp['points_leading']}  "
              f"({gp['goals']} goals, {gp['goals_trailing']} while behind)")
        print(f"     opponent-adjusted (by defence faced) = {r['goal_points_oppadj']:.2f}")
        if cp:
            print(f"  creation        = {crea_p:6.2f}   striker-quality effect {cp['striker_quality_effect']:+.2f} "
                  f"(neutral {cp['neutral_points']}; {cp['assisted_goals']} assisted goals / {cp['chances']} chances)")
        else:
            print(f"  creation        =   n/a    [needs team data — run with do_recipient=True]")
        print(f"  penalties       = {pen_p:6.2f}   scored {pp['scored_points']:+.2f} (x{pp['pens_scored']}), "
              f"missed {pp['missed_points']:+.2f} (x{pp['pens_missed']}), won n/a (not in Understat)")
        print(f"  TOTAL           = {total_p:6.2f}")
        par_med = points_added.points_above(openplay_p, dist, r["minutes"], ppg, 0.5)
        par_eli = points_added.points_above(openplay_p, dist, r["minutes"], ppg, 0.75)
        print(f"PAR      : vs replacement(median) = {par_med['points_above_replacement'] + pen_p:6.2f}  |  "
              f"vs elite(p75) = {par_eli['points_above_replacement'] + pen_p:6.2f}   "
              f"(open-play vs repl {par_med['points_above_replacement']}/{par_eli['points_above_replacement']}, "
              f"+ penalty net {pen_p})")

        ta, ctx = r["teammate_adjusted"], r["teammate_context"]
        if ta:
            self_v, fin_v = ta["self_created_value"], ta["assisted_finishing_value"]
            asst_chance, creation_raw = ta["assisted_chance_value"], ta["creation_for_others"]
            print("Teammate-adjusted (own contribution; chance value split passer vs shooter-positioning):")
            print(f"  self-created {self_v:.1f} + finishing {fin_v:+.1f}  then by creator_share s "
                  f"(s=1 all chance->passer; s=0 all->shooter positioning):")
            for s in (1.0, 0.7, 0.5, 0.3):
                total = self_v + fin_v + (1 - s) * asst_chance + s * creation_raw + pen_p
                print(f"     s={s:>3}: +{(1-s)*asst_chance:5.1f} positioning + {s*creation_raw:5.1f} creation "
                      f"=> {total:6.2f}")
        if ctx:
            print(f"  context: self-created {ctx['self_created_share']*100:.0f}% of his shot xG, "
                  f"service received {ctx['service_received_xg']} xG, "
                  f"share of team shot-xG {ctx['share_of_team_shot_xg']*100:.0f}% / chances {ctx['share_of_team_creation']*100:.0f}%")
            c = ctx["cast"]
            print(f"  team-mate quality (cast excl. him): {c['cast_goals']} goals, {c['cast_npxg']} npxG, "
                  f"{c['cast_chances_xg']} xG of chances created")
        w = r["wowy"]
        print(f"WOWY     : with him {w['on']['ppg']} ppg / {w['on']['gd_per_game']:+} GD ({w['on']['games']}g) "
              f"vs without {w['off']['ppg']} ppg / {w['off']['gd_per_game']:+} GD ({w['off']['games']}g)")
        print(f"     raw delta {w['gd_delta']:+} GD/g; opponent strength faced (GD/g) "
              f"on {w['on']['opp_gd_pg']:+} vs off {w['off']['opp_gd_pg']:+}  ->  "
              f"OPPONENT-ADJUSTED delta {w['adj_gd_delta']:+} GD/g  [small 'off' sample]")
        inv = r["involvement"]
        print(f"Other    : {inv['key_passes']} key passes, xGChain {inv['xgchain']}, xGBuildup {inv['xgbuildup']}")

        if r["recipient_summary"]:
            print("Creation :", r["recipient_summary"])
            if r["recipient_table"] is not None and not r["recipient_table"].empty:
                print(r["recipient_table"].head(8).to_string(index=False))
        print()
    return results


if __name__ == "__main__":
    main()
