"""
Champions League knockout results (both legs of every tie) for the CL trophy
counterfactual: remove a player's goals from his club's tie and see if they still
advance / win the trophy.

Two public sources, two formats:
  * 2014-15, 2015-16: footballcsv/europe-champions-league  (CSV: Round, Team 1, FT, ...)
  * 2016-17, 2017-18: openfootball/champions-league         (txt: "A (ESP) v B (ITA)  3-1 (1-1)")

Both are parsed to per-leg, club-perspective records, then grouped into ties.
"""
from __future__ import annotations

import re

KO_STAGES = ("Round of 16", "Quarterfinals", "Semifinals", "Final")
_STAGE_TXT = {"Round of 16": "Round of 16", "Quarterfinals": "Quarterfinals",
              "Quarter-finals": "Quarterfinals", "Semifinals": "Semifinals",
              "Semi-finals": "Semifinals", "Final": "Final"}


def clean_team(name: str) -> str:
    t = re.sub(r"\s*›.*$", "", str(name))            # footballcsv "Team › ESP (1)"
    t = re.sub(r"\s*\([A-Z]{3}\)\s*", "", t)         # openfootball "Team (ESP)"
    return t.strip()


def team_key(name: str) -> str:
    """Canonical key so the three sources' names match."""
    t = clean_team(name).lower()
    t = (t.replace("ü", "u").replace("ö", "o").replace("é", "e").replace("í", "i")
          .replace("á", "a").replace("ã", "a").replace("ñ", "n").replace("ç", "c"))
    t = t.replace("bor.", "borussia").replace("m.gladbach", "monchengladbach")
    for tok in ("fc ", " fc", "cf ", " cf", "as ", "ssc ", "vfl ", "afc ", " 1893", " cp"):
        t = t.replace(tok, " ")
    t = re.sub(r"\s+", " ", t).strip()
    aliases = {
        "bayern munich": "bayern", "bayern munchen": "bayern",
        "borussia monchengladbach": "gladbach", "monchengladbach": "gladbach",
        "paris saint-germain": "psg", "paris saint germain": "psg",
        "atletico de madrid": "atletico madrid", "manchester city": "man city",
        "real madrid": "real madrid", "barcelona": "barcelona", "juventus": "juventus",
        "napoli": "napoli", "ssc napoli": "napoli", "schalke 04": "schalke",
        "bayer 04 leverkusen": "leverkusen", "bayer leverkusen": "leverkusen",
    }
    return aliases.get(t, t)


def _parse_score(s):
    m = re.match(r"\s*(\d+)\s*[-:]\s*(\d+)", str(s))
    return (int(m.group(1)), int(m.group(2))) if m else None


def parse_footballcsv(path: str, season: str) -> list[dict]:
    import pandas as pd
    df = pd.read_csv(path)
    out = []
    for _, r in df.iterrows():
        base = re.sub(r"\s*\|.*$", "", str(r["Round"])).strip()
        stage = _STAGE_TXT.get(base)
        if not stage:
            continue
        ft = _parse_score(r["FT"])
        et = _parse_score(r["ET"]) if "ET" in df.columns else None
        if ft is None:
            continue
        hs, as_ = (et if et else ft)
        out.append({"season": season, "stage": stage, "home": clean_team(r["Team 1"]),
                    "away": clean_team(r["Team 2"]), "hs": hs, "as": as_,
                    "pens": "pen" in str(r.get("P", "")).lower()})
    return out


def parse_openfootball(path: str, season: str) -> list[dict]:
    out, stage = [], None
    line_re = re.compile(r"^(.*?\([A-Z]{3}\))\s+v\s+(.*?\([A-Z]{3}\))\s+(\d+-\d+)(.*)$")
    for raw in open(path, encoding="utf-8"):
        line = raw.strip()
        head = re.sub(r"^[^A-Za-z]*", "", line)
        if head in _STAGE_TXT:
            stage = _STAGE_TXT[head]
            continue
        if stage is None:
            continue
        line = re.sub(r"^\d{1,2}:\d{2}\s+", "", line)   # drop leading kickoff time
        m = line_re.search(line)
        if not m:
            continue
        ft = _parse_score(m.group(3))
        tail = m.group(4)
        aet = _parse_score(re.search(r"a\.e\.t\.\s*\((\d+-\d+)", tail).group(1)) if "a.e.t." in tail else None
        hs, as_ = ft   # openfootball FT already includes extra time when a.e.t.
        out.append({"season": season, "stage": stage, "home": clean_team(m.group(1)),
                    "away": clean_team(m.group(2)), "hs": hs, "as": as_,
                    "pens": "pen" in tail.lower() or "p)" in tail.lower()})
    return out


def club_ties(matches: list[dict], club_key: str) -> list[dict]:
    """Group a club's knockout legs into ties (club perspective)."""
    legs = {}
    for m in matches:
        hk, ak = team_key(m["home"]), team_key(m["away"])
        if club_key not in (hk, ak):
            continue
        opp = ak if hk == club_key else hk
        home = hk == club_key
        gf, ga = (m["hs"], m["as"]) if home else (m["as"], m["hs"])
        legs.setdefault((m["season"], m["stage"], opp), []).append(
            {"venue": "H" if home else "A", "gf": gf, "ga": ga, "pens": m["pens"]})
    ties = []
    for (season, stage, opp), ls in legs.items():
        ties.append({"season": season, "stage": stage, "opponent": opp, "legs": ls,
                     "agg_gf": sum(l["gf"] for l in ls), "agg_ga": sum(l["ga"] for l in ls),
                     "pens": any(l["pens"] for l in ls)})
    order = {"Round of 16": 0, "Quarterfinals": 1, "Semifinals": 2, "Final": 3}
    return sorted(ties, key=lambda t: order[t["stage"]])


# ----------------------------------------------------------- counterfactual
def tie_result(gf_legs: list[int], ga_legs: list[int], venues: list[str]) -> str:
    """ADV / OUT / PENS, with the pre-2021 away-goals rule on level aggregates."""
    if sum(gf_legs) != sum(ga_legs):
        return "ADV" if sum(gf_legs) > sum(ga_legs) else "OUT"
    if len(venues) > 1:                      # two legs -> away-goals tiebreak
        club_away = sum(g for g, v in zip(gf_legs, venues) if v == "A")
        opp_away = sum(g for g, v in zip(ga_legs, venues) if v == "H")
        if club_away != opp_away:
            return "ADV" if club_away > opp_away else "OUT"
    return "PENS"                            # level -> extra time / penalties (coin-flip)


_STAGE_FROM_LOG = {"last 16": "Round of 16", "round of 16": "Round of 16",
                   "quarter-finals": "Quarterfinals", "semi-finals": "Semifinals",
                   "final": "Final"}


def player_tie_goals(goal_df, season: str, stage: str, opp_key: str) -> dict:
    """His goals in a tie, split by leg venue {'H':n,'A':m}, from the goal log."""
    g = goal_df[(goal_df["Season"] == season)
                & (goal_df["competition"] == "UEFA Champions League")]
    g = g[g["Matchday"].map(lambda m: _STAGE_FROM_LOG.get(str(m).strip().lower()) == stage)]
    g = g[g["Opponent"].map(lambda o: team_key(o) == opp_key)]
    return g.groupby("Venue").size().to_dict() if len(g) else {}


def counterfactual_tie(tie: dict, his_by_venue: dict) -> tuple[str, str]:
    """(actual result, result with his goals removed)."""
    gf = [l["gf"] for l in tie["legs"]]
    ga = [l["ga"] for l in tie["legs"]]
    v = [l["venue"] for l in tie["legs"]]
    gf_cf = [max(0, g - his_by_venue.get(vv, 0)) for g, vv in zip(gf, v)]
    return tie_result(gf, ga, v), tie_result(gf_cf, ga, v)


# ----------------------------------------------------------------- runner
_SEASONS = ["14/15", "15/16", "16/17", "17/18"]
_TITLES = {("barcelona", "14/15"), ("real madrid", "15/16"),
           ("real madrid", "16/17"), ("real madrid", "17/18")}   # actual CL winners


def load_matches() -> list[dict]:
    return (parse_footballcsv("data/raw/cl_2014-15.csv", "14/15")
            + parse_footballcsv("data/raw/cl_2015-16.csv", "15/16")
            + parse_openfootball("data/raw/cl_2016-17.txt", "16/17")
            + parse_openfootball("data/raw/cl_2017-18.txt", "17/18"))


# ----------------------------------------------------- group stage counterfactual
def parse_groups_footballcsv(path: str, season: str) -> list[dict]:
    import pandas as pd
    df = pd.read_csv(path)
    out = []
    for _, r in df[df["Stage"] == "Group"].iterrows():
        ft = _parse_score(r["FT"])
        if ft:
            out.append({"season": season, "group": str(r["Group"]), "home": clean_team(r["Team 1"]),
                        "away": clean_team(r["Team 2"]), "hs": ft[0], "as": ft[1]})
    return out


def parse_groups_openfootball(path: str, season: str) -> list[dict]:
    out, group = [], None
    line_re = re.compile(r"^(.*?\([A-Z]{3}\))\s+v\s+(.*?\([A-Z]{3}\))\s+(\d+-\d+)")
    for raw in open(path, encoding="utf-8"):
        line = raw.strip()
        gm = re.match(r"^[^A-Za-z]*Group ([A-H])\s*$", line)
        if gm:
            group = gm.group(1)
            continue
        if re.sub(r"^[^A-Za-z]*", "", line) in _STAGE_TXT:    # entered knockouts
            group = None
            continue
        if group is None:
            continue
        m = line_re.search(re.sub(r"^\d{1,2}:\d{2}\s+", "", line))
        if m:
            ft = _parse_score(m.group(3))
            out.append({"season": season, "group": group, "home": clean_team(m.group(1)),
                        "away": clean_team(m.group(2)), "hs": ft[0], "as": ft[1]})
    return out


def load_groups() -> list[dict]:
    return (parse_groups_footballcsv("data/raw/cl_2014-15.csv", "14/15")
            + parse_groups_footballcsv("data/raw/cl_2015-16.csv", "15/16")
            + parse_groups_openfootball("data/raw/cl_2016-17.txt", "16/17")
            + parse_groups_openfootball("data/raw/cl_2017-18.txt", "17/18"))


def group_finish(groups: list[dict], season: str, club_key: str, his_by_opp_venue: dict) -> tuple[int, int]:
    """(actual group position, position with his goals removed). Ranked by points
    then goal difference (UEFA uses head-to-head first; this is a close proxy)."""
    gm = [m for m in groups if m["season"] == season
          and club_key in (team_key(m["home"]), team_key(m["away"]))]
    grp = gm[0]["group"] if gm else None
    matches = [m for m in groups if m["season"] == season and m["group"] == grp]

    def table(adjust):
        pts, gd = {}, {}
        for m in matches:
            hk, ak = team_key(m["home"]), team_key(m["away"])
            hs, as_ = m["hs"], m["as"]
            if adjust and club_key in (hk, ak):
                if hk == club_key:
                    hs = max(0, hs - his_by_opp_venue.get((ak, "H"), 0))
                else:
                    as_ = max(0, as_ - his_by_opp_venue.get((hk, "A"), 0))
            for t in (hk, ak):
                pts.setdefault(t, 0); gd.setdefault(t, 0)
            gd[hk] += hs - as_; gd[ak] += as_ - hs
            if hs > as_:
                pts[hk] += 3
            elif hs < as_:
                pts[ak] += 3
            else:
                pts[hk] += 1; pts[ak] += 1
        return sorted(pts, key=lambda t: (-pts[t], -gd[t]))

    def pos(order):
        return order.index(club_key) + 1
    return pos(table(False)), pos(table(True))


def player_group_goals(goal_df, season: str) -> dict:
    """His group-stage goals keyed by (opponent_key, venue)."""
    g = goal_df[(goal_df["Season"] == season) & (goal_df["competition"] == "UEFA Champions League")
                & (goal_df["Matchday"].astype(str).str.strip().str.lower() == "group stage")]
    out = {}
    for _, r in g.iterrows():
        out[(team_key(r["Opponent"]), r["Venue"])] = out.get((team_key(r["Opponent"]), r["Venue"]), 0) + 1
    return out


def main():
    import pandas as pd
    from . import decisive
    matches = load_matches()
    players = {"Messi": ("data/raw/messi_goals.csv", "barcelona"),
               "Ronaldo": ("data/raw/ronaldo_goals.csv", "real madrid")}
    print("CHAMPIONS LEAGUE TROPHY COUNTERFACTUAL — remove his goals, re-run every knockout tie")
    print("(aggregate -> away-goals rule pre-2021 -> penalties)\n")
    for name, (csv, club_key) in players.items():
        gdf = decisive.normalize_goals(pd.read_csv(csv))
        by_season = {}
        for t in club_ties(matches, club_key):
            by_season.setdefault(t["season"], []).append(t)
        for season in _SEASONS:
            ss = by_season.get(season)
            if not ss:
                continue
            won = (club_key, season) in _TITLES
            print(f"== {name} {season}{'  (WON the CL)' if won else ''} ==")
            cf_exit = None
            for t in ss:
                hg = player_tie_goals(gdf, season, t["stage"], t["opponent"])
                actual, cf = counterfactual_tie(t, hg)
                his = sum(hg.values())
                flag = ""
                if actual == "ADV" and cf != "ADV" and cf_exit is None:
                    cf_exit = (t["stage"], cf)
                    flag = "   <-- WITHOUT HIM: " + ("ELIMINATED" if cf == "OUT" else "to penalties (50/50)")
                print(f"  {t['stage']:<13} vs {t['opponent']:<15} agg {t['agg_gf']}-{t['agg_ga']} {actual}"
                      f"  | his {his} -> {t['agg_gf']-his}-{t['agg_ga']} {cf}{flag}")
            if won:
                if cf_exit is None:
                    print("  => would STILL have won without his goals")
                else:
                    print(f"  => WITHOUT his goals: out in the {cf_exit[0]} — NO CL title"
                          if cf_exit[1] == "OUT" else
                          f"  => WITHOUT his goals: {cf_exit[0]} would go to penalties — title in doubt")
            print()


if __name__ == "__main__":
    main()
