import pandas as pd

from nfl_pipeline import config


# ------------------------------------------------------------
# Lecture
# ------------------------------------------------------------

def load_raw_schedules(path):
    """Charge le calendrier raw (nflverse)."""
    return pd.read_csv(path)


# ------------------------------------------------------------
# Transformations
# ------------------------------------------------------------

def select_and_rename_columns(data):
    """Garde les colonnes utiles et les renomme au format du projet (PascalCase)."""
    silver_data = data[
        [
            "game_id",
            "season",
            "game_type",
            "week",
            "gameday",
            "gametime",
            "away_team",
            "away_score",
            "home_team",
            "home_score",
            "stadium",
            "location"
        ]
    ].rename(
        columns={
            "game_id": "GameId",        # identifiant unique du match
            "season": "Season",
            "game_type": "GameType",    # REG (saison régulière), WC, DIV, CON, SB (playoffs)
            "week": "Week",             # numéro de semaine (entier)
            "gameday": "GameDate",      # date du match (AAAA-MM-JJ)
            "gametime": "GameTime",     # heure de la côte Est des États-Unis
            "away_team": "AwayTeam",
            "away_score": "AwayScore",
            "home_team": "HomeTeam",
            "home_score": "HomeScore",
            "stadium": "Stadium",
            "location": "Site"
        }
    )
    return silver_data


def filter_seasons(data):
    """Garde les saisons à partir de FIRST_SEASON."""
    return data[data["Season"] >= config.FIRST_SEASON].copy()


def add_is_played(data):
    data["IsPlayed"] = data["AwayScore"].notna() & data["HomeScore"].notna()
    return data


def add_is_neutral_site(data):
    # nflverse indique "Neutral" pour les matchs joués hors du stade de l'équipe à domicile (Londres, Super Bowl...)
    data["IsNeutralSite"] = data["Site"] == "Neutral"
    return data.drop(columns=["Site"])


def harmonize_team_codes(data):
    """Remplace les anciens codes d'équipe par le code franchise actuel."""
    for col in ["AwayTeam", "HomeTeam"]:
        data[col] = data[col].replace(config.TEAM_MAPPING)
    return data


def convert_scores_to_int(data):
    # Int64 (avec majuscule) accepte les valeurs vides des matchs à venir
    return data.astype({"AwayScore": "Int64", "HomeScore": "Int64"})


# ------------------------------------------------------------
# Contrôles qualité
# ------------------------------------------------------------

def check_silver(data):
    """Vérifie la qualité du silver. Arrête le pipeline si un contrôle échoue."""

    colonnes_obligatoires = ["GameId", "Season", "GameType", "Week", "GameDate", "AwayTeam", "HomeTeam"]

    # Contrôle 1 : aucune valeur manquante
    if data[colonnes_obligatoires].isna().sum().sum() > 0:
        raise ValueError("Silver : valeurs manquantes détectées")

    # Contrôle 2 : chaque match n'apparaît qu'une fois
    if not data["GameId"].is_unique:
        raise ValueError("Silver : GameId en double")

    # Contrôle 3 : aucun ancien code d'équipe ne doit subsister
    anciens_codes = list(config.TEAM_MAPPING.keys())
    if data[["AwayTeam", "HomeTeam"]].isin(anciens_codes).any().any():
        raise ValueError("Silver : d'anciens codes d'équipe subsistent")

    # Contrôle 4 : 32 équipes par saison
    equipes = pd.concat([
        data[["Season", "AwayTeam"]].rename(columns={"AwayTeam": "Team"}),
        data[["Season", "HomeTeam"]].rename(columns={"HomeTeam": "Team"}),
    ])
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
    data = load_raw_schedules(config.RAW_SCHEDULES_FILE)

    silver_data = select_and_rename_columns(data)
    silver_data = filter_seasons(silver_data)
    silver_data = add_is_played(silver_data)
    silver_data = add_is_neutral_site(silver_data)
    silver_data = harmonize_team_codes(silver_data)
    silver_data = convert_scores_to_int(silver_data)

    check_silver(silver_data)
    save_silver(silver_data, config.SILVER_FILE)

    nb_joues = silver_data["IsPlayed"].sum()
    print(
        f"Silver : {len(silver_data)} matchs ({nb_joues} joués, "
        f"{len(silver_data) - nb_joues} à venir) enregistrés dans {config.SILVER_FILE}"
    )
    return silver_data


# Ce bloc ne s'exécute que si on lance ce fichier directement
if __name__ == "__main__":
    run_silver()