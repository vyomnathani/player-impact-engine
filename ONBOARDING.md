# Onboarding: Player Impact Engine

Notes for whoever works on this next. `README.md` is the public write-up; this file covers how
the repo is put together and what to watch out for.

## State

- Branch `main`. The complete-career work (goals and assists, international rounds and
  penalties, real-scoreline assist valuation, plots) is merged.
- Tests: `pytest -q` (144 tests), offline.
- CI: `.github/workflows/tests.yml` runs them on Python 3.12 and 3.13, then checks that
  `exports/site_data.json` is current and that `mri.compare` runs.
- Dependencies are pinned in `requirements.txt`. pandas 3.x needs Python 3.11 or newer.
- Code is MIT licensed. Data keeps its source terms (README, "Data and attribution").

## Run it

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pytest -q
python -m mri.compare "messi" "ronaldo"     # any two La Liga players, offline
python -m mri.career                        # career decisiveness with 95% CI
python -m mri.career_totals
python -m mri.cl_results
python -m mri.sensitivity                   # results under alternative weights / replacement levels
python scripts/export_site_data.py          # regenerate exports/site_data.json
```

## Modules (`mri/`)

- `compare.py`: head-to-head CLI. La Liga section for any player; career totals, all-competition
  swing and Champions League counterfactual for Messi and Ronaldo.
- `laliga.py`: offline La Liga engine built on `data/raw/laliga_shots/`. Derives the league
  table from match results.
- `career.py`: career decisiveness (club and international goals, assists, bootstrap CI).
- `career_totals.py`: sourced career totals by competition and team.
- `decisive.py`: weights (competition/stage, opponent band, league coefficient, penalty
  discount, assist weight 0.75) and the 2014–18 swing. Its `main()` fetches live Understat.
- `cl_results.py`: Champions League results parsing and knockout/group counterfactuals.
- `plots.py`: the charts in `reports/`.
- `replacement.py`: replacement-level baseline (quantile of goals + assists per 90 among La Liga
  regulars by position group), Poisson expected points, knockout-tie advance probability.
  Default level `REPLACEMENT_Q = 0.25`.
- `sensitivity.py`: re-runs the headline numbers with one weighting choice changed at a time,
  and at several replacement levels. Overrides are temporary and always restored.
- `winprob.py`, `leverage.py`: analytical core (scoreline value, goal-event replay), pure
  functions, tested.
- `schema.py`, `ingest.py`: Understat normalisation, and the only network code (cache + retry).

## Scripts

- `scripts/export_site_data.py`: writes `exports/site_data.json` for the portfolio site. The
  La Liga roster is the `LALIGA_ROSTER` list at the top. Schema in the README. Use `--check`
  to test whether the committed file is current.
- `scripts/build_league_standings.py`: rebuilds `data/raw/league_standings.csv` from CC0 match
  results. Needs network. `--check` compares without writing.
- `scripts/build_laliga_player_seasons.py`: writes `data/raw/laliga_player_seasons.csv`
  (minutes per player-season) from the local Understat cache in `data/cache/`.

## Data (`data/raw/`, committed; `data/cache/` is gitignored)

- `laliga_shots/`: La Liga shots 2014–18, every match and player (Understat, via douglasbc).
- `laliga_player_seasons.csv`: La Liga minutes, goals, assists per player-season 2014–18
  (Understat league tables); feeds the replacement baseline.
- `messi_goals.csv`, `ronaldo_goals.csv`: per-goal club logs (azminewasi).
- `intl_goals_*.csv`, `career_totals_*.csv`, `assist_scorelines_*.csv`: see `PROVENANCE.md`.
- `cl_*`: Champions League results (footballcsv, openfootball).
- `league_standings.csv`, `league_scoring.csv`: CC0 football-data mirror.
- `understat_leagues/` (gitignored, local only): extra Understat seasons used once to build
  `assist_scorelines_*.csv`.

## Current headline numbers

Printed by the commands above; `exports/site_data.json` has all of them.

- Career (elite clubs + country, to July 2026): goals Messi 829, Ronaldo 847; assists 369, 267.
- Career decisiveness: goals Messi 391.8, Ronaldo 410.0; combined 525.0 (CI 515.4–534.3) vs
  514.6 (CI 502.3–526.5). The intervals overlap.
- 2014/15–2017/18 all-competition weighted swing: Messi 119.1, Ronaldo 123.1.
- La Liga 2014–18: points added Messi 82, Ronaldo 74 (61.1 and 55.4 against a 25th-percentile
  replacement). Titles lost without them: Messi 3, Ronaldo 1, unchanged against a replacement.
  Champions League titles lost without their goals: Messi 0, Ronaldo 2, plus one that goes to
  penalties; with a replacement forward Real Madrid keep 0.04 of their 3 titles in expectation.
- Sensitivity: the career intervals overlap in every scenario; penalties counted in full flip
  the combined leader; removing competition or opponent weighting flips the 2014–18 swing.

Older figures you may see elsewhere (an earlier site, old notes) came from versions of the
model before the penalty discount and the assist changes: 2014–18 swing Ronaldo 144.7 vs
Messi 131.0, career weighted decisiveness Ronaldo 403.8 vs Messi 377.8. The 144.7 / 131.0 pair
is exactly what `mri.sensitivity` gives with penalties counted in full.

## Gotchas

1. Understat refuses or resets live requests from this setup. Keep new features on the
   committed data; anything live goes through `ingest._cached` (retry + `FetchError`).
2. The goal logs have Excel-mangled seasons: `"11-Dec"` is 2011/12 and `"Dec-13"` is 2012/13.
   `career._SEASON_FIX` remaps them. Any new goal-log parsing has to do the same or it drops
   prime seasons.
3. The La Liga shot data stores `season` and `player_id` as floats (`"2015.0"`);
   `laliga._int_str` normalises them.
4. Name resolution prefers whole words, then ties by shot volume (`"bale"` → Gareth Bale).
   Regression-tested.
5. The weights are tunable assumptions (`decisive.COMP_STAGE_WEIGHT`, `LEAGUE_COEF`, position
   bands, `ASSIST_WEIGHT`). The combined career ranking flips between assist weights 0.45 and 0.5.
6. Modules read `data/raw/...` by relative path, so run commands from the repo root.

## Open items

- Copa del Rey and other cup counterfactuals need a round-by-round cup results dataset.
- Champions League assists are season counts, so they count in the swing but not in the CL
  counterfactual.
- Career and all-competition analysis only covers Messi and Ronaldo (goal logs exist for them
  only).
