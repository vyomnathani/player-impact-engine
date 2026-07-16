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
