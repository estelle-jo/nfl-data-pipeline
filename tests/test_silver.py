import pandas as pd
import pytest

from nfl_pipeline import silver


def creer_matchs_exemple():
    """Petit calendrier inventé au format nflverse.

    - un match de 2009 (avant FIRST_SEASON)
    - deux matchs joués avec d'anciens codes (OAK, LA)
    - un match à venir (sans score)
    - une colonne en trop (stadium) qui doit disparaître
    """
    data = pd.DataFrame({
        "game_id": ["2009_01_NE_BUF", "2019_01_OAK_DEN", "2019_02_KC_LA", "2026_15_ARI_SF"],
        "season": [2009, 2019, 2019, 2026],
        "game_type": ["REG", "REG", "REG", "REG"],
        "week": [1, 1, 2, 15],
        "gameday": ["2009-09-14", "2019-09-08", "2019-09-15", "2026-12-20"],
        "away_team": ["NE", "OAK", "KC", "ARI"],
        "away_score": [25.0, 24.0, 28.0, None],
        "home_team": ["BUF", "DEN", "LA", "SF"],
        "home_score": [24.0, 16.0, 10.0, None],
        "stadium": ["A", "B", "C", "D"],
    })
    return data


def test_select_and_rename_columns_garde_et_renomme():
    resultat = silver.select_and_rename_columns(creer_matchs_exemple())

    assert list(resultat.columns) == [
        "GameId", "Season", "GameType", "Week", "GameDate",
        "AwayTeam", "AwayScore", "HomeTeam", "HomeScore",
    ]


def test_filter_seasons_exclut_avant_2010():
    data = silver.select_and_rename_columns(creer_matchs_exemple())
    resultat = silver.filter_seasons(data)

    assert resultat["Season"].min() >= 2010
    assert len(resultat) == 3


def test_filter_played_games_exclut_les_matchs_a_venir():
    data = silver.select_and_rename_columns(creer_matchs_exemple())
    resultat = silver.filter_played_games(data)

    assert "2026_15_ARI_SF" not in list(resultat["GameId"])
    assert len(resultat) == 3


def test_harmonize_team_codes_remplace_les_anciens_codes():
    data = silver.select_and_rename_columns(creer_matchs_exemple())
    resultat = silver.harmonize_team_codes(data)

    # OAK -> LV et LA -> LAR, les autres codes restent intacts
    assert list(resultat["AwayTeam"]) == ["NE", "LV", "KC", "ARI"]
    assert list(resultat["HomeTeam"]) == ["BUF", "DEN", "LAR", "SF"]


def test_convert_scores_to_int_donne_des_entiers():
    data = silver.select_and_rename_columns(creer_matchs_exemple())
    data = silver.filter_played_games(data)
    resultat = silver.convert_scores_to_int(data)

    assert resultat["AwayScore"].dtype == "int64"
    assert resultat["HomeScore"].dtype == "int64"


def test_check_silver_refuse_les_anciens_codes():
    # Matchs joués mais NON harmonisés : il reste OAK et LA
    data = silver.select_and_rename_columns(creer_matchs_exemple())
    data = silver.filter_played_games(data)

    with pytest.raises(ValueError):
        silver.check_silver(data)


def test_check_silver_refuse_les_valeurs_manquantes():
    # Le match à venir n'a pas de score
    data = silver.select_and_rename_columns(creer_matchs_exemple())

    with pytest.raises(ValueError):
        silver.check_silver(data)


def test_check_silver_refuse_les_game_id_en_double():
    data = silver.select_and_rename_columns(creer_matchs_exemple())
    data = silver.filter_played_games(data)
    data = silver.harmonize_team_codes(data)

    # On duplique volontairement le premier match
    data = pd.concat([data, data.head(1)])

    with pytest.raises(ValueError, match="GameId"):
        silver.check_silver(data)