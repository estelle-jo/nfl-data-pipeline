import pandas as pd
import pytest

from nfl_pipeline import gold


def creer_matchs_exemple():
    """Petit jeu de données inventé : 2 matchs de saison régulière et 2 de playoffs.

    Le match de la semaine 2 est un nul (17-17).
    """
    data = pd.DataFrame({
        "Season": [2025, 2025, 2025, 2025],
        "GameType": ["REG", "REG", "WC", "DIV"],
        "Week": [1, 2, 19, 20],
        "AwayTeam": ["NE", "KC", "NE", "KC"],
        "AwayScore": [20, 17, 10, 30],
        "HomeTeam": ["KC", "NE", "KC", "NE"],
        "HomeScore": [13, 17, 3, 7],
        "IsPlayed": [True, True, True, True],
    })
    return data


def test_filter_regular_season_exclut_les_playoffs():
    resultat = gold.filter_regular_season(creer_matchs_exemple())

    assert list(resultat["GameType"]) == ["REG", "REG"]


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

def creer_calendrier_exemple():
    """Deux matchs joués et un match à venir, dans le désordre."""
    data = pd.DataFrame({
        "GameId": ["2026_10_NE_KC", "2026_11_KC_BUF", "2026_09_BUF_NE"],
        "Season": [2026, 2026, 2026],
        "GameType": ["REG", "REG", "REG"],
        "Week": [10, 11, 9],
        "GameDate": ["2026-11-15", "2026-11-29", "2026-11-08"],
        "GameTime": ["13:00", "16:25", "20:20"],
        "AwayTeam": ["NE", "KC", "BUF"],
        "AwayScore": [21.0, None, 30.0],
        "HomeTeam": ["KC", "BUF", "NE"],
        "HomeScore": [24.0, None, 10.0],
        "Stadium": ["A", "B", "C"],
        "IsNeutralSite": [False, False, True],
        "IsPlayed": [True, False, True],
    })
    return data


def test_filter_played_games_exclut_les_matchs_a_venir():
    resultat = gold.filter_played_games(creer_calendrier_exemple())
    assert len(resultat) == 2
    assert resultat["AwayScore"].dtype == "int64"


def test_build_games_trie_par_date():
    resultat = gold.build_games(creer_calendrier_exemple())
    assert list(resultat["GameId"]) == ["2026_09_BUF_NE", "2026_10_NE_KC", "2026_11_KC_BUF"]


def test_check_games_refuse_un_match_joue_sans_score():
    games = gold.build_games(creer_calendrier_exemple())
    games.loc[0, "HomeScore"] = None
    with pytest.raises(ValueError, match="pas de score"):
        gold.check_games(games)

def test_add_paris_time_gere_les_changements_d_heure_et_de_date():
    games = pd.DataFrame({
        "GameDate": ["2026-10-27", "2026-11-08", "2026-09-13"],
        "GameTime": ["13:00", "13:00", "20:20"],
    })
    resultat = gold.add_paris_time(games)

    # 5 h d'écart fin octobre, 6 h en novembre, et changement de date pour le match du soir
    assert list(resultat["GameTimeParis"]) == ["18:00", "19:00", "02:20"]
    assert list(resultat["GameDateParis"]) == ["2026-10-27", "2026-11-08", "2026-09-14"]