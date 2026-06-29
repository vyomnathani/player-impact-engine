"""pytest suite for the data-processing layers. Run: pytest -q"""
import glob

import pandas as pd
import pytest

from mri import schema, leverage, metrics, creation, baseline, winprob, points_added, wowy, opponent_strength, decisive, cl_results


def raw_shot(**kw):
    d = dict(id="1", minute=10, result="Goal", situation="OpenPlay", xG="0.1",
             player="P", player_id="pid", h_a="h", player_assisted=None,
             lastAction="Pass", shotType="LeftFoot", match_id="m1",
             home_team="H", away_team="A", home_goals="1", away_goals="0",
             date="2016-01-01", season="2016")
    d.update(kw)
    return d


def test_scoreline_reconstruction_and_garbage_flag():
    df = schema.normalize_shots([
        raw_shot(minute=10, h_a="h", player_id="pid"),
        raw_shot(minute=30, h_a="h", player_id="pid"),
        raw_shot(minute=50, h_a="h", player_id="pid"),
        raw_shot(minute=85, h_a="h", player_id="pid"),
    ])
    recs = leverage.reconstruct_pre_goal_margins(df, "pid")
    assert [r["pre_margin"] for r in recs] == [0, 1, 2, 3]
    scored = leverage.score_goals(recs)
    assert bool(scored.iloc[-1]["garbage_time"]) is True


def test_clutch_equaliser():
    df = schema.normalize_shots([
        raw_shot(minute=20, h_a="h", player_id="home1"),
        raw_shot(minute=40, h_a="a", player_id="pid"),
        raw_shot(minute=70, h_a="h", player_id="home1"),
        raw_shot(minute=88, h_a="a", player_id="pid"),
    ])
    recs = leverage.reconstruct_pre_goal_margins(df, "pid")
    assert [r["pre_margin"] for r in recs] == [-1, -1]
    scored = leverage.score_goals(recs)
    assert bool(scored[scored["minute"] == 88].iloc[0]["clutch"]) is True
    assert bool(scored[scored["minute"] == 40].iloc[0]["clutch"]) is False


def test_own_goal_credited_to_opponent():
    df = schema.normalize_shots([
        raw_shot(minute=20, h_a="a", result="OwnGoal", player_id="opp"),
        raw_shot(minute=50, h_a="h", player_id="pid"),
    ])
    recs = leverage.reconstruct_pre_goal_margins(df, "pid")
    assert recs[0]["pre_margin"] == 1


def test_finishing_excludes_penalties_and_splits_origin():
    df = schema.normalize_shots([
        raw_shot(result="Goal", situation="OpenPlay", xG="0.1", player_assisted="A"),
        raw_shot(result="MissedShots", situation="OpenPlay", xG="0.5", player_assisted=None),
        raw_shot(result="Goal", situation="Penalty", xG="0.76"),
        raw_shot(result="Goal", situation="OpenPlay", xG="0.2", player_assisted=None),
    ])
    fp = metrics.finishing_profile(df, minutes=900)
    assert fp["np_shots"] == 3
    assert fp["np_goals"] == 2
    assert abs(fp["np_xg"] - 0.8) < 1e-6
    assert abs(fp["finishing_premium"] - 1.2) < 1e-6
    assert fp["penalty_goals"] == 1
    assert abs(fp["selfmade_np_xg"] - 0.7) < 1e-6


def test_recipient_finishing():
    df = schema.normalize_shots([
        raw_shot(player="Suarez", player_id="s", result="Goal", xG="0.2", player_assisted="Creator"),
        raw_shot(player="Suarez", player_id="s", result="Goal", xG="0.1", player_assisted="Creator"),
        raw_shot(player="Benzema", player_id="b", result="MissedShots", xG="0.6", player_assisted="Creator"),
        raw_shot(player="Benzema", player_id="b", result="Goal", xG="0.5", player_assisted="Creator"),
        raw_shot(player="Other", player_id="o", result="Goal", xG="0.3", player_assisted="Else"),
    ])
    tbl, summ = creation.recipient_finishing(df, "Creator")
    assert summ["chances_created"] == 4
    assert summ["assists"] == 3
    assert tbl[tbl["recipient"] == "Suarez"].iloc[0]["finishing_delta"] > 0
    assert tbl[tbl["recipient"] == "Benzema"].iloc[0]["finishing_delta"] < 0


def test_baseline_percentile_and_attacker_filter():
    dist = pd.DataFrame({"npxg90": [0.2, 0.4, 0.6, 0.8, 1.0]})
    assert abs(baseline.percentile_of(dist, "npxg90", 0.7) - 60.0) < 1e-9
    assert abs(baseline.value_over(dist, "npxg90", 0.7, 0.5) - 0.1) < 1e-9

    seasons = schema.normalize_player_seasons([
        dict(id="1", player_name="Fwd1", season="2016", time="1800", npxG="9.0",
             xA="3.6", npg="8", xGChain="12.0", position="F"),
        dict(id="3", player_name="Keeper", season="2016", time="3000", npxG="0.0",
             xA="0.1", npg="0", xGChain="0.2", position="GK"),
    ])
    adist = baseline.attacker_distribution(seasons, min_minutes=900)
    assert len(adist) == 1
    assert abs(adist.iloc[0]["npxg90"] - 0.45) < 1e-6


def test_attacker_filter_excludes_substitute_token():
    """Regression: Understat 'S' = Substitute, not Striker. A defender/midfielder
    who came off the bench ('D S' / 'M S') must NOT be counted as an attacker."""
    seasons = schema.normalize_player_seasons([
        dict(id="1", player_name="Fwd", season="2016", time="1800", npxG="9.0",
             xA="3.6", npg="8", xGChain="12.0", position="F S"),      # forward + sub -> in
        dict(id="2", player_name="Defender", season="2016", time="1800", npxG="0.5",
             xA="0.2", npg="0", xGChain="1.0", position="D S"),       # sub defender -> OUT
        dict(id="3", player_name="Midfielder", season="2016", time="1800", npxG="1.0",
             xA="2.0", npg="1", xGChain="5.0", position="M S"),       # low-xG sub mid -> OUT
        dict(id="4", player_name="AttackMid", season="2016", time="1800", npxG="6.0",
             xA="3.0", npg="5", xGChain="9.0", position="M S"),       # high-xG mid -> in (floor)
    ])
    adist = baseline.attacker_distribution(seasons, min_minutes=900)
    names = set(adist["player"])
    assert "Fwd" in names and "AttackMid" in names
    assert "Defender" not in names and "Midfielder" not in names


def test_leverage_excludes_penalty_goals():
    """A penalty still advances the scoreline but earns the scorer no WPA credit."""
    df = schema.normalize_shots([
        raw_shot(minute=20, h_a="h", player_id="pid", situation="Penalty"),  # 1-0, not credited
        raw_shot(minute=60, h_a="h", player_id="pid", situation="OpenPlay"),  # 2-0, credited
    ])
    recs = leverage.reconstruct_pre_goal_margins(df, "pid")
    assert len(recs) == 1                      # only the open-play goal is credited
    assert recs[0]["minute"] == 60
    assert recs[0]["pre_margin"] == 1          # penalty already made it 1-0


def test_points_value_is_minute_neutral_and_decays_to_garbage():
    pv = winprob.points_value
    # margin-only signature: no minute term => an early and late 1-0 are equal
    assert pv(0) > pv(1) > pv(2) > pv(3)       # diminishing returns by margin
    assert pv(4) < 0.05                        # 4-0 -> 5-0 padding is ~0
    assert pv(-1) > 0.4                        # equaliser is highly valuable


def test_goal_points_excludes_penalties_and_others():
    events = [
        {"scorer_id": "pid", "pre_margin": 0, "is_penalty": False, "is_owngoal": False},
        {"scorer_id": "pid", "pre_margin": 3, "is_penalty": False, "is_owngoal": False},
        {"scorer_id": "pid", "pre_margin": 0, "is_penalty": True,  "is_owngoal": False},  # pen
        {"scorer_id": "x",   "pre_margin": 0, "is_penalty": False, "is_owngoal": False},  # other
    ]
    gp = points_added.goal_points(events, "pid")
    assert gp["goals"] == 2
    assert abs(gp["points"] - (winprob.points_value(0) + winprob.points_value(3))) < 1e-3


def test_creation_points_embeds_striker_quality():
    pv = winprob.points_value
    team_shots = schema.normalize_shots([
        raw_shot(minute=30, h_a="h", player="Suarez", player_id="s", result="Goal",
                 xG="0.3", player_assisted="Creator"),         # low-xG chance, finished
        raw_shot(minute=60, h_a="h", player="Benzema", player_id="b", result="MissedShots",
                 xG="0.7", player_assisted="Creator"),         # high-xG chance, wasted
        raw_shot(minute=70, h_a="a", player="Opp", player_id="o", result="Goal",
                 xG="0.4", player_assisted="Someone"),         # not the creator's
    ])
    cp = points_added.creation_points(team_shots, "Creator")
    assert cp["chances"] == 2 and cp["assisted_goals"] == 1
    assert abs(cp["realized_points"] - pv(0)) < 1e-3
    assert abs(cp["neutral_points"] - (0.3 * pv(0) + 0.7 * pv(1))) < 1e-3
    # finishing the low-xG chance while wasting the high-xG one => realised > neutral
    assert cp["striker_quality_effect"] > 0


def test_points_above_replacement_arithmetic():
    dist = pd.DataFrame({"npg90": [0.1, 0.2, 0.3, 0.4, 0.5],
                         "ast90": [0.0, 0.1, 0.1, 0.2, 0.2]})
    par = points_added.points_above(5.0, dist, minutes=900, points_per_goal=0.5, q=0.5)
    # median npg90=0.3, ast90=0.1 => (0.4)*0.5*900/90 = 2.0 replacement points
    assert abs(par["replacement_points"] - 2.0) < 1e-9
    assert abs(par["points_above_replacement"] - 3.0) < 1e-9


def test_goal_points_credits_trailing_goals():
    """Goals scored while behind are credited regardless of the final result."""
    events = [
        {"scorer_id": "pid", "pre_margin": -1, "is_penalty": False, "is_owngoal": False},
        {"scorer_id": "pid", "pre_margin": 0,  "is_penalty": False, "is_owngoal": False},
        {"scorer_id": "pid", "pre_margin": 2,  "is_penalty": False, "is_owngoal": False},
    ]
    gp = points_added.goal_points(events, "pid")
    assert gp["goals_trailing"] == 1
    assert gp["points_trailing"] > 0          # the equaliser-from-behind counts
    assert abs((gp["points_trailing"] + gp["points_level"] + gp["points_leading"])
               - gp["points"]) < 1e-3


def test_penalty_points_scored_missed_won():
    pv0 = winprob.points_value(0)
    pr = points_added.penalty_points([          # default baseline p_conv=0.78
        {"is_goal": True,  "xg": 0.78, "pre_margin": 0},   # scored at level
        {"is_goal": False, "xg": 0.78, "pre_margin": 0},   # missed at level
    ])
    assert abs(pr["scored_points"] - 0.22 * pv0) < 1e-3    # (1-p) edge over baseline
    assert abs(pr["missed_points"] + 0.78 * pv0) < 1e-3    # -p cost of blowing it
    assert pr["scored_points"] < 0.5 * pv0                 # a pen << an open-play goal
    won = points_added.penalty_points([], pens_won=[{"pre_margin": 0}])  # only pre_margin needed
    assert abs(won["won_points"] - 0.78 * pv0) < 1e-3      # winning a pen ~= 78% of a goal


def test_teammate_adjusted_splits_goal_between_creator_and_finisher():
    pv0 = winprob.points_value(0)
    shots = [
        {"is_goal": True, "xg": 0.3, "pre_margin": 0, "assisted": False},  # self-created goal
        {"is_goal": True, "xg": 0.6, "pre_margin": 0, "assisted": True},   # finished a mate's chance
    ]
    ta = points_added.teammate_adjusted_points(shots, creation_for_others_value=1.0)
    assert abs(ta["self_created_value"] - pv0) < 1e-3            # full value, no team-mate
    assert abs(ta["assisted_finishing_value"] - 0.4 * pv0) < 1e-3  # only (1-xG) of a served goal
    assert abs(ta["teammate_adjusted_open_play"] - (pv0 + 0.4 * pv0 + 1.0)) < 1e-3


def test_creator_share_shifts_chance_value_to_shooter():
    pv0 = winprob.points_value(0)
    shots = [
        {"is_goal": True, "xg": 0.3, "pre_margin": 0, "assisted": False},
        {"is_goal": True, "xg": 0.6, "pre_margin": 0, "assisted": True},
    ]
    s1 = points_added.teammate_adjusted_points(shots, 1.0, creator_share=1.0)
    s0 = points_added.teammate_adjusted_points(shots, 1.0, creator_share=0.0)
    assert abs(s1["assisted_chance_value"] - 0.6 * pv0) < 1e-3
    assert abs(s1["positioning_value"] - 0.0) < 1e-9            # s=1: nothing to shooter
    assert abs(s0["positioning_value"] - 0.6 * pv0) < 1e-3      # s=0: full chance to shooter
    assert abs(s0["teammate_adjusted_open_play"] - (pv0 + 0.4 * pv0 + 0.6 * pv0)) < 1e-3


def test_cast_quality_excludes_player_and_opponents():
    team = schema.normalize_shots([
        raw_shot(player="P", player_id="p", h_a="h", home_team="MyTeam", away_team="Opp", result="Goal", xG="0.4", player_assisted=None),
        raw_shot(player="Mate", player_id="m", h_a="h", home_team="MyTeam", away_team="Opp", result="Goal", xG="0.3", player_assisted="P"),
        raw_shot(player="Mate2", player_id="m2", h_a="h", home_team="MyTeam", away_team="Opp", result="MissedShots", xG="0.2", player_assisted="Mate"),
        raw_shot(player="Enemy", player_id="e", h_a="a", home_team="MyTeam", away_team="Opp", result="Goal", xG="0.5", player_assisted=None),
    ])
    cq = points_added.cast_quality(team, "P", "MyTeam")
    assert cq["cast_goals"] == 1                       # Mate's goal (not P, not the opponent)
    assert abs(cq["cast_npxg"] - 0.5) < 1e-6           # 0.3 + 0.2
    assert abs(cq["cast_chances_xg"] - 0.2) < 1e-6     # excludes P's own assist


def test_finishing_value_is_goals_minus_xg_weighted():
    pv0 = winprob.points_value(0)
    shots = [
        {"is_goal": True,  "xg": 0.2, "pre_margin": 0, "assisted": True},
        {"is_goal": False, "xg": 0.5, "pre_margin": 0, "assisted": False},
    ]
    assert abs(points_added.finishing_value(shots) - (0.8 - 0.5) * pv0) < 1e-6


def test_teammate_context_service_and_shares():
    player = schema.normalize_shots([
        raw_shot(player="P", player_id="p", xG="0.3", player_assisted=None),
        raw_shot(player="P", player_id="p", xG="0.5", player_assisted="Mate"),
    ])
    team = schema.normalize_shots([
        raw_shot(player="P", player_id="p", xG="0.3", player_assisted=None),
        raw_shot(player="P", player_id="p", xG="0.5", player_assisted="Mate"),
        raw_shot(player="Mate", player_id="m", xG="0.4", player_assisted="P"),
    ])
    ctx = points_added.teammate_context(player, team, "P")
    assert abs(ctx["service_received_xg"] - 0.5) < 1e-6
    assert abs(ctx["self_created_share"] - 0.375) < 1e-3
    assert abs(ctx["share_of_team_shot_xg"] - 0.667) < 1e-3


def test_wowy_on_off_split():
    res = wowy.on_off(
        [{"match_id": "1", "gf": 2, "ga": 0}, {"match_id": "2", "gf": 1, "ga": 1},
         {"match_id": "3", "gf": 0, "ga": 2}],
        played_match_ids={"1", "2"})
    assert res["on"]["games"] == 2 and abs(res["on"]["ppg"] - 2.0) < 1e-9
    assert res["off"]["games"] == 1 and abs(res["off"]["ppg"] - 0.0) < 1e-9
    assert abs(res["ppg_delta"] - 2.0) < 1e-9


def test_opponent_strength_ratings_and_factor():
    data = {"2016": {
        "1": {"title": "StrongDef", "history": [{"npxGA": "0.5", "npxG": "2.0", "scored": 2, "missed": 0}] * 2},
        "2": {"title": "WeakDef",   "history": [{"npxGA": "2.0", "npxG": "1.0", "scored": 1, "missed": 2}] * 2},
    }}
    rat = opponent_strength.team_ratings(data)
    lavg = opponent_strength.league_avg_npxga(rat, "2016")
    assert abs(lavg - 1.25) < 1e-9
    assert abs(opponent_strength.defensive_factor(rat, "2016", "StrongDef", lavg) - 2.5) < 1e-6
    assert abs(opponent_strength.defensive_factor(rat, "2016", "WeakDef", lavg) - 0.625) < 1e-6
    assert opponent_strength.defensive_factor(rat, "2016", "Unknown", lavg) == 1.0
    assert abs(opponent_strength.opponent_gd_pg(rat, "2016", "WeakDef") + 1.0) < 1e-9


def test_goal_points_opponent_adjusted_weights_by_defence():
    data = {"2016": {
        "1": {"title": "StrongDef", "history": [{"npxGA": "0.5", "npxG": "2.0", "scored": 2, "missed": 0}] * 2},
        "2": {"title": "WeakDef",   "history": [{"npxGA": "2.0", "npxG": "1.0", "scored": 1, "missed": 2}] * 2},
    }}
    rat = opponent_strength.team_ratings(data)
    lavg = {"2016": opponent_strength.league_avg_npxga(rat, "2016")}
    events = [
        {"scorer_id": "p", "is_penalty": False, "is_owngoal": False, "pre_margin": 0,
         "scoring_side": "h", "home_team": "Mine", "away_team": "StrongDef", "season": "2016"},
        {"scorer_id": "p", "is_penalty": False, "is_owngoal": False, "pre_margin": 0,
         "scoring_side": "a", "home_team": "WeakDef", "away_team": "Mine", "season": "2016"},
    ]
    oa = points_added.goal_points_opponent_adjusted(events, "p", rat, lavg)
    assert abs(oa - (2.5 + 0.625) * winprob.points_value(0)) < 1e-3


def test_wowy_opponent_adjustment_corrects_schedule():
    res = wowy.on_off([
        {"match_id": "1", "gf": 3, "ga": 0, "opp_gd_pg": -1.0},   # beat weak team, played
        {"match_id": "2", "gf": 1, "ga": 1, "opp_gd_pg": 1.0},    # drew strong team, played
        {"match_id": "3", "gf": 2, "ga": 0, "opp_gd_pg": -1.0},   # beat weak team, missed
    ], played_match_ids={"1", "2"})
    assert res["gd_delta"] < 0          # raw: looks worse with him (off games were soft)
    assert res["adj_gd_delta"] > 0      # opponent-adjusted: flips positive


def test_decisive_venue_aware_scores_and_stage_labels():
    assert decisive._club_opp("0:05", "A") == (5, 0)   # away club score is 2nd number
    assert decisive._club_opp("3:00", "H") == (3, 0)   # home club score is 1st
    assert decisive._canon_stage("last 16") == "Round of 16"
    assert decisive._canon_stage("final") == "Final"


def test_decisive_normalize_weights_cl_knockout_vs_elite():
    df = pd.DataFrame([
        {"Season": "15/16", "Competition": "UEFA Champions League", "Matchday": "last 16",
         "Venue": "A", "Opponent": "Bayern Munich", "At_score": "0:01", "Result": "0:02"},
        {"Season": "10/11", "Competition": "LaLiga", "Matchday": "1",     # out of window
         "Venue": "H", "Opponent": "X", "At_score": "1:00", "Result": "1:00"},
    ])
    n = decisive.normalize_goals(df)
    assert len(n) == 1
    row = n.iloc[0]
    assert row["club_score"] == 1 and row["pre_margin"] == 0
    # CL R16 (1.5) x Bundesliga(Bayern) opponent: band 1.3 (no standing) x league 0.95
    assert abs(row["weighted"] - winprob.points_value(0) * 1.5 * (1.3 * 0.95)) < 1e-6


def test_position_bands_and_progressive_comp_stage():
    assert decisive.position_weight(1) == 1.5     # champion
    assert decisive.position_weight(4) == 1.3     # 2nd-5th
    assert decisive.position_weight(9) == 1.0     # 6th-10th
    assert decisive.position_weight(14) == 0.8    # 11th-15th
    assert decisive.position_weight(19) == 0.6    # rest
    # Copa final = 2x La Liga; CL rises group -> final
    assert decisive.comp_stage_weight("Copa del Rey", "Final") == 2.0
    assert (decisive.comp_stage_weight("UEFA Champions League", "Final")
            > decisive.comp_stage_weight("UEFA Champions League", "Quarter-Finals")
            > decisive.comp_stage_weight("UEFA Champions League", "Group Stage"))


def test_opponent_weight_position_and_league():
    pos = {("16/17", "Real Madrid"): 1, ("16/17", "Granada"): 20}
    assert (decisive.opponent_weight("LaLiga", "Real Madrid", "16/17", pos)
            > decisive.opponent_weight("LaLiga", "Granada CF", "16/17", pos))
    # cross-league: Ligue 1 (PSG) rated below Bundesliga (Bayern)
    assert (decisive.opponent_weight("UEFA Champions League", "Paris Saint-Germain", "15/16", {})
            < decisive.opponent_weight("UEFA Champions League", "Bayern Munich", "15/16", {}))


def test_cl_tie_result_and_counterfactual():
    assert cl_results.tie_result([2, 1], [1, 0], ["A", "H"]) == "ADV"   # 3-1 aggregate
    assert cl_results.tie_result([0, 1], [2, 1], ["A", "H"]) == "OUT"   # 1-3 aggregate
    assert cl_results.tie_result([2, 0], [1, 1], ["A", "H"]) == "ADV"   # 2-2, away goals
    assert cl_results.tie_result([1, 1], [1, 1], ["A", "H"]) == "PENS"  # level all round
    tie = {"legs": [{"venue": "A", "gf": 0, "ga": 2}, {"venue": "H", "gf": 3, "ga": 0}]}
    actual, cf = cl_results.counterfactual_tie(tie, {"H": 3})           # Wolfsburg-style
    assert actual == "ADV" and cf == "OUT"
    assert cl_results.team_key("Bayern München (GER)") == cl_results.team_key("Bayern Munich")


def _has_laliga():
    return bool(glob.glob("data/raw/laliga_shots/shots_*.csv"))


def test_laliga_resolver_whole_word_beats_substring():
    """Regression: 'bale' must resolve to Gareth Bale, not 'Balenziaga'."""
    if not _has_laliga():
        pytest.skip("La Liga shot dataset not present")
    from mri import laliga
    assert laliga.resolve("bale")[1] == "Gareth Bale"
    assert laliga.resolve("suarez")[1] == "Luis Suárez"
    assert laliga.resolve("messi")[1] == "Lionel Messi"


def test_laliga_offline_engine_table_and_totals():
    """The whole La Liga analysis runs offline from the committed dataset."""
    if not _has_laliga():
        pytest.skip("La Liga shot dataset not present")
    from mri import laliga
    pts, gd = laliga.league_table("2014")
    champ = sorted(pts, key=lambda t: (-pts[t], -gd[t]))[0]
    assert champ == "Barcelona" and pts[champ] == 94      # derived table matches reality
    rep = laliga.report("messi")
    assert rep["goals"] == 140 and rep["assists"] == 55
    assert rep["seasons"]["14/15"]["cf_position"] == 4    # Barça -> 4th without his G+A


def test_league_scoring_makes_low_scoring_goals_worth_more():
    # a go-ahead goal in a low-scoring league swings the result more than in a high-scoring one
    assert (winprob.points_value(0, lambda_for=1.2, lambda_against=1.2)
            > winprob.points_value(0)
            > winprob.points_value(0, lambda_for=1.5, lambda_against=1.5))


def test_career_recovers_excel_mangled_seasons():
    """The source mangles 11/12 -> '11-Dec' and 12/13 -> 'Dec-13'; both must be recovered."""
    if not glob.glob("data/raw/messi_goals.csv"):
        pytest.skip("goal logs not present")
    from mri import career
    df = career.load("data/raw/messi_goals.csv")
    assert df["Season"].nunique() == 19                    # 04/05..22/23, no gaps
    assert (df["Season"] == "11/12").sum() >= 70           # the 73-goal season recovered
    assert len(df) == 704                                  # every career goal kept


def test_decisive_laliga_points_added_and_trophy():
    la = decisive.normalize_goals(pd.DataFrame([
        {"Season": "15/16", "Competition": "LaLiga", "Matchday": "1", "Venue": "H",
         "Opponent": "X", "At_score": "1:00", "Result": "1:00"},   # lone goal in a 1-0 win
    ]))
    assert decisive.laliga_points_added(la)["15/16"] == 2   # win (3) vs draw (1)

    tbl = {"A": 90, "B": 88, "C": 80}
    assert decisive.trophy_counterfactual(tbl, "A", 5)["cf_position"] == 2   # margin 2, remove 5 -> lose
    assert decisive.trophy_counterfactual(tbl, "A", 1)["cf_position"] == 1   # remove 1 -> safe
