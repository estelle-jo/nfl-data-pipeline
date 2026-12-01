import numpy as np
import pandas as pd

from nfl_pipeline import config


# ------------------------------------------------------------
# Lecture
# ------------------------------------------------------------

def load_silver(path):
    """Charge le fichier silver des matchs (joués et à venir)."""
    return pd.read_csv(path)


# ------------------------------------------------------------
# Transformations
# ------------------------------------------------------------

def filter_regular_season(data):
    """Garde uniquement la saison régulière (GameType = REG)."""
    regular_season = data[data["GameType"] == "REG"].copy()
    return regular_season


def filter_played_games(data):
    played = data[data["IsPlayed"]].copy()
    # À la relecture du CSV, les scores vides repassent en float : on revient aux entiers
    played = played.astype({"AwayScore": "int64", "HomeScore": "int64"})
    return played

def build_team_games(data):
    """Passe d'une ligne par match à une ligne par équipe et par match.

    Chaque match devient deux lignes : une vue extérieur et une vue domicile.
    """
    # Vue "extérieur" : l'équipe visiteuse devient Team
    away = data[["Season", "Week", "AwayTeam", "HomeTeam", "AwayScore", "HomeScore"]].rename(
        columns={
            "AwayTeam": "Team",
            "HomeTeam": "Opponent",
            "AwayScore": "PointsFor",
            "HomeScore": "PointsAgainst",
        }
    )
    away["Location"] = "Away"

    # Vue "domicile" : l'équipe qui reçoit devient Team
    home = data[["Season", "Week", "HomeTeam", "AwayTeam", "HomeScore", "AwayScore"]].rename(
        columns={
            "HomeTeam": "Team",
            "AwayTeam": "Opponent",
            "HomeScore": "PointsFor",
            "AwayScore": "PointsAgainst",
        }
    )
    home["Location"] = "Home"

    # Empilement des deux vues
    team_games = pd.concat([away, home], ignore_index=True)
    return team_games


def add_result(team_games):
    """Ajoute le résultat du point de vue de Team : W (victoire), L (défaite), T (nul)."""
    team_games["Result"] = np.select(
        [
            team_games["PointsFor"] > team_games["PointsAgainst"],
            team_games["PointsFor"] < team_games["PointsAgainst"],
        ],
        ["W", "L"],
        default="T",
    )
    return team_games


def aggregate_team_stats(team_games):
    """Agrège les matchs au grain Season x Team."""
    # Indicateurs 0/1 : leur somme donne Wins, Losses et Ties
    team_games["Win"] = (team_games["Result"] == "W").astype(int)
    team_games["Loss"] = (team_games["Result"] == "L").astype(int)
    team_games["Tie"] = (team_games["Result"] == "T").astype(int)

    team_stats = team_games.groupby(["Season", "Team"], as_index=False).agg(
        Games=("Result", "size"),
        Wins=("Win", "sum"),
        Losses=("Loss", "sum"),
        Ties=("Tie", "sum"),
        PointsFor=("PointsFor", "sum"),
        PointsAgainst=("PointsAgainst", "sum"),
    )

    # Différence de points, calculée après l'agrégation
    team_stats["PointDifferential"] = team_stats["PointsFor"] - team_stats["PointsAgainst"]
    return team_stats


# ------------------------------------------------------------
# Contrôles qualité
# ------------------------------------------------------------

def check_gold(team_stats):
    """Vérifie la cohérence de team_stats. Arrête le pipeline si un contrôle échoue."""

    # Contrôle 1 : une ligne par équipe et par saison
    nb_saisons = team_stats["Season"].nunique()
    nb_lignes_attendu = config.NB_TEAMS * nb_saisons
    if len(team_stats) != nb_lignes_attendu:
        raise ValueError(f"Gold : {len(team_stats)} lignes au lieu de {nb_lignes_attendu}")

    # Contrôle 2 : Wins + Losses + Ties = Games sur chaque ligne
    total = team_stats["Wins"] + team_stats["Losses"] + team_stats["Ties"]
    if not (total == team_stats["Games"]).all():
        raise ValueError("Gold : Wins + Losses + Ties différent de Games")

    # Contrôle 3 : chaque victoire correspond à une défaite
    if team_stats["Wins"].sum() != team_stats["Losses"].sum():
        raise ValueError("Gold : le total des victoires est différent du total des défaites")

    # Contrôle 4 : sur une saison, la somme des différences de points vaut 0
    diff_par_saison = team_stats.groupby("Season")["PointDifferential"].sum()
    if (diff_par_saison != 0).any():
        raise ValueError("Gold : la somme des différences de points n'est pas nulle sur une saison")

    print("Gold : contrôles OK")


# ------------------------------------------------------------
# Écriture
# ------------------------------------------------------------

def save_gold(data, path):
    """Enregistre une table gold en CSV (crée le dossier s'il n'existe pas)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    data.to_csv(path, index=False)


# ------------------------------------------------------------
# Étape complète
# ------------------------------------------------------------

def run_gold():
    """Enchaîne toutes les étapes du gold."""
    print("Gold : chargement du silver")
    data = load_silver(config.SILVER_FILE)

    regular_season = filter_regular_season(data)
    regular_season = filter_played_games(regular_season)
    team_games = build_team_games(regular_season)
    team_games = add_result(team_games)
    team_stats = aggregate_team_stats(team_games)

    check_gold(team_stats)
    save_gold(team_stats, config.TEAM_STATS_FILE)

    print(f"Gold : {len(team_stats)} lignes enregistrées dans {config.TEAM_STATS_FILE}")
    return team_stats


def build_games(data):
    games = data[
        ["GameId", "Season", "GameType", "Week", "GameDate", "GameTime",
         "AwayTeam", "AwayScore", "HomeTeam", "HomeScore", "Stadium", "IsNeutralSite", "IsPlayed"]
    ]
    games = games.sort_values(["GameDate", "GameTime", "GameId"]).reset_index(drop=True)
    return games


def add_paris_time(games):
    heure_new_york = pd.to_datetime(games["GameDate"] + " " + games["GameTime"]).dt.tz_localize("America/New_York")
    heure_paris = heure_new_york.dt.tz_convert("Europe/Paris")
    games["GameDateParis"] = heure_paris.dt.strftime("%Y-%m-%d")
    games["GameTimeParis"] = heure_paris.dt.strftime("%H:%M")
    return games

def check_games(games):
    if not games["GameId"].is_unique:
        raise ValueError("Games : GameId en double")

    joues = games[games["IsPlayed"]]
    if joues[["AwayScore", "HomeScore"]].isna().any().any():
        raise ValueError("Games : un match joué n'a pas de score")

    a_venir = games[~games["IsPlayed"]]
    if a_venir[["AwayScore", "HomeScore"]].notna().any().any():
        raise ValueError("Games : un match à venir a un score")

    print("Games : contrôles OK")


def run_games():
    print("Games : chargement du silver")
    data = load_silver(config.SILVER_FILE)

    games = build_games(data)
    games = add_paris_time(games)

    check_games(games)
    save_gold(games, config.GAMES_FILE)

    print(f"Games : {len(games)} matchs enregistrés dans {config.GAMES_FILE}")
    return games

# Ce bloc ne s'exécute que si on lance ce fichier directement
if __name__ == "__main__":
    run_gold()
    run_games()