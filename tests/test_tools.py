import duckdb
import pytest

from nfl_bot import tools


@pytest.fixture
def con():
    connexion = duckdb.connect(":memory:")
    connexion.execute("""
        CREATE TABLE games AS
        SELECT * FROM (VALUES
            ('2026_01_KC_BUF', 2026, 'KC', 'BUF', DATE '2026-09-10', 24, 20),
            ('2026_02_NE_KC',  2026, 'NE', 'KC',  DATE '2026-09-17', 10, 31),
            ('2026_03_KC_MIA', 2026, 'KC', 'MIA', DATE '2026-09-24', NULL, NULL)
        ) AS t(GameId, Season, AwayTeam, HomeTeam, GameDate, AwayScore, HomeScore)
    """)
    return connexion


def test_run_sql_renvoie_colonnes_et_lignes(con):
    resultat = tools.run_sql(con, "SELECT GameId, AwayScore FROM games ORDER BY GameId")
    assert resultat["colonnes"] == ["GameId", "AwayScore"]
    assert resultat["lignes"][0] == ["2026_01_KC_BUF", 24]
    assert resultat["nb_lignes"] == 3
    assert resultat["tronque"] is False


def test_run_sql_convertit_les_dates_en_texte(con):
    resultat = tools.run_sql(con, "SELECT GameDate FROM games ORDER BY GameDate LIMIT 1")
    assert resultat["lignes"][0] == ["2026-09-10"]


def test_run_sql_accepte_with_et_point_virgule_final(con):
    resultat = tools.run_sql(
        con, "WITH kc AS (SELECT * FROM games WHERE AwayTeam = 'KC') SELECT count(*) AS n FROM kc;"
    )
    assert resultat["lignes"] == [[2]]


def test_run_sql_limite_le_nombre_de_lignes(con):
    resultat = tools.run_sql(con, "SELECT * FROM games", max_rows=2)
    assert resultat["nb_lignes"] == 2
    assert resultat["tronque"] is True


@pytest.mark.parametrize("requete", [
    "DELETE FROM games",
    "DROP TABLE games",
    "SELECT * FROM games; DROP TABLE games",
    "SET threads = 1",
    "",
])
def test_run_sql_refuse_les_requetes_interdites(con, requete):
    resultat = tools.run_sql(con, requete)
    assert "erreur" in resultat
    # La table doit être intacte
    assert con.execute("SELECT count(*) FROM games").fetchone()[0] == 3


def test_run_sql_renvoie_les_erreurs_sql_sans_planter(con):
    resultat = tools.run_sql(con, "SELECT ColonneInexistante FROM games")
    assert "erreur" in resultat
    assert "ColonneInexistante" in resultat["erreur"]