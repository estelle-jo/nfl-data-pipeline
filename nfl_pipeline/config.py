from pathlib import Path

# ------------------------------------------------------------
# Chemins du projet
# ------------------------------------------------------------

# Racine du projet, calculée à partir de l'emplacement de ce fichier :
# config.py est dans nfl_pipeline/, donc la racine est le dossier parent
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Dossiers de données
DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
SILVER_DIR = DATA_DIR / "silver"
GOLD_DIR = DATA_DIR / "gold"

# Fichiers
#RAW_SCORES_FILE = RAW_DIR / "2010-2026_scores.csv"
RAW_TEAMS_FILE = RAW_DIR / "nflverse_teams.csv"
SILVER_FILE = SILVER_DIR / "nfl_matches_final.csv"
TEAM_STATS_FILE = GOLD_DIR / "team_stats.csv"
DIM_TEAM_FILE = GOLD_DIR / "dim_team.csv"

# ------------------------------------------------------------
# Règles métier
# ------------------------------------------------------------

# Harmonisation des codes d'équipe (code source -> code franchise actuel)
TEAM_MAPPING = {
    # Changements de convention entre sources
    "AZ": "ARI",   # Arizona Cardinals (ancienne source)
    "JAC": "JAX",  # Jacksonville Jaguars (ancienne source)
    "LA": "LAR",   # Los Angeles Rams : code utilisé par nflverse
    # Déménagements de franchise
    "STL": "LAR",  # Rams : St. Louis -> Los Angeles (2016)
    "SD": "LAC",   # Chargers : San Diego -> Los Angeles (2017)
    "OAK": "LV",   # Raiders : Oakland -> Las Vegas (2020)
}

# Nombre de franchises NFL
NB_TEAMS = 32

# Première saison analysée (nflverse remonte à 1999)
FIRST_SEASON = 2010

# ------------------------------------------------------------
# Source nflverse : calendrier et scores
# ------------------------------------------------------------

# Fichier raw du calendrier (tous les matchs, joués et à venir)
RAW_SCHEDULES_FILE = RAW_DIR / "nflverse_schedules.csv"

# Colonnes indispensables dans le fichier téléchargé
RAW_SCHEDULES_COLUMNS = [
    "game_id",
    "season",
    "game_type",
    "week",
    "gameday",
    "away_team",
    "away_score",
    "home_team",
    "home_score",
]

# ------------------------------------------------------------
# Archivage du raw
# ------------------------------------------------------------

ARCHIVE_DIR = RAW_DIR / "archive"
ARCHIVE_PREFIX = "nflverse_schedules_"

# Rétention : supprimer les archives de plus de 30 jours...
ARCHIVE_RETENTION_DAYS = 30
# ...sauf les 3 plus récentes, toujours conservées
ARCHIVE_MIN_KEEP = 3