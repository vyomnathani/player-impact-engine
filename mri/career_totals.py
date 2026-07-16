"""Tier 2 — complete career production (goals + assists) from sourced season x
competition totals. No xG, no running scores; raw counts only. Neutral view.

Data lives in data/raw/career_totals_{messi,ronaldo}.csv with one row per
(season, competition, team):

    season,competition,scope,team,apps,goals,assists,source

`scope` is 'club' or 'country'; `team` is the club or national team; `source`
records where the row came from (for data/raw/PROVENANCE.md). This module only
loads and aggregates -- it never invents numbers.
"""
from __future__ import annotations

import pandas as pd

TOTALS = {"Messi": "data/raw/career_totals_messi.csv",
          "Ronaldo": "data/raw/career_totals_ronaldo.csv"}


def load_totals(path: str) -> pd.DataFrame:
    df = pd.read_csv(path)
    for c in ("apps", "goals", "assists"):
        df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0).astype(int)
    return df


def career_summary(df: pd.DataFrame) -> dict:
    club = df[df["scope"] == "club"]
    ctry = df[df["scope"] == "country"]
    g, a = int(df["goals"].sum()), int(df["assists"].sum())
    return {
        "goals": g, "assists": a, "ga": g + a,
        "club_goals": int(club["goals"].sum()), "country_goals": int(ctry["goals"].sum()),
        "club_assists": int(club["assists"].sum()), "country_assists": int(ctry["assists"].sum()),
        "apps": int(df["apps"].sum()),
    }


def by_competition(df: pd.DataFrame) -> pd.DataFrame:
    return (df.groupby("competition", as_index=False)[["apps", "goals", "assists"]].sum()
              .sort_values("goals", ascending=False))


def by_team(df: pd.DataFrame) -> pd.DataFrame:
    return (df.groupby(["team", "scope"], as_index=False)[["apps", "goals", "assists"]].sum()
              .sort_values("goals", ascending=False))


def main(argv=None):
    for name, path in TOTALS.items():
        try:
            df = load_totals(path)
        except FileNotFoundError:
            print(f"{name}: totals not present")
            continue
        s = career_summary(df)
        print(f"== {name}: {s['goals']} goals, {s['assists']} assists "
              f"(club {s['club_goals']}G/{s['club_assists']}A, "
              f"country {s['country_goals']}G/{s['country_assists']}A) ==")
        print(by_competition(df).to_string(index=False))
        print()


if __name__ == "__main__":
    main()
