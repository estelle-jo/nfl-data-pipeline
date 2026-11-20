# NFL Data Pipeline

Pipeline de données sur les matchs de saison régulière de la NFL (2010-2026) : extraction automatique, nettoyage, modélisation et agrégation des statistiques par équipe, orchestration avec Airflow, et dashboard Power BI.

## Architecture

Le pipeline suit une architecture en couches (raw → silver → gold) :

| Couche | Contenu | Fichier |
|---|---|---|
| **raw** | Données sources téléchargées depuis nflverse, sans modification (matchs joués et à venir, depuis 1999) | `nflverse_schedules.csv`, `nflverse_teams.csv` |
| **silver** | Matchs joués depuis 2010 (saison régulière et playoffs), colonnes renommées, codes d'équipe harmonisés, scores en entiers | `nfl_matches_final.csv` |
| **gold** | Statistiques par équipe et par saison, dimension équipe | `team_stats.csv`, `dim_team.csv` |

Le gold suit un **schéma en étoile** :
- `team_stats` (table de faits) : une ligne par équipe et par saison (victoires, défaites, nuls, points marqués et encaissés, différence de points)
- `dim_team` (dimension) : une ligne par franchise (nom, localisation, conférence, division, couleurs, logo)

Le pipeline est orchestré par **Airflow**, sous la forme d'un DAG de quatre tâches :

```
extract  →  silver  →  gold  →  dim_team
```

## Structure du projet

```
nfl-data-pipeline/
├── data/                   # raw (versionné), silver et gold (générés par le pipeline)
├── nfl_pipeline/           # code du pipeline
│   ├── config.py           # chemins et règles métier
│   ├── extract.py          # nflverse -> raw (calendrier et scores)
│   ├── silver.py           # raw -> silver
│   ├── gold.py             # silver -> gold (team_stats)
│   ├── dim_team.py         # nflverse -> gold (dim_team)
│   └── pipeline.py         # lance toutes les étapes (sans Airflow)
├── dags/
│   └── nfl_pipeline_dag.py # DAG Airflow
├── tests/                  # tests unitaires (pytest)
├── dashboard/              # dashboard Power BI
├── exploration/            # notebooks de la première version (exploration)
├── Dockerfile              # image Airflow + bibliothèques du projet
└── docker-compose.yaml     # lancement d'Airflow
```

## Installation

Prérequis : Python 3.10 ou plus récent, et une connexion internet (téléchargement des données nflverse). Pour l'orchestration : [Docker Desktop](https://www.docker.com/products/docker-desktop/).

```
git clone https://github.com/christal04/nfl-data-pipeline.git
cd nfl-data-pipeline
python -m venv .venv
.venv\Scripts\Activate.ps1        # Windows
# source .venv/bin/activate       # macOS / Linux
pip install -r requirements.txt
```

## Utilisation

### Lancement manuel

Lancer le pipeline complet (depuis la racine du projet) :

```
python -m nfl_pipeline.pipeline
```

Chaque étape peut aussi être lancée seule, par exemple `python -m nfl_pipeline.silver`.

Le pipeline contrôle la qualité des données à chaque étape (32 équipes par saison, identifiant de match unique, victoires = défaites, somme des différences de points nulle par saison…) et s'arrête en cas d'anomalie.

### Tests

```
python -m pytest -v
```

## Orchestration avec Airflow

Airflow lance le pipeline automatiquement **chaque mardi à 10 h (UTC)**, après les derniers matchs de la semaine.

### Démarrer Airflow

Docker Desktop doit être lancé.

```
docker compose up -d --build
```

L'interface est accessible sur **http://localhost:8080**. Le DAG `nfl_pipeline` peut aussi être lancé manuellement avec le bouton **Trigger**.

### Commandes utiles

| Action | Commande |
|---|---|
| Arrêter Airflow (en gardant l'historique) | `docker compose stop` |
| Relancer Airflow | `docker compose start` |
| Consulter les logs | `docker compose logs -f airflow` |
| Reconstruire après une modification de `requirements.txt` | `docker compose up -d --build` |
| Tout supprimer (historique des exécutions perdu, données conservées) | `docker compose down` |

### Choix de configuration

- **Mode standalone** : tous les composants d'Airflow (scheduler, interface web, lecture des DAG) tournent dans un seul conteneur, avec une base SQLite. Configuration légère, adaptée à un usage local. Pour un environnement de production, on utiliserait plusieurs services séparés et une base PostgreSQL.
- **Image personnalisée** : le `Dockerfile` part de l'image officielle `apache/airflow:3.4.0` et y installe les bibliothèques du projet (`requirements.txt`).
- **Volumes** : le code (`nfl_pipeline/`, `dags/`) et les données (`data/`) sont partagés entre la machine et le conteneur. Les fichiers produits par Airflow sont donc directement lisibles par Power BI, et les modifications du code sont prises en compte sans reconstruire l'image.
- **Nouvelles tentatives** : chaque tâche est relancée jusqu'à 2 fois, à 5 minutes d'intervalle, en cas d'échec (coupure réseau passagère, par exemple). Les tâches sont **idempotentes** (chargement complet, fichiers écrasés) : une nouvelle tentative ne crée jamais de doublons.
- **Dépendances** : si une tâche échoue, les suivantes ne sont pas lancées. Un contrôle qualité en échec empêche donc de produire un gold à partir de données incorrectes.
- **Connexion désactivée** : l'interface est accessible sans identifiant, ce qui n'est acceptable que pour un usage local.

## Mise à jour des données

À chaque exécution, le calendrier complet est retéléchargé depuis nflverse et toutes les couches sont recalculées (chargement complet). Les matchs ajoutés, reportés ou les scores corrigés sont donc pris en compte automatiquement.

Avant de remplacer le raw existant :
- **contrôle de non-perte** : chaque match déjà joué doit toujours être présent dans la nouvelle version, sinon le pipeline s'arrête et l'ancien fichier est conservé ; les scores modifiés sont signalés ;
- **archivage** : l'ancien raw est sauvegardé au format Parquet dans `data/raw/archive/` (uniquement si le contenu a changé) ;
- **rétention** : les archives de plus de 30 jours sont supprimées, en conservant toujours les 3 plus récentes.

## Dashboard

Le fichier `dashboard/dashboard_NFL.pbix` s'ouvre avec Power BI Desktop (Windows). Il lit les fichiers de `data/gold/` : lancer le pipeline (manuellement ou avec Airflow) avant de l'ouvrir, puis cliquer sur **Actualiser**. Au premier lancement, mettre à jour le chemin des sources (**Accueil → Transformer les données → Paramètres de la source de données**).

## Décisions métier

- **Saison régulière uniquement** : playoffs exclus des statistiques, pour des résultats comparables entre équipes.
- **Matchs joués uniquement** : les matchs à venir sont conservés dans le raw mais exclus du silver.
- **Saisons à partir de 2010** : entre 1999 et 2001, la NFL ne comptait que 31 équipes (arrivée des Houston Texans en 2002).
- **Franchises unifiées sous leur code actuel** : STL → LAR, SD → LAC, OAK → LV. Harmonisation des conventions entre sources : LA → LAR, AZ → ARI, JAC → JAX.
- **Matchs nuls** : comptés à part (colonne `Ties`), 14 sur la période.

## Particularités des données

- 16 matchs par équipe jusqu'en 2020, 17 depuis 2021.
- **2022** : BUF et CIN n'ont joué que 16 matchs. Leur rencontre de la semaine 17 n'a jamais été jouée (match annulé par la NFL après l'arrêt cardiaque de Damar Hamlin).
- **2017** : le match MIA–TB, reporté à cause de l'ouragan Irma, apparaît en semaine 11, à sa date réelle.
- **2026** : saison en cours, statistiques partielles mises à jour à chaque exécution du pipeline.

## Historique de la source

La première version utilisait un [dataset Kaggle](https://www.kaggle.com/datasets/keonim/nfl-game-scores-dataset-2017-2023/data). La source a été remplacée par nflverse, plus à jour et sans clé d'API. La migration a été validée dans `exploration/verification_migration.ipynb` : les statistiques des saisons 2010 à 2025 sont strictement identiques entre les deux sources.

## Sources

- Calendrier, scores et équipes : [nflverse](https://github.com/nflverse), via la bibliothèque `nflreadpy`

Les logos sont des marques déposées de la NFL et de ses franchises, utilisés ici à titre illustratif.

## Évolutions prévues

- CI/CD avec GitHub Actions
- Assistant conversationnel pour interroger les statistiques