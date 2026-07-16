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
  score ≥ 1 after scoring). The double-dagger (‡) on a Score cell marks a **penalty**
  (Wikipedia legend) → parsed to `penalty=1`: **Messi 25, Ronaldo 22** international
  penalties, each discounted like all penalties.
- **Round (Stage) sourced per goal.** The exact round of every finals-phase goal
  (Group Stage / Round of 16 / Quarter-Finals / Semi-Finals / Final) was sourced by a
  29-agent research pass (one per player×tournament), each verifying the match by
  date+opponent against Wikipedia's bracket, then joined back by goal index.
  Qualifiers/friendlies take the tournament base weight. (2026 WC's Round of 32 is
  folded into "Round of 16", the nearest encoded bracket.)
### `career_totals_messi.csv`, `career_totals_ronaldo.csv` (Tier 2 — complete totals)
- **Goals + appearances (by club × competition-category):** parsed deterministically
  from the **Wikipedia "Career statistics" club table** (`action=parse` API +
  `pandas.read_html`), senior clubs only (youth teams — Barcelona B/C, Sporting CP B —
  excluded). Categories are Wikipedia's own: League / National Cup / League Cup /
  Continental / Other. Retrieved 2026-07-17.
- **Country goals (by competition):** counted from the per-goal `intl_goals_*.csv`.
- **EXCLUSION (per directive): Inter Miami and Al-Nassr dropped from every tier.**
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
