"""pytest suite for the data-processing layers. Run: pytest -q"""
import glob

import pandas as pd
import pytest

from mri import schema, leverage, winprob, decisive, cl_results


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
