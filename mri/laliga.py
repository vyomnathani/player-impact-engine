"""
Offline La Liga engine — every match & player, 2014/15–2017/18, with NO Understat
API calls. Reads the committed shot dataset (douglasbc/scraping-understat-dataset,
Understat schema) under data/raw/laliga_shots/, so the whole league analysis —
goals, assists, realised league-points added, and the trophy counterfactual —
works for ANY La Liga player fully offline. The league table is derived from the
match results in the dataset itself.
"""
from __future__ import annotations

import functools
import glob
import re
import unicodedata

import pandas as pd

from . import schema

_DIR = "data/raw/laliga_shots"
_LABEL = {"2014": "14/15", "2015": "15/16", "2016": "16/17", "2017": "17/18"}


def _fold(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", str(s).lower())
                   if not unicodedata.combining(c))


def _int_str(x):
    try:
        return str(int(float(x)))
    except (TypeError, ValueError):
        return x


@functools.lru_cache(maxsize=1)
def shots() -> pd.DataFrame:
    files = sorted(glob.glob(f"{_DIR}/shots_*.csv"))
    if not files:
        raise FileNotFoundError(f"no La Liga shot data in {_DIR}/ (expected shots_*.csv)")
    sh = pd.concat([schema.normalize_shots(pd.read_csv(f).to_dict("records")) for f in files],
                   ignore_index=True)
    sh["season"] = sh["season"].map(_int_str)        # "2015.0" -> "2015"
    sh["player_id"] = sh["player_id"].map(_int_str)   # "2097.0" -> "2097"
    return sh


def resolve(query: str) -> tuple[str, str]:
    """(player_id, canonical name) from the dataset — whole-word matches beat
    substrings, ties broken by shot volume (so 'bale' -> Gareth Bale)."""
    q = _fold(query)
    counts = shots().dropna(subset=["player", "player_id"]).groupby(["player_id", "player"]).size()
    cands = {}
    for (pid, name), cnt in counts.items():
        folded = _fold(name)
        words = re.split(r"[\s\-.]+", folded)
        tier = 0 if q == folded else (1 if q in words else (2 if q in folded else None))
        if tier is None:
            continue
        if pid in cands:
            cands[pid] = (name, min(cands[pid][1], tier), cands[pid][2] + cnt)
        else:
            cands[pid] = (name, tier, int(cnt))
    if not cands:
        raise LookupError(f"{query!r} not found in La Liga 2014/15–2017/18.")
    pid = min(cands, key=lambda k: (cands[k][1], -cands[k][2]))
    return pid, cands[pid][0]


def league_table(season: str) -> tuple[dict, dict]:
    """{team: points}, {team: goal difference} for a season, from match results."""
    s = shots()[shots()["season"] == season].drop_duplicates("match_id")
    pts, gd = {}, {}
    for _, r in s.iterrows():
        h, a, hg, ag = r["home_team"], r["away_team"], int(r["home_goals"]), int(r["away_goals"])
        for t in (h, a):
            pts.setdefault(t, 0)
            gd.setdefault(t, 0)
        gd[h] += hg - ag
        gd[a] += ag - hg
        if hg > ag:
            pts[h] += 3
        elif hg < ag:
            pts[a] += 3
        else:
            pts[h] += 1
            pts[a] += 1
    return pts, gd


def _pos(pts: dict, gd: dict, team: str) -> int:
    order = sorted(pts, key=lambda t: (-pts[t], -gd[t]))
    return order.index(team) + 1


def _match_points(gf: int, ga: int) -> int:
    return 3 if gf > ga else (1 if gf == ga else 0)


def report(query: str, replacement_q: float | None = None) -> dict:
    """La Liga 2014/15-2017/18 report for one player.

    `added` / `cf_*` remove the player's goals and assists and give the team
    nothing in their place. `*_vs_replacement` instead credit a replacement-level
    player (see mri/replacement.py) over the player's minutes; replacement_q sets
    the replacement level (default replacement.REPLACEMENT_Q, 0 = no replacement).
    """
    from . import replacement as rp
    q = rp.REPLACEMENT_Q if replacement_q is None else replacement_q
    pid, name = resolve(query)
    sh = shots()
    his_all = sh[sh["player_id"] == pid]
    rep = {"name": name, "pid": pid,
           "goals": int(his_all["is_goal"].sum()),
           "assists": int((sh["is_goal"] & (sh["player_assisted"] == name)).sum()),
           "points_added": 0, "points_added_vs_replacement": 0.0,
           "replacement": {"quantile": q, "min_minutes": rp.MIN_MINUTES}, "seasons": {}}
    for season, label in _LABEL.items():
        ss = sh[sh["season"] == season]
        hs = ss[ss["player_id"] == pid]
        if hs.empty:
            continue
        side = hs["team_side"]
        team_series = hs["home_team"].where(side == "h", hs["away_team"])
        team = team_series.mode().iloc[0]
        pts, gd = league_table(season)
        if team not in pts:
            continue
        his_g = ss[(ss["player_id"] == pid) & ss["is_goal"]].groupby("match_id").size()
        his_a = ss[ss["is_goal"] & (ss["player_assisted"] == name)].groupby("match_id").size()
        team_matches = [m for _, m in ss.drop_duplicates("match_id").iterrows()
                        if team in (m["home_team"], m["away_team"])]
        row = rp.season_row(pid, season)
        group = rp.position_group(row["position"]) if row else None
        minutes = row["minutes"] if row else 0
        rate = rp.replacement_rate(season, group, q) if group else 0.0
        repl_ga = rate * minutes / 90
        lam = repl_ga / len(team_matches) if team_matches else 0.0
        added, added_vr = 0, 0.0
        for m in team_matches:
            home = m["home_team"] == team
            gf, ga = (m["home_goals"], m["away_goals"]) if home else (m["away_goals"], m["home_goals"])
            gf, ga = int(gf), int(ga)
            contrib = int(his_g.get(m["match_id"], 0)) + int(his_a.get(m["match_id"], 0))
            actual = _match_points(gf, ga)
            added += actual - _match_points(max(0, gf - contrib), ga)
            added_vr += actual - rp.expected_points(max(0, gf - contrib), ga, lam)
        actual_pos = _pos(pts, gd, team)
        cf_pts = dict(pts)
        cf_pts[team] = pts[team] - added
        cf_pos = _pos(cf_pts, gd, team)
        vr_pts = dict(pts)
        vr_pts[team] = pts[team] - added_vr
        vr_pos = _pos(vr_pts, gd, team)
        rep["points_added"] += added
        rep["points_added_vs_replacement"] += added_vr
        rep["seasons"][label] = {"team": team, "added": added,
                                 "actual_position": actual_pos, "actual_points": pts[team],
                                 "cf_position": cf_pos, "cf_points": pts[team] - added,
                                 "minutes": minutes, "position_group": group,
                                 "replacement_ga_per90": round(rate, 3),
                                 "replacement_ga": round(repl_ga, 1),
                                 "added_vs_replacement": round(added_vr, 1),
                                 "cf_position_vs_replacement": vr_pos,
                                 "cf_points_vs_replacement": round(pts[team] - added_vr, 1)}
    rep["points_added_vs_replacement"] = round(rep["points_added_vs_replacement"], 1)
    return rep
