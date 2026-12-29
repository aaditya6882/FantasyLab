CREATE TABLE IF NOT EXISTS teams (
    season      TEXT NOT NULL,
    id          INT  NOT NULL,
    name        TEXT NOT NULL,
    short_name  TEXT NOT NULL,
    strength    INT,
    PRIMARY KEY (season, id)
);

-- One row per real person, stable across seasons (FPL "code")
CREATE TABLE IF NOT EXISTS players (
    code        BIGINT PRIMARY KEY,
    first_name  TEXT,
    second_name TEXT,
    web_name    TEXT NOT NULL
);

-- Player attributes for one season (the FPL "id" changes each season)
CREATE TABLE IF NOT EXISTS player_seasons (
    season      TEXT NOT NULL,
    element_id  INT  NOT NULL,
    code        BIGINT NOT NULL REFERENCES players(code),
    team_id     INT  NOT NULL,
    position    TEXT NOT NULL,          -- GKP / DEF / MID / FWD
    now_cost    INT  NOT NULL,          -- tenths of a million
    PRIMARY KEY (season, element_id),
    FOREIGN KEY (season, team_id) REFERENCES teams(season, id)
);

CREATE TABLE IF NOT EXISTS fixtures (
    season          TEXT NOT NULL,
    id              INT  NOT NULL,
    gameweek        INT,
    home_team_id    INT  NOT NULL,
    away_team_id    INT  NOT NULL,
    home_difficulty INT,
    away_difficulty INT,
    home_score      INT,
    away_score      INT,
    kickoff_time    TIMESTAMPTZ,
    finished        BOOLEAN,
    PRIMARY KEY (season, id)
);

-- One row per player per fixture (double gameweeks give 2 rows in one GW)
CREATE TABLE IF NOT EXISTS gameweek_stats (
    season        TEXT NOT NULL,
    element_id    INT  NOT NULL,
    fixture_id    INT  NOT NULL,
    gameweek      INT  NOT NULL,
    opponent_team INT,
    was_home      BOOLEAN,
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
    value         NUMERIC(4, 2),         -- price at that fixture, in £m
    minutes_out_of_range BOOLEAN NOT NULL DEFAULT FALSE,
    price_out_of_range   BOOLEAN NOT NULL DEFAULT FALSE,
    points_out_of_range  BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (season, element_id, fixture_id),
    FOREIGN KEY (season, element_id) REFERENCES player_seasons(season, element_id)
);

-- One row per observed player/gameweek; fixture rows remain in gameweek_stats.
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

CREATE INDEX IF NOT EXISTS idx_gws_player_gw ON gameweek_stats (season, element_id, gameweek);
CREATE INDEX IF NOT EXISTS idx_fixtures_gw   ON fixtures (season, gameweek);