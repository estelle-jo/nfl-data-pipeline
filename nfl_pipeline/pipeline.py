from nfl_pipeline.extract import run_extract
from nfl_pipeline.silver import run_silver
from nfl_pipeline.gold import run_gold, run_games
from nfl_pipeline.dim_team import run_dim_team


def run_pipeline():
    """Lance toutes les étapes du pipeline, dans l'ordre."""
    print("===== Début du pipeline NFL =====")

    run_extract()   # nflverse -> raw (calendrier)
    run_silver()    # raw -> silver
    run_gold()      # silver -> gold (team_stats)
    run_games()
    run_dim_team()  # nflverse -> raw -> gold (dim_team), a besoin de team_stats

    print("===== Pipeline terminé avec succès =====")


# Ce bloc ne s'exécute que si on lance ce fichier directement
if __name__ == "__main__":
    run_pipeline()