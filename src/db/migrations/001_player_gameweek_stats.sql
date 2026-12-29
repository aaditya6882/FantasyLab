-- Apply once to an existing database created from the original src/db/schema.sql.
-- Existing gameweek_stats.value values are in tenths; convert them to pounds.
ALTER TABLE gameweek_stats
    ALTER COLUMN value TYPE NUMERIC(4, 2)
    USING value::NUMERIC / 10;

ALTER TABLE gameweek_stats
    ADD COLUMN IF NOT EXISTS minutes_out_of_range BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS price_out_of_range BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS points_out_of_range BOOLEAN NOT NULL DEFAULT FALSE;

CREATE TABLE IF NOT EXISTS player_gameweek_stats (
    season        TEXT NOT NULL,
    element_id    INT  NOT NULL,
    gameweek      INT  NOT NULL,
    n_fixtures    INT  NOT NULL,
    minutes       INT,
    total_points  INT,
    goals_scored  INT,
    assists       INT,
    clean_sheets  INT,
    goals_conceded INT,
    saves         INT,
    bonus         INT,
    bps           INT,
    influence     NUMERIC,
    creativity    NUMERIC,
    threat        NUMERIC,
    ict_index     NUMERIC,
    expected_goals NUMERIC,
    expected_assists NUMERIC,
    price         NUMERIC(4, 2),
    minutes_out_of_range BOOLEAN NOT NULL DEFAULT FALSE,
    price_out_of_range   BOOLEAN NOT NULL DEFAULT FALSE,
    points_out_of_range  BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (season, element_id, gameweek),
    FOREIGN KEY (season, element_id) REFERENCES player_seasons(season, element_id)
);
