import glob

import pandas as pd
import pytest

FILES = {"Messi": "data/raw/intl_goals_messi.csv",
         "Ronaldo": "data/raw/intl_goals_ronaldo.csv"}
COLS = {"Season", "Competition", "Stage", "Date", "Venue", "Opponent",
        "At_score", "Result", "Minute", "Type", "penalty"}
# sourced actuals (Wikipedia international goal lists, July 2026): Messi 125, Ronaldo 146.
BANDS = {"Messi": (118, 132), "Ronaldo": (140, 152)}


@pytest.mark.parametrize("name,path", FILES.items())
def test_intl_goals_schema_and_counts(name, path):
    if not glob.glob(path):
        pytest.skip("intl data not present")
    df = pd.read_csv(path)
    assert COLS.issubset(df.columns)
    lo, hi = BANDS[name]
    assert lo <= len(df) <= hi, f"{name} intl goals {len(df)} outside {lo}-{hi}"
    assert df["penalty"].isin([0, 1]).all()
    # every running score parses as n:m
    assert df["At_score"].str.match(r"^\d+:\d+$").all()
    assert df["Competition"].notna().all() and df["Stage"].notna().all()
    # major tournaments represented
    assert (df["Competition"] == "World Cup").any()
    # World Cup final labelled for Messi (2022)
    if name == "Messi":
        assert ((df["Competition"] == "World Cup") & (df["Stage"] == "Final")).sum() == 2
