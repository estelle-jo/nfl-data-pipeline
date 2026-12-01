import pandas as pd
import pytest

from nfl_pipeline import silver


def creer_matchs_exemple():
    """Calendrier au format nflverse : un match avant 2010, deux joués avec
    d'anciens codes (OAK, LA), un à venir, et une colonne inutile (referee)."""
    data = pd.DataFrame({
        "game_id": ["2009_01_NE_BUF", "2019_01_OAK_DEN", "2019_02_KC_LA", "2026_15_ARI_SF"],
        "season": [2009, 2019, 2019, 2026],
        "game_type": ["REG", "REG", "REG", "REG"],
        "week": [1, 1, 2, 15],
        "gameday": ["2009-09-14", "2019-09-08", "2019-09-15", "2026-12-20"],
        "gametime": ["19:00", "16:25", "13:00", "16:05"],
        "away_team": ["NE", "OAK", "KC", "ARI"],
        "away_score": [25.0, 24.0, 28.0, None],
        "home_team": ["BUF", "DEN", "LA", "SF"],
        "home_score": [24.0, 16.0, 10.0, None],
        "stadium": ["A", "B", "C", "D"],
        "location": ["Home", "Neutral", "Home", "Home"],
        "referee": ["X", "Y", "Z", "W"],
    })
    return data


def preparer(data):
    data = silver.select_and_rename_columns(data)
    data = silver.add_is_played(data)
    return data


def test_select_and_rename_columns_garde_et_renomme():
    resultat = silver.select_and_rename_columns(creer_matchs_exemple())
    assert list(resultat.columns) == [
        "GameId", "Season", "GameType", "Week", "GameDate", "GameTime",
        "AwayTeam", "AwayScore", "HomeTeam", "HomeScore", "Stadium", "Site",
    ]


def test_filter_seasons_exclut_avant_2010():
    data = silver.select_and_rename_columns(creer_matchs_exemple())
    resultat = silver.filter_seasons(data)
    assert resultat["Season"].min() >= 2010
    assert len(resultat) == 3


def test_add_is_played_distingue_joues_et_a_venir():
    resultat = preparer(creer_matchs_exemple())
    assert list(resultat["IsPlayed"]) == [True, True, True, False]


def test_harmonize_team_codes_remplace_les_anciens_codes():
    data = silver.select_and_rename_columns(creer_matchs_exemple())
    resultat = silver.harmonize_team_codes(data)
    assert list(resultat["AwayTeam"]) == ["NE", "LV", "KC", "ARI"]
    assert list(resultat["HomeTeam"]) == ["BUF", "DEN", "LAR", "SF"]


def test_convert_scores_to_int_garde_les_scores_vides():
    data = preparer(creer_matchs_exemple())
    resultat = silver.convert_scores_to_int(data)
    assert resultat["AwayScore"].dtype == "Int64"
    assert resultat["AwayScore"].iloc[1] == 24
    assert pd.isna(resultat["AwayScore"].iloc[3])


def test_check_silver_refuse_les_anciens_codes():
    data = preparer(creer_matchs_exemple())
    with pytest.raises(ValueError, match="anciens codes"):
        silver.check_silver(data)


def test_check_silver_refuse_une_equipe_manquante():
    data = preparer(creer_matchs_exemple())
    data = silver.harmonize_team_codes(data)
    data.loc[0, "HomeTeam"] = None
    with pytest.raises(ValueError, match="valeurs manquantes"):
        silver.check_silver(data)


def test_check_silver_refuse_les_game_id_en_double():
    data = preparer(creer_matchs_exemple())
    data = silver.harmonize_team_codes(data)
    data = pd.concat([data, data.head(1)])
    with pytest.raises(ValueError, match="GameId"):
        silver.check_silver(data)


def test_add_is_neutral_site_remplace_site_par_un_booleen():
    data = silver.select_and_rename_columns(creer_matchs_exemple())
    resultat = silver.add_is_neutral_site(data)
    assert list(resultat["IsNeutralSite"]) == [False, True, False, False]
    assert "Site" not in resultat.columns