"""
Career-long realised decisiveness (no xG) for Messi & Ronaldo, all competitions
and seasons, from the full goal logs (data/raw/*_goals.csv).

Two layers on top of raw decisiveness (the minute-neutral points swing of the
scoreline each goal produced, from its At_score):

  * LEAGUE-SCORING adjustment — a goal in a lower-scoring league is more decisive
    (a lead is safer when fewer goals are coming). Implemented by feeding the
    league's real average goals/game (data/raw/league_scoring.csv, from
    football-data) into the win-prob model as its scoring rate: lambda = avg/2.
    A goal in a 2.4 g/g league swings the result more than the same goal in a
    3.0 g/g league.
  * COMPETITION × STAGE weight — Champions League rises group→final, domestic
    leagues = 1.0, cups lower (reuses mri/decisive.py's scheme).

So value = decisiveness(margin, league_lambda) × competition_stage_weight.
Compared against a league-neutral baseline (fixed 1.35/team) to show how much the
league-scoring factor actually moves the numbers.
"""
from __future__ import annotations

import csv
import re

import pandas as pd

from . import winprob, decisive

# average goals/game for competitions without a per-season table (documented era
# typicals): CL high-scoring, domestic cups moderate, minor leagues lower.
_COMP_AVG = {
    "UEFA Champions League": 3.05, "UEFA Champions League Qualifying": 2.9,
    "Europa League": 2.95, "Saudi Pro League": 2.95, "FIFA Club World Cup": 2.9,
    "Copa del Rey": 2.9, "FA Cup": 2.7, "EFL Cup": 2.9, "Italy Cup": 2.9,
    "Supercopa": 2.7, "Supercoppa Italiana": 2.5, "UEFA Super Cup": 2.6,
    "Taca de Portugal Placard": 2.8, "Trophée des Champions": 2.6,
}
_DEFAULT_AVG = 2.75

# competition weight for comps outside decisive.COMP_STAGE_WEIGHT
_CAREER_COMP = {
    "Premier League": 1.0, "Serie A": 1.0, "Ligue 1": 1.0, "Liga Portugal": 1.0,
    "Saudi Pro League": 1.0, "Europa League": 1.2, "UEFA Champions League Qualifying": 0.6,
    "FA Cup": 0.7, "EFL Cup": 0.6, "Italy Cup": 0.7, "Taca de Portugal Placard": 0.6,
    "Supercoppa Italiana": 1.3, "Trophée des Champions": 1.2,
}


def _scoring() -> dict:
    d = {}
    with open("data/raw/league_scoring.csv", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            d[(r["competition"], r["season"])] = float(r["avg_goals_per_game"])
    return d


def league_avg(comp: str, season: str, scoring: dict) -> float:
    return scoring.get((comp, season), _COMP_AVG.get(comp, _DEFAULT_AVG))


def comp_weight(comp: str, matchday) -> float:
    if comp in decisive.COMP_STAGE_WEIGHT:
        return decisive.comp_stage_weight(comp, decisive._canon_stage(matchday))
    return _CAREER_COMP.get(comp, 1.0)


# the source Excel-mangled two season labels (verified by the goals' dates):
#   "11-Dec" = 2011/12 (Messi's 73-goal season), "Dec-13" = 2012/13
_SEASON_FIX = {"11-Dec": "11/12", "Dec-13": "12/13"}


def load(path: str) -> pd.DataFrame:
    df = pd.read_csv(path)
    df["Season"] = df["Season"].astype(str).replace(_SEASON_FIX)
    df = df[df["Season"].str.match(r"^\d{2}/\d{2}$")].copy()   # drop any remaining junk
    df["competition"] = df["Competition"].replace({"Champions League": "UEFA Champions League"})
    co = [decisive._club_opp(a, v) for a, v in zip(df["At_score"], df["Venue"])]
    df = df[[c is not None for c in co]].copy()
    co = [c for c in co if c is not None]
    df["pre_margin"] = [cs - 1 - os for cs, os in co]
    sc = _scoring()
    df["avg"] = [league_avg(c, s, sc) for c, s in zip(df["competition"], df["Season"])]
    df["dec_base"] = df["pre_margin"].map(winprob.points_value)                       # neutral 1.35/team
    df["dec_adj"] = [winprob.points_value(m, lambda_for=a / 2, lambda_against=a / 2)   # league-scaled
                     for m, a in zip(df["pre_margin"], df["avg"])]
    df["cw"] = [comp_weight(c, m) for c, m in zip(df["competition"], df["Matchday"])]
    df["weighted"] = df["dec_adj"] * df["cw"]
    return df


def summarize(df: pd.DataFrame) -> pd.DataFrame:
    g = (df.groupby("competition")
           .agg(goals=("dec_base", "size"), dec_base=("dec_base", "sum"),
                dec_adj=("dec_adj", "sum"), weighted=("weighted", "sum"))
           .round(1).sort_values("weighted", ascending=False))
    return g


def main():
    players = {"Messi": "data/raw/messi_goals.csv", "Ronaldo": "data/raw/ronaldo_goals.csv"}
    dfs = {n: load(p) for n, p in players.items()}
    print("CAREER REALISED DECISIVENESS (all competitions & seasons, no xG)\n")
    for name, df in dfs.items():
        print(f"== {name}:  {len(df)} career goals ==")
        print(df.pipe(summarize).to_string())
        print(f"   raw decisiveness (league-neutral) {df['dec_base'].sum():.1f}  |  "
              f"league-scoring adjusted {df['dec_adj'].sum():.1f}  |  "
              f"+ competition/stage weight {df['weighted'].sum():.1f}\n")

    print("LEAGUE-SCORING IMPACT — goals/game per league (they played) and how the")
    print("adjustment shifts each career total (low-scoring league -> goals worth more):\n")
    for name, df in dfs.items():
        delta = df["dec_adj"].sum() - df["dec_base"].sum()
        by = (df.groupby("competition")
                .apply(lambda x: pd.Series({"g/g": round(x["avg"].mean(), 2),
                                            "delta": round(x["dec_adj"].sum() - x["dec_base"].sum(), 1)}))
                .sort_values("delta"))
        movers = by[by["delta"].abs() >= 0.5]
        print(f"  {name}: net {delta:+.1f} vs neutral | "
              + ", ".join(f"{c} {r['g/g']}g/g({r['delta']:+.1f})" for c, r in movers.iterrows()))

    m, r = dfs["Messi"]["weighted"].sum(), dfs["Ronaldo"]["weighted"].sum()
    print(f"\nCAREER weighted decisiveness (all comps, league-scoring adjusted): "
          f"Messi {m:.1f}  vs  Ronaldo {r:.1f}")


if __name__ == "__main__":
    main()
