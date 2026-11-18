import nflreadpy as nfl
import pandas as pd

from nfl_pipeline import config


# ------------------------------------------------------------
# Extraction
# ------------------------------------------------------------

def extract_teams(path):
    """Télécharge la table des équipes depuis nflverse et la sauvegarde dans raw."""
    # nflreadpy renvoie un DataFrame polars : .to_pandas() le convertit (nécessite pyarrow)
    teams_raw = nfl.load_teams().to_pandas()

    path.parent.mkdir(parents=True, exist_ok=True)
    teams_raw.to_csv(path, index=False)
    return teams_raw


# ------------------------------------------------------------
# Lecture
# ------------------------------------------------------------

def load_raw_teams(path):
    """Charge la table des équipes sauvegardée dans raw."""
    return pd.read_csv(path)


# ------------------------------------------------------------
# Transformations
# ------------------------------------------------------------

def select_columns(teams_raw):
    """Garde les colonnes utiles et les renomme (même convention que team_stats)."""
    dim_team = teams_raw[
        [
            "team_abbr",
            "team_name",
            "team_nick",
            "team_conf",
            "team_division",
            "team_color",
            "team_color2",
            "team_logo_espn",
        ]
    ].rename(
        columns={
            "team_abbr": "Team",              # clé de jointure avec team_stats
            "team_name": "TeamName",          # ex. "New England Patriots"
            "team_nick": "TeamNick",          # ex. "Patriots"
            "team_conf": "Conference",        # AFC ou NFC
            "team_division": "Division",      # ex. "AFC East"
            "team_color": "PrimaryColor",     # couleur principale
            "team_color2": "SecondaryColor",  # couleur secondaire
            "team_logo_espn": "LogoURL",      # URL du logo
        }
    )
    return dim_team


def filter_teams(dim_team, codes_team_stats):
    """Garde uniquement les codes présents dans team_stats.

    Élimine les anciennes franchises (OAK, SD, STL) et le doublon des Rams (LA).
    """
    dim_team = dim_team[dim_team["Team"].isin(codes_team_stats)].copy()
    return dim_team


def add_location(dim_team):
    """Ajoute la localisation : nom complet sans le surnom.

    ex. "New England Patriots" sans "Patriots" -> "New England"
    """
    dim_team["Location"] = [
        nom.removesuffix(surnom).strip()
        for nom, surnom in zip(dim_team["TeamName"], dim_team["TeamNick"])
    ]
    return dim_team


def order_columns(dim_team):
    """Réorganise les colonnes et trie par code équipe."""
    dim_team = (
        dim_team[
            [
                "Team",
                "TeamName",
                "TeamNick",
                "Location",
                "Conference",
                "Division",
                "PrimaryColor",
                "SecondaryColor",
                "LogoURL",
            ]
        ]
        .sort_values("Team")
        .reset_index(drop=True)
    )
    return dim_team


# ------------------------------------------------------------
# Contrôles qualité
# ------------------------------------------------------------

def check_dim_team(dim_team, codes_team_stats):
    """Vérifie la dimension équipe. Arrête le pipeline si un contrôle échoue."""

    # Contrôle 1 : exactement 32 équipes
    if len(dim_team) != config.NB_TEAMS:
        raise ValueError(f"dim_team : {len(dim_team)} équipes au lieu de {config.NB_TEAMS}")

    # Contrôle 2 : une seule ligne par code
    if not dim_team["Team"].is_unique:
        raise ValueError("dim_team : codes d'équipe en double")

    # Contrôle 3 : intégrité référentielle, chaque équipe de team_stats existe dans dim_team
    codes_manquants = set(codes_team_stats) - set(dim_team["Team"])
    if len(codes_manquants) > 0:
        raise ValueError(f"dim_team : équipes de team_stats sans correspondance : {codes_manquants}")

    # Contrôle 4 : aucune valeur manquante
    if dim_team.isna().sum().sum() > 0:
        raise ValueError("dim_team : valeurs manquantes détectées")

    print("dim_team : contrôles OK")


# ------------------------------------------------------------
# Écriture
# ------------------------------------------------------------

def save_dim_team(dim_team, path):
    """Enregistre la dimension en CSV (crée le dossier s'il n'existe pas)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    dim_team.to_csv(path, index=False)


# ------------------------------------------------------------
# Étape complète
# ------------------------------------------------------------

def run_dim_team():
    """Enchaîne toutes les étapes de la dimension équipe."""
    print("dim_team : téléchargement des équipes depuis nflverse")
    extract_teams(config.RAW_TEAMS_FILE)
    teams_raw = load_raw_teams(config.RAW_TEAMS_FILE)

    # Codes présents dans team_stats (le gold doit avoir été produit avant)
    team_stats = pd.read_csv(config.TEAM_STATS_FILE)
    codes_team_stats = team_stats["Team"].unique()

    dim_team = select_columns(teams_raw)
    dim_team = filter_teams(dim_team, codes_team_stats)
    dim_team = add_location(dim_team)
    dim_team = order_columns(dim_team)

    check_dim_team(dim_team, codes_team_stats)
    save_dim_team(dim_team, config.DIM_TEAM_FILE)

    print(f"dim_team : {len(dim_team)} équipes enregistrées dans {config.DIM_TEAM_FILE}")
    return dim_team


# Ce bloc ne s'exécute que si on lance ce fichier directement
if __name__ == "__main__":
    run_dim_team()