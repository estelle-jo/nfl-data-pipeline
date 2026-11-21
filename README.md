# NFL Data Pipeline

[![CI](https://github.com/christal04/nfl-data-pipeline/actions/workflows/ci.yml/badge.svg)](https://github.com/christal04/nfl-data-pipeline/actions/workflows/ci.yml)

Pipeline de données sur les matchs de saison régulière de la NFL (2010-2026) : extraction automatique, nettoyage, modélisation et agrégation des statistiques par équipe, orchestration avec Airflow, et dashboard Power BI.

## Architecture

Le pipeline suit une architecture en couches (raw → silver → gold) :

| Couche | Contenu | Fichiers |
|---|---|---|
| raw | Données sources nflverse, sans modification (matchs joués et à venir, depuis 1999) | `nflverse_schedules.csv`, `nflverse_teams.csv` |
| silver | Matchs joués depuis 2010 (saison régulière et playoffs), colonnes renommées, codes d'équipe harmonisés | `nfl_matches_final.csv` |
| gold | Statistiques par équipe et par saison, dimension équipe | `team_stats.csv`, `dim_team.csv` |

Le gold suit un schéma en étoile :
- `team_stats` (faits) : une ligne par équipe et par saison (victoires, défaites, nuls, points marqués et encaissés, différence de points)
- `dim_team` (dimension) : une ligne par franchise (nom, localisation, conférence, division, couleurs, logo)

Le pipeline est orchestré par Airflow, avec un DAG de quatre tâches :

```
extract  →  silver  →  gold  →  dim_team
```

## Structure du projet

```
nfl-data-pipeline/
├── .github/workflows/      # CI (GitHub Actions)
├── data/                   # raw (versionné), silver et gold (générés)
├── nfl_pipeline/           # code du pipeline
│   ├── config.py           # chemins et règles métier
│   ├── extract.py          # nflverse -> raw
│   ├── silver.py           # raw -> silver
│   ├── gold.py             # silver -> gold (team_stats)
│   ├── dim_team.py         # nflverse -> gold (dim_team)
│   └── pipeline.py         # lancement sans Airflow
├── dags/                   # DAG Airflow
├── tests/                  # tests unitaires
├── dashboard/              # dashboard Power BI
├── exploration/            # notebooks de la première version
├── Dockerfile              # image Airflow + bibliothèques du projet
├── docker-compose.yaml     # lancement d'Airflow
├── requirements.txt        # bibliothèques du pipeline
├── requirements-dev.txt    # outils de développement (pytest, ruff)
└── pytest.ini              # configuration de pytest
```

## Installation

Prérequis : Python 3.10 ou plus récent, une connexion internet, et [Docker Desktop](https://www.docker.com/products/docker-desktop/) pour l'orchestration.

```
git clone https://github.com/christal04/nfl-data-pipeline.git
cd nfl-data-pipeline
python -m venv .venv
.venv\Scripts\Activate.ps1        # Windows
# source .venv/bin/activate       # macOS / Linux
pip install -r requirements.txt -r requirements-dev.txt
```

## Utilisation

### Lancement manuel

```
python -m nfl_pipeline.pipeline
```

Chaque étape peut aussi être lancée seule, par exemple `python -m nfl_pipeline.silver`.

Chaque étape contrôle la qualité des données (32 équipes par saison, identifiant de match unique, victoires = défaites, somme des différences de points nulle par saison…) et arrête le pipeline en cas d'anomalie.

### Tests et qualité du code

```
python -m pytest -v
ruff check nfl_pipeline tests dags --select E4,E7,E9,F
```

Ces deux vérifications sont lancées par GitHub Actions à chaque push sur `main` et à chaque Pull Request.

## Orchestration avec Airflow

Le DAG `nfl_pipeline` tourne chaque mardi à 10 h (UTC), après les derniers matchs de la semaine.

```
docker compose up -d --build
```

Interface : http://localhost:8080. Le DAG peut aussi être lancé manuellement avec **Trigger**.

| Action | Commande |
|---|---|
| Arrêter (historique conservé) | `docker compose stop` |
| Relancer | `docker compose start` |
| Logs | `docker compose logs -f airflow` |
| Reconstruire après modification de `requirements.txt` | `docker compose up -d --build` |
| Tout supprimer (historique perdu, données conservées) | `docker compose down` |

Choix de configuration :
- Airflow 3.4 en mode standalone : un seul conteneur, base SQLite. Suffisant pour un usage local ; en production, on séparerait les services et on utiliserait PostgreSQL.
- Le code et les données sont montés en volumes : Airflow écrit directement dans `data/`, que lit Power BI.
- Chaque tâche est relancée jusqu'à 2 fois en cas d'échec. Les tâches sont idempotentes (chargement complet), donc une nouvelle tentative ne crée pas de doublons.
- Si une tâche échoue, les suivantes ne sont pas lancées.
- L'interface est accessible sans identifiant : à réserver à un usage local.

## Mise à jour des données

À chaque exécution, le calendrier complet est retéléchargé et toutes les couches sont recalculées. Les matchs ajoutés ou reportés et les scores corrigés sont donc pris en compte automatiquement.

Avant de remplacer le raw existant :
- chaque match déjà joué doit être présent dans la nouvelle version, sinon le pipeline s'arrête et l'ancien fichier est conservé ;
- les scores modifiés sont signalés ;
- l'ancien raw est archivé en Parquet dans `data/raw/archive/`, uniquement si le contenu a changé ;
- les archives de plus de 30 jours sont supprimées, en gardant toujours les 3 plus récentes.

## Dashboard

`dashboard/dashboard_NFL.pbix` s'ouvre avec Power BI Desktop (Windows) et lit les fichiers de `data/gold/`. Lancer le pipeline, puis cliquer sur **Actualiser**. Au premier lancement, mettre à jour le chemin des sources (Accueil → Transformer les données → Paramètres de la source de données).

## Décisions métier

- Saison régulière uniquement : les playoffs sont exclus pour comparer les équipes sur le même nombre de matchs.
- Matchs joués uniquement : les matchs à venir restent dans le raw mais sont exclus du silver.
- Saisons à partir de 2010 : avant 2002, la NFL ne comptait que 31 équipes.
- Franchises regroupées sous leur code actuel : STL → LAR, SD → LAC, OAK → LV. Harmonisation entre sources : LA → LAR, AZ → ARI, JAC → JAX.
- Matchs nuls comptés à part (colonne `Ties`) : 14 sur la période.

## Particularités des données

- 16 matchs par équipe jusqu'en 2020, 17 depuis 2021.
- 2022 : BUF et CIN n'ont joué que 16 matchs. Leur match de la semaine 17 a été annulé après l'arrêt cardiaque de Damar Hamlin.
- 2017 : le match MIA–TB, reporté à cause de l'ouragan Irma, apparaît en semaine 11.
- 2026 : saison en cours, statistiques partielles.

## Historique de la source

La première version utilisait un [dataset Kaggle](https://www.kaggle.com/datasets/keonim/nfl-game-scores-dataset-2017-2023/data), remplacé par nflverse (plus à jour, sans clé d'API). Les statistiques 2010-2025 sont identiques entre les deux sources (`exploration/verification_migration.ipynb`).

## Sources

- Calendrier, scores et équipes : [nflverse](https://github.com/nflverse), via `nflreadpy`

Les logos sont des marques déposées de la NFL et de ses franchises, utilisés à titre illustratif.

## Évolutions prévues

- Assistant conversationnel pour interroger les statistiques