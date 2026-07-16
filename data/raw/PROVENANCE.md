# Data provenance — complete-career goals & assists

All figures sourced/cross-verified July 2026. Sourced actuals win over ballpark
figures; discrepancies are recorded here rather than silently averaged.

## Headline reconciliation (sourced vs the user's ballpark)

| Figure | User ballpark | Sourced (July 2026) | Source(s) |
|---|--:|--:|---|
| Ronaldo career goals | ~975 | **"over 970 official senior career goals"** | Wikipedia (Cristiano Ronaldo, lead) |
| Messi career goals | 919 | **900th goal 18 Mar 2026**; ~900+ and rising through 2025-26 | Wikipedia; messivsronaldo.app |
| Messi career assists | ~415 | **405** (passed Puskás, most all-time; rising) | Wikipedia; messivsronaldo.app |
| Ronaldo career assists | 300+ | **306** (264 club + 42 country) | search synthesis; cristiano1000goals.com |
| Messi Argentina goals | — | **125** | Wikipedia "List of international goals scored by Lionel Messi" |
| Ronaldo Portugal goals | — | **146** | Wikipedia "List of international goals scored by Cristiano Ronaldo" |

The user's ballpark is close to the sourced actuals; the model reports the
sourced numbers and this table records the (small) gaps.

## Files & sources

### `intl_goals_messi.csv`, `intl_goals_ronaldo.csv` (per-goal, Tier 1 + Tier 2 country goals)
- **Source:** Wikipedia "List of international goals scored by Lionel Messi" /
  "… Cristiano Ronaldo", fetched via the MediaWiki `action=parse` API and parsed
  deterministically with `pandas.read_html` (no model summarization).
  - Retrieved: 2026-07-17.
  - Senior-goal tables only (youth tables excluded).
- **Columns:** the `At_score` running score is the score **after** the goal with
  the player's national team first (verified: 100% of rows have the player's team
  score ≥ 1 after scoring). En-dashes and footnote markers (‡) stripped.
- **Competition/Stage mapping:** derived from the Competition string. Wikipedia
  separates "… World Cup final" and "… Nations League Finals", so finals get the
  Final/Semi weight; **intra-tournament rounds below the final are NOT inferred**
  (a semifinal group-labelled goal is weighted at the tournament base). This is a
  deliberate, conservative choice — we do not fabricate rounds we can't source.
### `career_totals_messi.csv`, `career_totals_ronaldo.csv` (Tier 2 — complete totals)
- **Goals + appearances (by club × competition-category):** parsed deterministically
  from the **Wikipedia "Career statistics" club table** (`action=parse` API +
  `pandas.read_html`), senior clubs only (youth teams — Barcelona B/C, Sporting CP B —
  excluded). Categories are Wikipedia's own: League / National Cup / League Cup /
  Continental / Other. Retrieved 2026-07-17.
- **Country goals (by competition):** counted from the per-goal `intl_goals_*.csv`.
- **Reconciled career totals (sourced):**
  - **Messi — 919 goals** (794 senior club [Barcelona 672, PSG 32, Inter Miami 90] +
    125 Argentina); **~419 assists** (354 club + 65 country).
  - **Ronaldo — 976 goals** (830 senior club [Sporting 5, Man Utd 145, Real Madrid 450,
    Juventus 101, Al-Nassr 129] + 146 Portugal); **306 assists** (264 club + 42 country).
  - Both match the user's ballpark (Messi 919; Ronaldo "close to 975"); cross-checked
    against messixronaldo.com (Messi 919 / Ronaldo 974, July 2026) and the Wikipedia
    lead ("over 970" for Ronaldo).
- **Assists (by team):** total career assists and the club/country split are authoritative
  (Ronaldo 306 = 264 + 42; Messi ~419 = 354 + 65). Per-club figures: Barcelona 269,
  Inter Miami 50, Argentina 65, Real Madrid 131, Portugal 42 are individually sourced;
  the remaining per-club splits (PSG, Man Utd, Juventus, Al-Nassr, Sporting) are
  reconciled to the authoritative club total. **Assists are recorded at the team level**
  (placed on each team's league row) — they are **not** split per competition, so the
  by-competition view shows goals only. Sources: messivsronaldo.app, cristiano1000goals.com,
  Wikipedia, cross-checked.

- **KNOWN LIMITATION — international penalties:** these Wikipedia tables do not
  reliably flag penalties, so `penalty=0` for all international rows. International
  decisiveness therefore treats international penalties as open play, which
  **overcredits penalty-heavy international scorers (notably Ronaldo)**. The
  **club** Tier-1 verdict uses real per-goal penalty flags (the club logs' `Type`
  column) and is the primary honest verdict; the international axis is caveated
  context. Counts: Messi 125 intl goals, Ronaldo 146.
