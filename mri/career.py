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


# Clubs excluded from the analysis entirely (per user directive): the late-career
# low-competition spells. Messi's goal log has no Inter Miami rows; Ronaldo's has
# a partial Al-Nassr 22/23 that is dropped here.
EXCLUDE_CLUBS = {"Inter Miami CF", "Al-Nassr FC", "Al-Nassr"}


def load(path: str) -> pd.DataFrame:
    df = pd.read_csv(path)
    if "Club" in df.columns:
        df = df[~df["Club"].isin(EXCLUDE_CLUBS)].copy()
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
    types = df["Type"] if "Type" in df.columns else pd.Series([""] * len(df), index=df.index)
    df["type_mult"] = [decisive.goal_type_multiplier(t) for t in types]   # penalty discount
    df["weighted"] = df["dec_adj"] * df["cw"] * df["type_mult"]
    return df


def load_intl(path: str) -> pd.DataFrame:
    """Per-international-goal log. `At_score` is the running score AFTER the goal,
    player's national team first (as Wikipedia's player-centric goal lists record
    it), so the pre-goal margin is player_score - 1 - opponent_score. Weighted by
    the international competition x stage table and the goal-type (penalty) discount.
    """
    df = pd.read_csv(path)
    parsed = [decisive._parse_score(s) for s in df["At_score"]]     # (player, opponent)
    keep = [p is not None for p in parsed]
    df = df[keep].copy()
    parsed = [p for p in parsed if p is not None]
    df["pre_margin"] = [ps - 1 - os for ps, os in parsed]           # his goal added 1 to his team
    df["dec_adj"] = df["pre_margin"].map(winprob.points_value)
    df["cw"] = [decisive.intl_comp_stage_weight(c, s)
                for c, s in zip(df["Competition"], df["Stage"])]
    # a goal is a penalty if the Type says so OR the explicit `penalty` flag is set
    # (the flag is the source of truth; today it's all 0, but honour it if enriched).
    types = df["Type"] if "Type" in df.columns else pd.Series([""] * len(df), index=df.index)
    pens = (pd.to_numeric(df["penalty"], errors="coerce").fillna(0).astype(int)
            if "penalty" in df.columns else pd.Series([0] * len(df), index=df.index))
    disc = 1.0 - decisive.PENALTY_P_CONV
    df["type_mult"] = [disc if (decisive.is_penalty(t) or p == 1) else 1.0
                       for t, p in zip(types, pens)]
    df["weighted"] = df["dec_adj"] * df["cw"] * df["type_mult"]
    return df


def career_decisiveness(club_df: pd.DataFrame, intl_df: pd.DataFrame,
                        club_assists: int = 0, country_assists: int = 0,
                        assist_weight: float = decisive.ASSIST_WEIGHT) -> dict:
    """Combined career decisiveness = goals + assists, with assists weighted BELOW
    goals (a goal is the superior stat). Each assist is valued at ``assist_weight``
    times the average decisiveness of a goal in the same scope (club vs country),
    so an assist never outweighs a goal. Club and country are reported separately
    (different populations) and summed into one combined score.

    ``assist_weight`` defaults to 0.75 (the project's standard: an assist is worth
    three-quarters of the goal it creates)."""
    club_g = float(club_df["weighted"].sum())
    country_g = float(intl_df["weighted"].sum())
    club_avg = club_g / len(club_df) if len(club_df) else 0.0
    country_avg = country_g / len(intl_df) if len(intl_df) else 0.0
    club_a = club_assists * club_avg * assist_weight
    country_a = country_assists * country_avg * assist_weight
    goals = club_g + country_g
    assists = club_a + country_a
    return {
        "club": round(club_g, 1), "country": round(country_g, 1),      # goal decisiveness (legacy keys)
        "club_goals": round(club_g, 1), "country_goals": round(country_g, 1),
        "club_assists": round(club_a, 1), "country_assists": round(country_a, 1),
        "goals": round(goals, 1), "assists": round(assists, 1),
        "assist_weight": assist_weight,
        "combined": round(goals + assists, 1),
        "sensitivity": {"low": round(club_g + 0.5 * country_g, 1),      # intl-goal-weight sensitivity
                        "mid": round(club_g + 1.0 * country_g, 1),
                        "high": round(club_g + 1.5 * country_g, 1)},
    }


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
    print(f"\nCLUB career weighted decisiveness (all club comps, league-scoring "
          f"adjusted, penalties discounted): Messi {m:.1f}  vs  Ronaldo {r:.1f}")

    intl_paths = {"Messi": "data/raw/intl_goals_messi.csv",
                  "Ronaldo": "data/raw/intl_goals_ronaldo.csv"}
    intl = {}
    for name, p in intl_paths.items():
        try:
            intl[name] = load_intl(p)
        except FileNotFoundError:
            intl[name] = None
    if all(v is not None for v in intl.values()):
        from . import career_totals
        assists = {}
        for name in dfs:
            try:
                s = career_totals.career_summary(
                    career_totals.load_totals(f"data/raw/career_totals_{name.lower()}.csv"))
                assists[name] = (s["club_assists"], s["country_assists"])
            except FileNotFoundError:
                assists[name] = (0, 0)
        print(f"\nCOMBINED CAREER DECISIVENESS — goals + assists "
              f"(assist = {decisive.ASSIST_WEIGHT}x a goal; goals superior):\n")
        print(f"  {'':<8}{'goals':>8}{'assists':>9}{'COMBINED':>10}")
        for name in dfs:
            ca, qa = assists[name]
            cd = career_decisiveness(dfs[name], intl[name], club_assists=ca, country_assists=qa)
            print(f"  {name:<8}{cd['goals']:>8}{cd['assists']:>9}{cd['combined']:>10}"
                  f"    (club {cd['club_goals']}+{cd['club_assists']}A, "
                  f"country {cd['country_goals']}+{cd['country_assists']}A)")


if __name__ == "__main__":
    main()
