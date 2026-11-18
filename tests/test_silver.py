import pandas as pd
import pytest

from nfl_pipeline import silver


def creer_matchs_exemple():
    """Petit jeu de données inventé : 2 matchs terminés et 1 match à venir.

    Il contient volontairement d'anciens codes (OAK, JAC, AZ) pour tester l'harmonisation.
    """
    data = pd.DataFrame({
        "Season": [2019, 2019, 2026],
        "Week": ["WEEK 1", "WEEK 2", "WEEK 3"],
        "GameStatus": ["FINAL", "FINAL", "TBD"],
        "GameSlot": ["Sunday", "Sunday", "TBD"],
        "GameDate": ["September 8th", "September 15th", "TBD"],
        "AwayTeam": ["OAK", "KC", "AZ"],
        "AwayScore": [24.0, 28.0, None],
        "HomeTeam": ["DEN", "JAC", "SF"],
        "HomeScore": [16.0, 10.0, None],
    })
    return data


def test_filter_final_games_garde_uniquement_les_matchs_final():
    data = creer_matchs_exemple()
    resultat = silver.filter_final_games(data)

    # Le match TBD doit avoir disparu
    assert len(resultat) == 2
    # La colonne GameStatus n'est plus sélectionnée
    assert "GameStatus" not in resultat.columns


def test_harmonize_team_codes_remplace_les_anciens_codes():
    data = creer_matchs_exemple()
    resultat = silver.harmonize_team_codes(data)

    # Les anciens codes sont remplacés, les autres (KC, DEN, SF) restent intacts
    assert list(resultat["AwayTeam"]) == ["LV", "KC", "ARI"]
    assert list(resultat["HomeTeam"]) == ["DEN", "JAX", "SF"]


def test_convert_scores_to_int_donne_des_entiers():
    # On filtre d'abord : la conversion n'est possible qu'une fois les NaN retirés
    data = silver.filter_final_games(creer_matchs_exemple())
    resultat = silver.convert_scores_to_int(data)

    assert resultat["AwayScore"].dtype == "int64"
    assert resultat["HomeScore"].dtype == "int64"


def test_check_silver_refuse_les_anciens_codes():
    # Données filtrées mais NON harmonisées : il reste OAK, JAC et AZ
    data = silver.filter_final_games(creer_matchs_exemple())

    # Le contrôle doit lever une erreur
    with pytest.raises(ValueError):
        silver.check_silver(data)


def test_check_silver_refuse_les_valeurs_manquantes():
    # Données brutes : le match TBD n'a pas de score
    data = creer_matchs_exemple()

    with pytest.raises(ValueError):
        silver.check_silver(data)