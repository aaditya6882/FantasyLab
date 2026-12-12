# Data quality report

## Scope

- Input player-fixture rows: 9,267
- Clean fixture rows: 9,267
- Observed player-gameweek rows: 9,267
- True duplicate fixture keys dropped: 0
- Rows missing player/fixture/gameweek keys dropped: 0
- Distinct fixture rows in a double gameweek remain separate.
- Range violations are retained and explicitly flagged; they are not silently discarded.
- Prices are converted from FPL tenths to £m. Missing values are not imputed.
- Zero-valued statistics are retained as observed; no missing statistic is replaced with zero.
- Blank gameweeks are not synthesized because the available snapshot lacks historical player rosters.
- The only available data is 2026–27 through GW 11; season drift and robust back-testing are unavailable.

## Range validation

- Minutes outside 0–120: 0
- Prices outside £3.5–£15.5: 10
- Points outside -20–30: 0
- Observed price range: £15.6–£15.8m (Haaland).
- The observed high prices are retained because dropping them would also remove valid player-point outcomes; assess/revise the bound before model training.

## Issues and actions

- numeric_element_values_parsed: 9267 row/value(s) — parsed numeric values into a numeric dtype
- numeric_fixture_values_parsed: 9267 row/value(s) — parsed numeric values into a numeric dtype
- numeric_gameweek_values_parsed: 9267 row/value(s) — parsed numeric values into a numeric dtype
- timestamps_parsed: 9267 row/value(s) — parsed kickoff timestamps as timezone-aware UTC
- numeric_value_values_parsed: 9267 row/value(s) — parsed numeric values into a numeric dtype
- prices_converted_from_tenths: 9267 row/value(s) — converted FPL price values to £m
- numeric_minutes_values_parsed: 9267 row/value(s) — parsed numeric values into a numeric dtype
- numeric_total_points_values_parsed: 9267 row/value(s) — parsed numeric values into a numeric dtype
- numeric_goals_scored_values_parsed: 9267 row/value(s) — parsed numeric values into a numeric dtype
- numeric_assists_values_parsed: 9267 row/value(s) — parsed numeric values into a numeric dtype
- numeric_clean_sheets_values_parsed: 9267 row/value(s) — parsed numeric values into a numeric dtype
- numeric_goals_conceded_values_parsed: 9267 row/value(s) — parsed numeric values into a numeric dtype
- numeric_own_goals_values_parsed: 9267 row/value(s) — parsed numeric values into a numeric dtype
- numeric_penalties_saved_values_parsed: 9267 row/value(s) — parsed numeric values into a numeric dtype
- numeric_penalties_missed_values_parsed: 9267 row/value(s) — parsed numeric values into a numeric dtype
- numeric_yellow_cards_values_parsed: 9267 row/value(s) — parsed numeric values into a numeric dtype
- numeric_red_cards_values_parsed: 9267 row/value(s) — parsed numeric values into a numeric dtype
- numeric_saves_values_parsed: 9267 row/value(s) — parsed numeric values into a numeric dtype
- numeric_bonus_values_parsed: 9267 row/value(s) — parsed numeric values into a numeric dtype
- numeric_bps_values_parsed: 9267 row/value(s) — parsed numeric values into a numeric dtype
- numeric_clearances_blocks_interceptions_values_parsed: 9267 row/value(s) — parsed numeric values into a numeric dtype
- numeric_recoveries_values_parsed: 9267 row/value(s) — parsed numeric values into a numeric dtype
- numeric_tackles_values_parsed: 9267 row/value(s) — parsed numeric values into a numeric dtype
- numeric_defensive_contribution_values_parsed: 9267 row/value(s) — parsed numeric values into a numeric dtype
- numeric_starts_values_parsed: 9267 row/value(s) — parsed numeric values into a numeric dtype
- numeric_influence_values_parsed: 9267 row/value(s) — parsed numeric values into a numeric dtype
- numeric_creativity_values_parsed: 9267 row/value(s) — parsed numeric values into a numeric dtype
- numeric_threat_values_parsed: 9267 row/value(s) — parsed numeric values into a numeric dtype
- numeric_ict_index_values_parsed: 9267 row/value(s) — parsed numeric values into a numeric dtype
- numeric_expected_goals_values_parsed: 9267 row/value(s) — parsed numeric values into a numeric dtype
- numeric_expected_assists_values_parsed: 9267 row/value(s) — parsed numeric values into a numeric dtype
- numeric_expected_goal_involvements_values_parsed: 9267 row/value(s) — parsed numeric values into a numeric dtype
- numeric_expected_goals_conceded_values_parsed: 9267 row/value(s) — parsed numeric values into a numeric dtype
- player_labels_standardized: 9267 row/value(s) — trimmed/collapsed whitespace and normalized player-name Unicode to NFC
- team_labels_standardized: 9267 row/value(s) — mapped fixture team IDs to canonical team names and normalized Unicode/whitespace
- price_range_violations: 10 row/value(s) — flagged prices outside £3.5–£15.5 and retained the source record; this season contains higher observed prices

## PostgreSQL

The reusable PostgreSQL writer targets the `docs/schema.sql` tables. No database URL was available, so persistence was not run in this environment.
For an existing database created from the earlier schema, apply [migration 001](./migrations/001_player_gameweek_stats.sql) once before writing; it converts stored tenths to £m and adds range flags and the aggregate table.

## Reproduction

From the repository root, run `python src/data/clean.py --snapshot data/raw/2026-11-27 --season 2026-27`. This writes `data/processed/gameweek_fixtures.parquet` and `data/processed/player_gameweeks.parquet`. Set `DATABASE_URL` locally to enable PostgreSQL upserts; do not put credentials in the repository.
