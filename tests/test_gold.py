import pandas as pd
import pytest

from nfl_pipeline import gold


def creer_matchs_exemple():
    """Petit jeu de données inventé : 2 matchs de saison régulière, 1 de présaison, 1 de playoffs.

    Le match de WEEK 2 est un nul (17-17).
    """
    data = pd.DataFrame({
        "Season": [2025, 2025, 2025, 2025],
        "Week": ["WEEK 1", "WEEK 2", "PRESEASON WEEK 1", "WILD CARD WEEKEND"],
        "AwayTeam": ["NE", "KC", "NE", "KC"],
        "AwayScore": [20, 17, 10, 30],
        "HomeTeam": ["KC", "NE", "KC", "NE"],
        "HomeScore": [13, 17, 3, 7],
    })
    return data


def test_filter_regular_season_exclut_preseason_et_playoffs():
    resultat = gold.filter_regular_season(creer_matchs_exemple())

    # Seules les semaines qui COMMENCENT par "WEEK" restent
    assert list(resultat["Week"]) == ["WEEK 1", "WEEK 2"]


def test_build_team_games_cree_deux_lignes_par_match():
    data = gold.filter_regular_season(creer_matchs_exemple())
    resultat = gold.build_team_games(data)

    # 2 matchs -> 4 lignes (une par équipe et par match)
    assert len(resultat) == 2 * len(data)


def test_build_team_games_inverse_les_scores():
    # Un seul match : NE 20 à l'extérieur, KC 13 à domicile
    data = gold.filter_regular_season(creer_matchs_exemple()).head(1)
    resultat = gold.build_team_games(data)

    ne = resultat[resultat["Team"] == "NE"].iloc[0]
    kc = resultat[resultat["Team"] == "KC"].iloc[0]

    # Vue NE : ses points marqués sont les points encaissés par KC, et inversement
    assert ne["PointsFor"] == 20
    assert ne["PointsAgainst"] == 13
    assert ne["Location"] == "Away"

    assert kc["PointsFor"] == 13
    assert kc["PointsAgainst"] == 20
    assert kc["Location"] == "Home"


def test_add_result_victoire_defaite_et_nul():
    team_games = pd.DataFrame({
        "PointsFor": [20, 13, 17],
        "PointsAgainst": [13, 20, 17],
    })
    resultat = gold.add_result(team_games)

    assert list(resultat["Result"]) == ["W", "L", "T"]


def test_aggregate_team_stats_calcule_le_bilan():
    data = gold.filter_regular_season(creer_matchs_exemple())
    team_games = gold.build_team_games(data)
    team_games = gold.add_result(team_games)
    resultat = gold.aggregate_team_stats(team_games)

    ne = resultat[resultat["Team"] == "NE"].iloc[0]

    # NE : victoire 20-13 en WEEK 1, nul 17-17 en WEEK 2
    assert ne["Games"] == 2
    assert ne["Wins"] == 1
    assert ne["Losses"] == 0
    assert ne["Ties"] == 1
    assert ne["PointsFor"] == 37          # 20 + 17
    assert ne["PointsAgainst"] == 30      # 13 + 17
    assert ne["PointDifferential"] == 7   # 37 - 30


def test_check_gold_refuse_un_nombre_de_lignes_incorrect():
    # Seulement 2 équipes au lieu de 32 : le contrôle doit échouer
    data = gold.filter_regular_season(creer_matchs_exemple())
    team_games = gold.build_team_games(data)
    team_games = gold.add_result(team_games)
    team_stats = gold.aggregate_team_stats(team_games)

    with pytest.raises(ValueError):
        gold.check_gold(team_stats)