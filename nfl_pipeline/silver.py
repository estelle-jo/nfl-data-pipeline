import pandas as pd

from nfl_pipeline import config


# ------------------------------------------------------------
# Lecture
# ------------------------------------------------------------

def load_raw_scores(path):
    """Charge le fichier raw des scores."""
    return pd.read_csv(path)


# ------------------------------------------------------------
# Transformations
# ------------------------------------------------------------

def filter_final_games(data):
    """Garde uniquement les matchs terminés (GameStatus = FINAL)."""
    silver_data = data.loc[
        data["GameStatus"] == "FINAL",
        [
            "Season",
            "Week",
            "GameSlot",
            "GameDate",
            "AwayTeam",
            "AwayScore",
            "HomeTeam",
            "HomeScore",
        ],
    ].copy()
    return silver_data


def harmonize_team_codes(data):
    """Remplace les anciens codes d'équipe par le code franchise actuel."""
    for col in ["AwayTeam", "HomeTeam"]:
        data[col] = data[col].replace(config.TEAM_MAPPING)
    return data


def convert_scores_to_int(data):
    """Convertit les scores en entiers (plus de NaN après le filtre FINAL)."""
    data = data.astype({"AwayScore": "int64", "HomeScore": "int64"})
    return data


# ------------------------------------------------------------
# Contrôles qualité
# ------------------------------------------------------------

def check_silver(data):
    """Vérifie la qualité du silver. Arrête le pipeline si un contrôle échoue."""

    # Contrôle 1 : aucune valeur manquante
    if data.isna().sum().sum() > 0:
        raise ValueError("Silver : valeurs manquantes détectées")

    # Contrôle 2 : aucun ancien code d'équipe ne doit subsister
    anciens_codes = list(config.TEAM_MAPPING.keys())
    if data[["AwayTeam", "HomeTeam"]].isin(anciens_codes).any().any():
        raise ValueError("Silver : d'anciens codes d'équipe subsistent")

    # Contrôle 3 : 32 équipes par saison (hors Pro Bowl, codé TBD)
    equipes = pd.concat([
        data[["Season", "AwayTeam"]].rename(columns={"AwayTeam": "Team"}),
        data[["Season", "HomeTeam"]].rename(columns={"HomeTeam": "Team"}),
    ])
    equipes = equipes[equipes["Team"] != "TBD"]
    equipes_par_saison = equipes.groupby("Season")["Team"].nunique()
    saisons_incorrectes = equipes_par_saison[equipes_par_saison != config.NB_TEAMS]

    if len(saisons_incorrectes) > 0:
        raise ValueError(
            f"Silver : nombre d'équipes incorrect pour les saisons {list(saisons_incorrectes.index)}"
        )

    print("Silver : contrôles OK")


# ------------------------------------------------------------
# Écriture
# ------------------------------------------------------------

def save_silver(data, path):
    """Enregistre le silver en CSV (crée le dossier s'il n'existe pas)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    data.to_csv(path, index=False)


# ------------------------------------------------------------
# Étape complète
# ------------------------------------------------------------

def run_silver():
    """Enchaîne toutes les étapes du silver."""
    print("Silver : chargement du raw")
    data = load_raw_scores(config.RAW_SCORES_FILE)

    silver_data = filter_final_games(data)
    silver_data = harmonize_team_codes(silver_data)
    silver_data = convert_scores_to_int(silver_data)

    check_silver(silver_data)
    save_silver(silver_data, config.SILVER_FILE)

    print(f"Silver : {len(silver_data)} matchs enregistrés dans {config.SILVER_FILE}")
    return silver_data


# Ce bloc ne s'exécute que si on lance ce fichier directement
if __name__ == "__main__":
    run_silver()