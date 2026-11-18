# NFL Data Pipeline

Pipeline de données sur les matchs de saison régulière de la NFL (2010-2026) : nettoyage, modélisation et agrégation des statistiques par équipe, avec un dashboard Power BI.

## Architecture

Le pipeline suit une architecture en couches (raw → silver → gold) :

| Couche | Contenu | Fichier |
|---|---|---|
| **raw** | Données sources, sans modification | `2010-2026_scores.csv`, `nflverse_teams.csv` |
| **silver** | Matchs terminés, codes d'équipe harmonisés, scores en entiers | `nfl_matches_final.csv` |
| **gold** | Statistiques par équipe et par saison, dimension équipe | `team_stats.csv`, `dim_team.csv` |

Le gold suit un **schéma en étoile** :
- `team_stats` (table de faits) : une ligne par équipe et par saison (victoires, défaites, nuls, points marqués et encaissés, différence de points)
- `dim_team` (dimension) : une ligne par franchise (nom, localisation, conférence, division, couleurs, logo)

## Structure du projet

```
nfl-data-pipeline/
├── data/               # raw (versionné), silver et gold (générés par le pipeline)
├── nfl_pipeline/       # code du pipeline
│   ├── config.py       # chemins et règles métier
│   ├── silver.py       # raw -> silver
│   ├── gold.py         # silver -> gold (team_stats)
│   ├── dim_team.py     # nflverse -> gold (dim_team)
│   └── pipeline.py     # lance toutes les étapes
├── tests/              # tests unitaires (pytest)
├── dashboard/          # dashboard Power BI
└── exploration/        # notebooks de la première version (exploration)
```

## Installation

Prérequis : Python 3.10 ou plus récent.

```
git clone https://github.com/christal04/nfl-data-pipeline.git
cd nfl-data-pipeline
python -m venv .venv
.venv\Scripts\Activate.ps1        # Windows
# source .venv/bin/activate       # macOS / Linux
pip install -r requirements.txt
```

## Utilisation

Lancer le pipeline complet (depuis la racine du projet) :

```
python -m nfl_pipeline.pipeline
```

Chaque étape peut aussi être lancée seule, par exemple `python -m nfl_pipeline.silver`.

Le pipeline contrôle la qualité des données à chaque étape (32 équipes par saison, victoires = défaites, somme des différences de points nulle par saison…) et s'arrête en cas d'anomalie.

Lancer les tests :

```
python -m pytest -v
```

## Dashboard

Le fichier `dashboard/dashboard_NFL.pbix` s'ouvre avec Power BI Desktop (Windows). Il lit les fichiers de `data/gold/` : lancer le pipeline avant de l'ouvrir. Au premier lancement, mettre à jour le chemin des sources (**Accueil → Transformer les données → Paramètres de la source de données**).

## Décisions métier

- **Saison régulière uniquement** : présaison, playoffs et Pro Bowl exclus, pour des statistiques comparables entre équipes.
- **Franchises unifiées sous leur code actuel** : STL → LAR, SD → LAC, OAK → LV. Correction de conventions de la source : AZ → ARI, JAC → JAX.
- **Matchs nuls** : comptés à part (colonne `Ties`), 14 sur la période.

## Particularités des données

- 16 matchs par équipe jusqu'en 2020, 17 depuis 2021.
- **2022** : BUF et CIN n'ont joué que 16 matchs. Leur rencontre de la semaine 17 n'a jamais été jouée (match annulé par la NFL après l'arrêt cardiaque de Damar Hamlin).
- **2026** : saison en cours, données arrêtées à la semaine 6.

## Sources

- Scores : dataset Kaggle [kaggle](https://www.kaggle.com/datasets/keonim/nfl-game-scores-dataset-2017-2023/data)
- Équipes : [nflverse](https://github.com/nflverse), via la bibliothèque `nflreadpy`

Les logos sont des marques déposées de la NFL et de ses franchises, utilisés ici à titre illustratif.

## Évolutions prévues

- Récupération automatique des données
- Orchestration avec Airflow (Docker)
- CI/CD avec GitHub Actions
- Assistant conversationnel pour interroger les statistiques