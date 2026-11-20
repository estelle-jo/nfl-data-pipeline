from datetime import datetime, timedelta

import nflreadpy as nfl
import pandas as pd

from nfl_pipeline import config


# ------------------------------------------------------------
# Téléchargement
# ------------------------------------------------------------

def download_schedules():
    """Télécharge le calendrier complet depuis nflverse (matchs joués et à venir)."""
    # nflreadpy renvoie un DataFrame polars : .to_pandas() le convertit (nécessite pyarrow)
    return nfl.load_schedules().to_pandas()


def get_played_games(data):
    """Garde uniquement les matchs joués (les deux scores sont renseignés)."""
    return data[data["home_score"].notna() & data["away_score"].notna()]


# ------------------------------------------------------------
# Contrôles qualité
# ------------------------------------------------------------

def check_new_schedules(new_data):
    """Vérifie le fichier téléchargé, seul, avant toute comparaison."""

    # Contrôle 1 : le fichier n'est pas vide
    if len(new_data) == 0:
        raise ValueError("Extract : le fichier téléchargé est vide")

    # Contrôle 2 : toutes les colonnes indispensables sont présentes
    colonnes_manquantes = set(config.RAW_SCHEDULES_COLUMNS) - set(new_data.columns)
    if len(colonnes_manquantes) > 0:
        raise ValueError(f"Extract : colonnes manquantes : {colonnes_manquantes}")

    # Contrôle 3 : chaque match n'apparaît qu'une fois
    if not new_data["game_id"].is_unique:
        raise ValueError("Extract : game_id en double dans le fichier téléchargé")

    print(
        f"Extract : nouveau fichier OK ({len(new_data)} matchs, "
        f"saisons {new_data['season'].min()} à {new_data['season'].max()})"
    )


def check_no_data_loss(old_data, new_data):
    """Compare l'ancien et le nouveau fichier : aucun match joué ne doit disparaître."""
    old_played = get_played_games(old_data)
    new_played = get_played_games(new_data)

    # Contrôle 1 : chaque match joué de l'ancien fichier existe toujours, avec un score
    matchs_disparus = set(old_played["game_id"]) - set(new_played["game_id"])
    if len(matchs_disparus) > 0:
        exemples = sorted(matchs_disparus)[:10]
        raise ValueError(
            f"Extract : {len(matchs_disparus)} matchs joués ont disparu, par exemple : {exemples}"
        )

    # Contrôle 2 : le nombre de matchs joués ne diminue pas
    if len(new_played) < len(old_played):
        raise ValueError(
            f"Extract : le nombre de matchs joués a diminué ({len(old_played)} -> {len(new_played)})"
        )

    # Information : scores modifiés (corrections possibles par la NFL, on ne bloque pas)
    comparaison = old_played[["game_id", "away_score", "home_score"]].merge(
        new_played[["game_id", "away_score", "home_score"]],
        on="game_id",
        suffixes=("_old", "_new"),
    )
    scores_modifies = comparaison[
        (comparaison["away_score_old"] != comparaison["away_score_new"])
        | (comparaison["home_score_old"] != comparaison["home_score_new"])
    ]
    if len(scores_modifies) > 0:
        print(
            f"Extract : attention, {len(scores_modifies)} scores modifiés : "
            f"{list(scores_modifies['game_id'])}"
        )

    nouveaux_matchs = len(new_played) - len(old_played)
    print(f"Extract : aucune perte de données ({nouveaux_matchs} nouveaux matchs joués)")


def has_changed(new_data, path):
    """Indique si le nouveau calendrier est différent du raw actuel."""
    ancien_contenu = path.read_text(encoding="utf-8")
    # lineterminator="\n" : évite une fausse différence due aux fins de ligne de Windows
    nouveau_contenu = new_data.to_csv(index=False, lineterminator="\n")
    return ancien_contenu != nouveau_contenu


# ------------------------------------------------------------
# Archivage et rétention
# ------------------------------------------------------------

def archive_raw(path):
    """Copie le raw actuel dans les archives, au format Parquet, avec la date dans le nom."""
    config.ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)

    horodatage = datetime.now().strftime("%Y-%m-%d_%H%M")
    chemin_archive = config.ARCHIVE_DIR / f"{config.ARCHIVE_PREFIX}{horodatage}.parquet"

    old_data = pd.read_csv(path)
    old_data.to_parquet(chemin_archive, index=False)
    print(f"Extract : ancien fichier archivé dans {chemin_archive.name}")


def apply_retention():
    """Supprime les archives de plus de N jours, en gardant toujours les plus récentes."""
    # Tri par nom = tri par date, grâce au format AAAA-MM-JJ_HHMM
    archives = sorted(config.ARCHIVE_DIR.glob(f"{config.ARCHIVE_PREFIX}*.parquet"))

    # Les dernières archives sont protégées : on ne regarde que les autres
    archives_candidates = archives[:-config.ARCHIVE_MIN_KEEP]

    date_limite = datetime.now() - timedelta(days=config.ARCHIVE_RETENTION_DAYS)

    for archive in archives_candidates:
        # Date lue dans le nom du fichier, ex. "2026-11-18_1430"
        date_texte = archive.stem.removeprefix(config.ARCHIVE_PREFIX)
        date_archive = datetime.strptime(date_texte, "%Y-%m-%d_%H%M")

        if date_archive < date_limite:
            archive.unlink()
            print(
                f"Extract : archive supprimée (plus de {config.ARCHIVE_RETENTION_DAYS} jours) : "
                f"{archive.name}"
            )


# ------------------------------------------------------------
# Écriture
# ------------------------------------------------------------

def save_raw(new_data, path):
    """Enregistre le calendrier dans raw (crée le dossier s'il n'existe pas)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    new_data.to_csv(path, index=False)


# ------------------------------------------------------------
# Étape complète
# ------------------------------------------------------------

def run_extract():
    """Télécharge, contrôle, archive l'ancien raw puis enregistre le nouveau."""
    print("Extract : téléchargement du calendrier depuis nflverse")
    new_data = download_schedules()
    check_new_schedules(new_data)

    chemin_raw = config.RAW_SCHEDULES_FILE

    # Cas 1 : premier lancement, rien à comparer ni à archiver
    if not chemin_raw.exists():
        print("Extract : premier lancement, aucun ancien fichier à comparer")
        save_raw(new_data, chemin_raw)
        print(f"Extract : fichier enregistré dans {chemin_raw}")
        return

    # Cas 2 : rien n'a changé (ex. intersaison), on ne touche à rien
    if not has_changed(new_data, chemin_raw):
        print("Extract : aucune modification depuis la dernière exécution, rien à faire")
        return

    # Cas 3 : le calendrier a changé -> contrôle, archive, puis écriture
    old_data = pd.read_csv(chemin_raw)
    check_no_data_loss(old_data, new_data)  # s'arrête ici en cas de perte de données
    archive_raw(chemin_raw)
    save_raw(new_data, chemin_raw)
    apply_retention()
    print(f"Extract : fichier enregistré dans {chemin_raw}")


# Ce bloc ne s'exécute que si on lance ce fichier directement
if __name__ == "__main__":
    run_extract()