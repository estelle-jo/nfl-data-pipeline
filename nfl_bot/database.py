import duckdb

from nfl_pipeline import config

TEAM_GAMES_VIEW = """
CREATE VIEW team_games AS
SELECT
    GameId, Season, GameType, Week, GameDate, GameTime, GameDateParis, GameTimeParis,
    Stadium, IsNeutralSite, IsPlayed,
    AwayTeam AS Team, HomeTeam AS Opponent, 'Away' AS Location,
    AwayScore AS PointsFor, HomeScore AS PointsAgainst
FROM games
UNION ALL
SELECT
    GameId, Season, GameType, Week, GameDate, GameTime, GameDateParis, GameTimeParis,
    Stadium, IsNeutralSite, IsPlayed,
    HomeTeam AS Team, AwayTeam AS Opponent, 'Home' AS Location,
    HomeScore AS PointsFor, AwayScore AS PointsAgainst
FROM games
"""


def connect():
    con = duckdb.connect(":memory:")

    # Les scores vides (matchs à venir) font lire les scores en décimaux : on revient aux entiers
    con.execute(f"""
        CREATE TABLE games AS
        SELECT * REPLACE (CAST(AwayScore AS INTEGER) AS AwayScore, CAST(HomeScore AS INTEGER) AS HomeScore)
        FROM read_csv('{config.GAMES_FILE.as_posix()}')
    """)
    con.execute(f"CREATE TABLE team_stats AS SELECT * FROM read_csv('{config.TEAM_STATS_FILE.as_posix()}')")
    con.execute(f"CREATE TABLE dim_team AS SELECT * FROM read_csv('{config.DIM_TEAM_FILE.as_posix()}')")
    con.execute(TEAM_GAMES_VIEW)

    # Une fois les tables chargées, plus aucun accès aux fichiers du disque, et réglage verrouillé
    con.execute("SET enable_external_access = false")
    con.execute("SET lock_configuration = true")
    return con