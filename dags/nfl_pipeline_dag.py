from datetime import datetime, timedelta

from airflow.sdk import DAG
from airflow.providers.standard.operators.python import PythonOperator

from nfl_pipeline.extract import run_extract
from nfl_pipeline.silver import run_silver
from nfl_pipeline.gold import run_gold, run_games
from nfl_pipeline.dim_team import run_dim_team


# Réglages appliqués à toutes les tâches du DAG
default_args = {
    "retries": 2,                          # en cas d'échec, réessayer 2 fois
    "retry_delay": timedelta(minutes=5),   # en attendant 5 minutes entre deux essais
}


with DAG(
    dag_id="nfl_pipeline",                 # nom affiché dans l'interface
    description="Pipeline NFL : nflverse -> raw -> silver -> gold",
    schedule="0 10 * * 2",                 # chaque mardi à 10 h (UTC)
    start_date=datetime(2026, 11, 1),      # date à partir de laquelle le DAG existe
    catchup=False,                         # ne pas rattraper les exécutions passées
    default_args=default_args,
    tags=["nfl"],
) as dag:

    # Une tâche par étape : chacune appelle une fonctions
    extract = PythonOperator(task_id="extract", python_callable=run_extract)
    silver = PythonOperator(task_id="silver", python_callable=run_silver)
    gold = PythonOperator(task_id="gold", python_callable=run_gold)
    games = PythonOperator(task_id="games", python_callable=run_games)
    dim_team = PythonOperator(task_id="dim_team", python_callable=run_dim_team)

    # Dépendances : extract, puis silver, puis gold et games, puis dim_team après gold
    extract >> silver >> [gold, games]
    gold >> dim_team