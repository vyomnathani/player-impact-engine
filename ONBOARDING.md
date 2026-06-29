# Onboarding — Messi vs Ronaldo impact model

Handoff for anyone picking this up. Pairs with `README.md` (which is the
user-facing writeup); this file is the "how to continue the work" view.

## What it is

A **no-xG, realised-decisiveness + trophy-impact** comparison of Messi and Ronaldo.
It started as a shot-level study and grew into: how decisive were their actual
goals & assists to results and trophies, weighted by competition / stage /
opponent, plus counterfactuals that re-run La Liga and the Champions League
*without* them. Covers the 2014/15–2017/18 deep dive **and** full careers
(2002–2023).

## Current state

- **Git:** initialised at repo root, branch `main`, one clean commit, **not pushed**
  (no remote yet). Working tree clean. To publish: `git remote add origin <url> && git push -u origin main`.
- **Tests:** `python selftest.py` (103 checks, dependency-free) + `pytest -q` (130) — all green, all offline.
- **Offline:** the La Liga comparison works for **any** player with no network
  (committed shot dataset). Messi/Ronaldo all-competition + career analyses are
  offline too (committed goal logs, CL results, standings). Only `mri.run` /
  `mri.decisive` still hit live Understat (cached; retry + clean error on failure).

## Run it

```bash
pip install -r requirements.txt
python -m mri.compare "messi" "ronaldo"   # any two La Liga players, offline
python -m mri.compare "griezmann" "bale"
python -m mri.career                      # full-career decisiveness + league-scoring
python -m mri.decisive                    # 2014-18 weighted swing + La Liga trophy counterfactual
python -m mri.cl_results                  # Champions League knockout trophy counterfactual
python -m mri.run                         # original shot study (LIVE Understat)
python selftest.py && pytest -q
```

## Modules (mri/)

- `compare.py` — head-to-head CLI (orchestrator).
- `laliga.py` — **offline** La Liga engine (any player) from committed shots; derives the league table too.
- `career.py` — entire-career decisiveness (all comps) + league-scoring adjustment.
- `decisive.py` — realised decisiveness, competition/stage/opponent weights, La Liga trophy counterfactual, penalties, teammate-adjusted split.
- `cl_results.py` — Champions League results parsing (footballcsv + openfootball) + knockout/group trophy counterfactual.
- `opponent_strength.py`, `points_added.py`, `winprob.py`, `leverage.py`, `wowy.py` — analytical core (pure, tested).
- `metrics.py` / `creation.py` / `baseline.py` — original shot study. `schema.py` / `ingest.py` — Understat normalise + cache/retry.

## Data (`data/raw/`, committed; `data/cache/` gitignored)

- `laliga_shots/` — full La Liga shots 2014–18, every match & player (Understat schema, douglasbc).
- `messi_goals.csv` / `ronaldo_goals.csv` — full-career per-goal logs (azminewasi).
- `cl_2014-15.csv`, `cl_2015-16.csv` (footballcsv) + `cl_2016-17.txt`, `cl_2017-18.txt` (openfootball) — CL results.
- `league_standings.csv` — big-5 final tables (opponent weighting).
- `league_scoring.csv` — real goals/game per league-season (football-data; career league-scoring adjustment).

## Headline results

- 2014–18 La Liga, teammate/opponent-controlled: **Messi ~1.6×**.
- 2014–18 all-comps weighted swing: **Ronaldo 144.7 vs Messi 131.0** (gap = Champions League).
- Trophy scorecard: La Liga titles their G+A swung — **Messi 3, Ronaldo 1**; CL titles their goals decided — **Ronaldo 3, Messi 0**.
- **Careers** (all comps, league-scoring adjusted): weighted decisiveness **Ronaldo 403.8 vs Messi 377.8**.
- One line: *Messi owned La Liga; Ronaldo owned Europe* — which is why league metrics favour Messi while the era's Ballon d'Ors went to Ronaldo.

## Gotchas (read before extending)

1. **Understat throttles/blocks this IP** — the `player.get_shot_data()` and team endpoints reset (ConnectionReset 54). Don't build on live Understat for `compare`; it's offline by design. New live fetches go through `ingest._cached` (`_retry` + `FetchError`).
2. **Excel-mangled seasons in the goal logs**: `"11-Dec"` = 2011/12 (Messi's 73-goal year), `"Dec-13"` = 2012/13. `career.py:_SEASON_FIX` remaps them — replicate for any new goal-log parsing or you'll silently drop prime seasons.
3. **La Liga shots dataset** stores `season`/`player_id` as floats (`"2015.0"`, `"2097.0"`); `laliga._int_str` normalises.
4. **Name resolution**: whole-word beats substring, ties by minutes/shots (`"bale"` → Gareth Bale, not "Balenziaga"). Regression-tested.
5. **All weights are explicit & tunable**: `decisive.COMP_STAGE_WEIGHT`, `LEAGUE_COEF`, position bands; `career._COMP_AVG`. The verdict's *direction* is robust; magnitude moves with weights.

## Pending / next steps

- **Copa del Rey (and other cup) round-by-round trophy counterfactual** — needs a cup *results* dataset (only La Liga + CL results ingested). Barça won the Copa 2015–18; that "finish without him" isn't computed. Same parser-and-counterfactual approach as `cl_results.py`.
- **Goal-level CL/cup assists** — currently season counts only (in the score, not the CL counterfactual). No free per-tie assist source found; would slightly strengthen Messi in Europe.
- **Generalise `career`/all-comps to arbitrary players** — currently bundled goal logs are Messi/Ronaldo only.
