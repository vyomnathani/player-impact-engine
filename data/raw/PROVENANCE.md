# Data provenance — complete-career goals & assists

All figures sourced and cross-checked in July 2026. Where sources disagree, the
discrepancy is recorded here rather than averaged.

## Full-career reference figures (all clubs, July 2026)

| Figure | Sourced | Source(s) |
|---|--:|---|
| Ronaldo career goals | "over 970 official senior career goals" | Wikipedia (Cristiano Ronaldo, lead) |
| Messi career goals | 900th goal on 18 Mar 2026, still rising in 2025-26 | Wikipedia; messivsronaldo.app |
| Messi career assists | 405 | Wikipedia; messivsronaldo.app |
| Ronaldo career assists | 306 (264 club + 42 country) | cristiano1000goals.com |
| Messi Argentina goals | 125 | Wikipedia "List of international goals scored by Lionel Messi" |
| Ronaldo Portugal goals | 146 | Wikipedia "List of international goals scored by Cristiano Ronaldo" |

These are all-club figures. The model uses the elite-career subset described below.

## Files & sources

### `intl_goals_messi.csv`, `intl_goals_ronaldo.csv` (per-goal, Tier 1 + Tier 2 country goals)
- **Source:** Wikipedia "List of international goals scored by Lionel Messi" /
  "… Cristiano Ronaldo", fetched via the MediaWiki `action=parse` API and parsed
  with `pandas.read_html`.
  - Retrieved: 2026-07-17.
  - Senior-goal tables only (youth tables excluded).
- **Columns:** the `At_score` running score is the score **after** the goal with
  the player's national team first (verified: 100% of rows have the player's team
  score ≥ 1 after scoring). The double-dagger (‡) on a Score cell marks a **penalty**
  (Wikipedia legend) → parsed to `penalty=1`: **Messi 25, Ronaldo 22** international
  penalties, each discounted like all penalties.
- **Round (Stage) sourced per goal.** The exact round of every finals-phase goal
  (Group Stage / Round of 16 / Quarter-Finals / Semi-Finals / Final) was looked up
  tournament by tournament, each match checked by date and opponent against
  Wikipedia's bracket, then joined back by goal index.
  Qualifiers/friendlies take the tournament base weight. (2026 WC's Round of 32 is
  folded into "Round of 16", the nearest encoded bracket.)
### `career_totals_messi.csv`, `career_totals_ronaldo.csv` (Tier 2 — complete totals)
- **Goals + appearances (by club × competition-category):** parsed deterministically
  from the **Wikipedia "Career statistics" club table** (`action=parse` API +
  `pandas.read_html`), senior clubs only (youth teams — Barcelona B/C, Sporting CP B —
  excluded). Categories are Wikipedia's own: League / National Cup / League Cup /
  Continental / Other. Retrieved 2026-07-17.
- **Country goals (by competition):** counted from the per-goal `intl_goals_*.csv`.
- **Exclusion: Inter Miami and Al-Nassr are dropped from every tier** (late-career spells in weaker leagues).
- **Reconciled elite-career totals (sourced):**
  - **Messi — 829 goals** (704 club [Barcelona 672, PSG 32] + 125 Argentina);
    **369 assists** (304 club + 65 country).
  - **Ronaldo — 847 goals** (701 club [Sporting 5, Man Utd 145, Real Madrid 450,
    Juventus 101] + 146 Portugal); **267 assists** (225 club + 42 country).
  - Derived from the full sourced totals (Messi 919 / Ronaldo 976 all-clubs; cross-
    checked vs messixronaldo.com July 2026) minus Inter Miami (90 G / 50 A) and
    Al-Nassr (129 G / 39 A).
- **Assists (by team):** club/country split authoritative. Per-club figures Barcelona
  269, Real Madrid 131, Argentina 65, Portugal 42 individually sourced; PSG, Man Utd,
  Juventus, Sporting reconciled to the authoritative club total. **Assists are recorded
  at the team level** (not split per competition), so the by-competition view shows
  goals only. Sources: messivsronaldo.app, cristiano1000goals.com, Wikipedia.

### `assist_scorelines_messi.csv`, `assist_scorelines_ronaldo.csv` (REAL per-assist score state)
- **Every assist obtainable with event-level data, valued by the actual running score of the
  assisted goal** (reconstructed by replaying each match's goals in order). No mean, no proxy.
- **Sources:**
  - **Understat** (all 5 major leagues, 2014–2022) — assister recorded on every shot. Covers Messi's
    Barcelona La Liga 2014–21 + PSG Ligue 1, Ronaldo's Real Madrid La Liga 2014–18 + Juventus Serie A
    + Man Utd EPL 21/22. Fetched from douglasbc/scraping-understat-dataset (GitHub), parsed with
    `mri.schema` + `mri.leverage.reconstruct_goal_events`.
  - **StatsBomb open-data** — Messi's full La Liga back to 2004/05, both World Cups (2018, 2022),
    UEFA Euro 2020 & 2024, Copa América 2024, and Champions League finals. Assist = a `Pass` with
    `pass.goal_assist=true`; score state reconstructed from `Shot`(Goal)/`Own Goal For` events.
- **Coverage: Messi 176/369 assists (47%), Ronaldo 59/267 (22%).** Measured per-assist decisiveness
  ≈ 0.49 for both — statistically identical to goal decisiveness (leverage ≈ 1.0).
- **Irreducible gap (no open event data anywhere):** domestic cups, international qualifiers &
  friendlies, older tournaments (Euros ≤2016, Copas ≤2021, WCs ≤2014), Champions League
  group/knockout, and Ronaldo's 2003–09 Manchester United. These assists are imputed by resampling
  each player's own real per-assist distribution; the combined score carries a 95% bootstrap CI to
  quantify that uncertainty (Messi [515.4, 534.3], Ronaldo [502.3, 526.5]).

### `laliga_player_seasons.csv` (La Liga minutes, goals, assists per player-season, 2014/15–2017/18)
- **Source:** Understat La Liga player tables, fetched June 2026 through `mri.ingest.league_players`
  and cached locally; `scripts/build_laliga_player_seasons.py` writes the committed subset.
- Used for the replacement-level baseline (`mri/replacement.py`), which needs minutes played.
- Cross-check: goals and assists agree with the counts derived from `laliga_shots/` for the
  players checked (Messi, Ronaldo, Griezmann, Aduriz, Modric; 2014/15 and 2017/18).

### `league_standings.csv` (big-five final points, 2014/15–2017/18; opponent weighting)
- **Source:** footballcsv/cache.footballdata (CC0), a mirror of football-data.co.uk match results.
  Points are summed from every match by `scripts/build_league_standings.py`; team names are
  mapped to the spelling the engine uses. Rebuilt 2026-12-09.
- Replaces an earlier Understat-derived version. All 20 league-seasons agree point for point
  except Serie A 2016/17, where the CC0 results include the awarded 3-0 for Pescara over
  Sassuolo (Pescara 18, Sassuolo 46, as in the official table; the Understat version had the
  on-pitch 2-1, giving 15 and 49). No engine output changes: neither club meets Messi or
  Ronaldo in the data that uses these positions.
