import pandas as pd

from mri import career, winprob, decisive


def test_career_decisiveness_separates_axes_and_sensitivity():
    club = pd.DataFrame({"weighted": [2.0, 1.0]})
    intl = pd.DataFrame({"weighted": [3.0]})
    out = career.career_decisiveness(club, intl)
    assert abs(out["club"] - 3.0) < 1e-9
    assert abs(out["country"] - 3.0) < 1e-9
    assert abs(out["combined"] - 6.0) < 1e-9
    # sensitivity scales the intl (country) contribution only
    assert abs(out["sensitivity"]["low"] - (3.0 + 0.5 * 3.0)) < 1e-9
    assert abs(out["sensitivity"]["high"] - (3.0 + 1.5 * 3.0)) < 1e-9


def test_combined_score_includes_assists_below_goals():
    """Assists enter the combined score at 0.75x the average goal decisiveness in
    the same scope, so a goal always outweighs an assist."""
    club = pd.DataFrame({"weighted": [2.0, 1.0]})   # 2 goals, sum 3.0, avg 1.5
    intl = pd.DataFrame({"weighted": [3.0]})         # 1 goal, sum 3.0, avg 3.0
    out = career.career_decisiveness(club, intl, club_assists=4, country_assists=2,
                                     assist_weight=0.75)
    assert out["goals"] == 6.0                        # 3.0 club + 3.0 country
    assert abs(out["club_assists"] - 4 * 1.5 * 0.75) < 1e-9      # 4.5
    assert abs(out["country_assists"] - 2 * 3.0 * 0.75) < 1e-9   # 4.5
    assert out["assists"] == 9.0
    assert out["combined"] == 15.0
    # an assist is worth strictly less than a goal in the same scope
    assert (out["club_assists"] / 4) < (out["club_goals"] / 2)


def test_assist_leverage_scales_assist_value():
    """The measured assist-leverage ratio scales the assist contribution (grounding
    assists in real scorelines): halving leverage halves the assist points."""
    club = pd.DataFrame({"weighted": [2.0, 1.0]})
    intl = pd.DataFrame({"weighted": [3.0]})
    base = career.career_decisiveness(club, intl, club_assists=4, country_assists=2,
                                      assist_weight=0.75, assist_leverage=1.0)
    half = career.career_decisiveness(club, intl, club_assists=4, country_assists=2,
                                      assist_weight=0.75, assist_leverage=0.5)
    assert abs(half["assists"] - 0.5 * base["assists"]) < 1e-9
    assert half["goals"] == base["goals"]        # goals unaffected


def test_load_intl_parses_player_first_score_and_weights(tmp_path):
    p = tmp_path / "i.csv"
    p.write_text(
        "Season,Competition,Stage,Date,Venue,Opponent,At_score,Result,Minute,Type,penalty\n"
        "22/23,World Cup,Final,2022-12-18,N,France,3:2,3:3,108,Left-footed shot,0\n"
        "22/23,World Cup,Group Stage,2022-11-22,N,Saudi Arabia,1:0,1:2,10,Penalty,1\n"
    )
    df = career.load_intl(str(p))
    wc_final = df.iloc[0]
    assert wc_final["pre_margin"] == 0                 # 3:2 after his goal -> was 2:2 -> go-ahead
    assert wc_final["type_mult"] == 1.0
    # World Cup final open-play go-ahead goal: points_value(0) * 5.0 * 1.0
    assert abs(wc_final["weighted"] - winprob.points_value(0) * 5.0 * 1.0) < 1e-6
    pen = df.iloc[1]
    assert pen["type_mult"] == 1.0 - decisive.PENALTY_P_CONV   # penalty discounted


def test_load_intl_honours_penalty_flag_when_type_blank(tmp_path):
    """The `penalty` column is the source of truth: a row flagged penalty=1 must be
    discounted even if the Type cell is blank (future-enrichment safety)."""
    p = tmp_path / "i.csv"
    p.write_text(
        "Season,Competition,Stage,Date,Venue,Opponent,At_score,Result,Minute,Type,penalty\n"
        "22/23,World Cup,Final,2022-12-18,N,France,1:0,3:3,23,,1\n"
    )
    df = career.load_intl(str(p))
    assert df.iloc[0]["type_mult"] == 1.0 - decisive.PENALTY_P_CONV
