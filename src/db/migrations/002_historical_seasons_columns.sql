-- Migration 002: Add historical season harmonisation columns to gameweek_stats
ALTER TABLE gameweek_stats
    ADD COLUMN IF NOT EXISTS player_code BIGINT,
    ADD COLUMN IF NOT EXISTS is_dgw BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS xp NUMERIC,
    ADD COLUMN IF NOT EXISTS expected_goal_involvements NUMERIC,
    ADD COLUMN IF NOT EXISTS expected_goals_conceded NUMERIC,
    ADD COLUMN IF NOT EXISTS starts INT,
    ADD COLUMN IF NOT EXISTS selected BIGINT,
    ADD COLUMN IF NOT EXISTS transfers_in BIGINT,
    ADD COLUMN IF NOT EXISTS transfers_out BIGINT,
    ADD COLUMN IF NOT EXISTS transfers_balance BIGINT;

CREATE INDEX IF NOT EXISTS idx_gws_season_player_code_gw
    ON gameweek_stats (season, player_code, gameweek, fixture_id);
