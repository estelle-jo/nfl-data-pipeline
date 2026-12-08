# 🏈 NFL Data Pipeline

[![CI](https://github.com/estelle-jo/nfl-data-pipeline/actions/workflows/ci.yml/badge.svg)](https://github.com/estelle-jo/nfl-data-pipeline/actions/workflows/ci.yml)

Pipeline de données sur les matchs de la NFL (2010-2026) : extraction automatique, nettoyage, modélisation et agrégation des statistiques par équipe, orchestration avec Airflow, dashboard Power BI, et assistant conversationnel qui répond aux questions en interrogeant les données (text-to-SQL).

## 🏗️ Architecture

Le pipeline suit une architecture en couches (raw → silver → gold) :

| Couche | Contenu | Fichiers |
|---|---|---|
| raw | Données sources nflverse, sans modification (matchs joués et à venir, depuis 1999) | `nflverse_schedules.csv`, `nflverse_teams.csv` |
| silver | Matchs depuis 2010 (joués et à venir), colonnes renommées, codes d'équipe harmonisés, indicateurs `IsPlayed` et `IsNeutralSite` | `nfl_matches_final.csv` |
| gold | Statistiques par équipe et par saison, calendrier des matchs, dimension équipe | `team_stats.csv`, `games.csv`, `dim_team.csv` |

Le gold suit un schéma en étoile :
- `team_stats` (faits) : une ligne par équipe et par saison régulière, matchs joués uniquement (victoires, défaites, nuls, points marqués et encaissés, différence de points)
- `games` (faits) : une ligne par match, joué ou à venir, avec la date et l'heure de New York et de Paris
- `dim_team` (dimension) : une ligne par franchise (nom, localisation, conférence, division, couleurs, logo)

Le gold alimente deux usages : le dashboard Power BI et l'assistant conversationnel.

Le pipeline est orchestré par Airflow, avec un DAG de cinq tâches :

```
                       ┌──► gold ──► dim_team
extract ──► silver ──► ┤
                       └──► games
```

## 📁 Structure du projet

```
nfl-data-pipeline/
├── .github/workflows/      # CI (GitHub Actions)
├── data/                   # raw (versionné), silver et gold (générés)
├── nfl_pipeline/           # pipeline de données
│   ├── config.py           # chemins et règles métier
│   ├── extract.py          # nflverse -> raw
│   ├── silver.py           # raw -> silver
│   ├── gold.py             # silver -> gold (team_stats, games)
│   ├── dim_team.py         # nflverse -> gold (dim_team)
│   └── pipeline.py         # lancement sans Airflow
├── nfl_bot/                # assistant conversationnel
│   ├── database.py         # chargement du gold dans DuckDB
│   ├── prompt.py           # description des tables et règles pour le LLM
│   ├── tools.py            # outil run_sql (lecture seule)
│   ├── llm.py              # dialogue avec le LLM, modèle de secours
│   ├── cli.py              # interface terminal
│   ├── app.py              # interface web (Streamlit)
│   └── evaluation.py       # évaluation sur des questions de référence
├── evaluation/             # rapports d'évaluation
├── dags/                   # DAG Airflow
├── tests/                  # tests unitaires
├── dashboard/              # dashboard Power BI
├── exploration/            # notebooks de la première version
├── Dockerfile              # image Airflow + bibliothèques du projet
├── Dockerfile.bot          # image de l'assistant (Streamlit)
├── docker-compose.yaml     # lancement d'Airflow et de l'assistant
├── .env.example            # modèle de configuration du LLM
├── requirements.txt        # bibliothèques du projet
├── requirements-dev.txt    # outils de développement (pytest, ruff)
└── pytest.ini              # configuration de pytest
```

## ⚙️ Installation

Prérequis : Python 3.10 ou plus récent, une connexion internet, et [Docker Desktop](https://www.docker.com/products/docker-desktop/) pour l'orchestration.

```
git clone https://github.com/estelle-jo/nfl-data-pipeline.git
cd nfl-data-pipeline
python -m venv .venv
.venv\Scripts\Activate.ps1        # Windows
# source .venv/bin/activate       # macOS / Linux
pip install -r requirements.txt -r requirements-dev.txt
```

Pour l'assistant, copier `.env.example` en `.env` et y renseigner une clé d'API (Gemini : [Google AI Studio](https://aistudio.google.com)). Le fichier `.env` n'est jamais versionné.

## 🚀 Utilisation

### 🐳 Avec Docker (recommandé)

```
docker compose up -d --build
```

| Service | Adresse | Rôle |
|---|---|---|
| `airflow` | http://localhost:8080 | Orchestration du pipeline |
| `bot` | http://localhost:8501 | Assistant (Streamlit) |

Les deux services partagent le dossier `data/` : Airflow y écrit le gold, l'assistant et Power BI le lisent. Au premier démarrage, lancer le DAG `nfl_pipeline` avec **Trigger** pour produire les données.

| Action | Commande |
|---|---|
| Arrêter (historique conservé) | `docker compose stop` |
| Relancer | `docker compose start` |
| Logs | `docker compose logs -f airflow` ou `docker compose logs -f bot` |
| Redémarrer l'assistant après modification du code | `docker compose restart bot` |
| Reconstruire après modification de `requirements.txt` | `docker compose up -d --build` |
| Tout supprimer (historique Airflow perdu, données conservées) | `docker compose down` |

### 💻 Sans Docker (développement)

Le pipeline et l'assistant peuvent aussi être lancés directement avec Python, par exemple pour tester une modification :

```
python -m nfl_pipeline.pipeline           # pipeline complet (ou une étape : python -m nfl_pipeline.silver)
python -m streamlit run nfl_bot/app.py    # assistant, interface web : http://localhost:8501
python -m nfl_bot.cli                     # assistant, interface terminal
```

Chaque étape du pipeline contrôle la qualité des données (32 équipes par saison, identifiant de match unique, victoires = défaites, somme des différences de points nulle par saison, cohérence entre scores et `IsPlayed`…) et l'arrête en cas d'anomalie.

### ✅ Tests et qualité du code

```
python -m pytest -v
ruff check nfl_pipeline nfl_bot tests dags --select E4,E7,E9,F
```

Ces deux vérifications sont lancées par GitHub Actions à chaque push sur `main` et à chaque Pull Request. Les tests de l'assistant utilisent un faux LLM : ils vérifient la logique du code (outil obligatoire au premier appel, nouvelles tentatives, modèle de secours…) sans appeler d'API.

## 🗓️ Orchestration avec Airflow

Le DAG `nfl_pipeline` tourne chaque mardi à 10 h (UTC), après les derniers matchs de la semaine. Il peut aussi être lancé manuellement avec **Trigger**.

Choix de configuration :
- Airflow 3.4 en mode standalone : un seul conteneur, base SQLite. Suffisant pour un usage local ; en production, on séparerait les services et on utiliserait PostgreSQL.
- Le code et les données sont montés en volumes : les modifications du code sont prises en compte sans reconstruire l'image.
- Chaque tâche est relancée jusqu'à 2 fois en cas d'échec. Les tâches sont idempotentes (chargement complet), donc une nouvelle tentative ne crée pas de doublons.
- Si une tâche échoue, les tâches qui en dépendent ne sont pas lancées. `gold` et `games` sont indépendantes et s'exécutent en parallèle.
- L'interface est accessible sans identifiant : à réserver à un usage local.

## 🔁 Mise à jour des données

À chaque exécution, le calendrier complet est retéléchargé et toutes les couches sont recalculées. Les matchs ajoutés ou reportés et les scores corrigés sont donc pris en compte automatiquement.

Avant de remplacer le raw existant :
- chaque match déjà joué doit être présent dans la nouvelle version, sinon le pipeline s'arrête et l'ancien fichier est conservé ;
- les scores modifiés sont signalés ;
- l'ancien raw est archivé en Parquet dans `data/raw/archive/`, uniquement si le contenu a changé ;
- les archives de plus de 30 jours sont supprimées, en gardant toujours les 3 plus récentes.

## 📊 Dashboard

`dashboard/dashboard_NFL.pbix` s'ouvre avec Power BI Desktop (Windows) et lit les fichiers de `data/gold/`. À chaque ouverture, cliquer sur **Actualiser** pour charger les dernières données. Au premier lancement, mettre à jour le chemin des sources (Accueil → Transformer les données → Paramètres de la source de données).

Un bouton du rapport ouvre l'assistant (http://localhost:8501) : le service `bot` doit être démarré.

## 🤖 Assistant conversationnel

### 🧠 Fonctionnement

L'assistant répond en français à des questions comme « Quel est le prochain match des Chiefs ? » ou « Quel est le bilan des Packers contre les Bears depuis 2010 ? ». Il fonctionne en text-to-SQL :

1. le LLM reçoit la question, la description des tables du gold et les règles métier ;
2. il écrit une requête SQL, exécutée par l'outil `run_sql` sur une base DuckDB chargée à partir du gold ;
3. il lit le résultat (ou le message d'erreur, pour corriger sa requête) ;
4. il rédige la réponse. Les requêtes exécutées sont affichées sous chaque réponse.

Choix de conception :
- Une vue `team_games` (une ligne par équipe et par match) évite au LLM de chercher une équipe dans deux colonnes.
- Le prompt est construit à partir des données : saisons disponibles, date du dernier match joué, liste des équipes et des stades de terrain neutre.
- Les règles métier sont écrites dans le prompt : saison régulière par défaut, formule du classement, heures de New York et de Paris lues sans recalcul, demande de précision en cas d'ambiguïté, refus des questions hors sujet.
- Au premier appel, le LLM est obligé d'interroger la base ; au dernier appel autorisé, il est obligé de répondre avec les résultats obtenus.
- Les questions de culture générale sur la NFL (règles, format des playoffs) reçoivent une réponse signalée comme « non issue des données ». Les chiffres et résultats viennent toujours des requêtes.

### 🔒 Sécurité

- Base DuckDB en mémoire : les fichiers du gold ne peuvent pas être modifiés.
- Une fois les tables chargées, DuckDB n'a plus accès au disque, et sa configuration est verrouillée.
- `run_sql` n'accepte qu'une requête de lecture (`SELECT` ou `WITH`) à la fois, refuse les mots-clés d'écriture et limite le résultat à 50 lignes.
- La clé d'API est lue dans `.env`, jamais versionné.

### 🔌 Fournisseur et modèle

Le fournisseur se configure dans `.env` (`LLM_BASE_URL`, `LLM_MODEL`, `LLM_FALLBACK_MODEL`), via le format d'API compatible OpenAI : changer de fournisseur ne demande pas de modifier le code.

Le projet a d'abord été développé avec Mistral. Avec l'offre gratuite, les modèles adaptés étaient soit refusés, soit limités à une requête toutes les 33 secondes, ce qui est incompatible avec plusieurs appels par question. Il a été migré vers Gemini sans modifier les outils ni le prompt ; seule une particularité de Gemini a dû être prise en compte (les « thought signatures », à renvoyer telles quelles dans l'historique).

Comparaison des deux modèles retenus (évaluation sur les 13 mêmes questions, offre gratuite, résultats relus à la main) :

| | gemini-3.5-flash-lite | gemini-3.1-flash-lite |
|---|---|---|
| Réponses justes | 13 / 13 | 12 / 13 |
| Temps médian | 4,8 s | 5,3 s |
| Temps moyen | 5,6 s | 9,2 s |
| Requêtes gratuites (RPD / RPM) | 500 / j (15 / min) | 500 / j (15 / min) |

`gemini-3.5-flash-lite` est le modèle principal : deux fois plus rapide, avec des temps de réponse réguliers. `gemini-3.1-flash-lite` sert de modèle de secours : si le principal reste indisponible malgré les nouvelles tentatives (erreurs 429, 503, délai dépassé), la question lui est reposée. Comme chaque modèle dispose de son propre quota, le secours prend aussi le relais quand le quota du principal est épuisé.

### 🧪 Évaluation

`python -m nfl_bot.evaluation` pose 12 questions de référence (classements, bilans, confrontations, Super Bowl, matchs à Londres, question ambiguë, question hors sujet, question de culture générale) et produit un rapport horodaté dans `evaluation/`. Chaque réponse est vérifiée par mots-clés attendus et interdits, et le temps de réponse est mesuré (LLM, SQL, pauses). Un autre modèle peut être évalué en passant son nom : `python -m nfl_bot.evaluation gemini-3.1-flash-lite`.

Les résultats détaillés de chaque évaluation (réponses, requêtes SQL, temps) sont dans le dossier `evaluation/`.

L'évaluation a guidé les améliorations successives du prompt et du code : réponse de mémoire sans consulter la base, nom de stade deviné, playoffs additionnés à la saison régulière, réponse à une question hors sujet, boucle de requêtes sans fin, prochain match calculé sur des données en retard.

### ⚠️ Limites

- **Fiabilité** : un LLM peut écrire une requête fausse mais plausible, ou mal interpréter une question. Les requêtes sont affichées pour permettre la vérification, mais aucune garantie n'est possible.
- **Variabilité** : même avec une température à 0 (le réglage qui réduit au minimum le hasard dans les réponses du LLM), deux exécutions de la même question ne donnent pas toujours le même résultat. Une évaluation sur 12 questions reste une indication.
- **Vérification par mots-clés** : elle contrôle ce qui est dit, pas ce qui est ajouté ; les rapports sont relus à la main.
- **Écarts au prompt** : le modèle ne suit pas toujours toutes les règles (par exemple, détails de playoffs non demandés ou noms de colonnes dans la réponse).
- **Offre gratuite** : quotas quotidiens, erreurs 429 et 503, temps de réponse irréguliers (de 2 à plus de 50 secondes). Les données envoyées peuvent être utilisées par le fournisseur pour améliorer ses modèles : ne jamais y saisir d'information personnelle.
- **Fraîcheur des données** : le gold est mis à jour une fois par semaine. L'assistant charge les données au début d'une conversation (bouton « Nouvelle conversation » pour recharger).
- **Classement** : le départage officiel de la NFL n'est pas reproduit.
- **Usage local** : l'interface Streamlit n'a pas d'authentification.
- **Calculs de dates** : le jour de la semaine n'est pas stocké dans les données ; le LLM le déduit de la date et peut se tromper.

## 📋 Décisions métier

- Statistiques sur la saison régulière : les playoffs sont exclus de `team_stats` pour comparer les équipes sur le même nombre de matchs.
- Statistiques sur les matchs joués : les matchs à venir sont conservés dans `games` (pour le calendrier de l'assistant), mais exclus de `team_stats`.
- Saisons à partir de 2010 : avant 2002, la NFL ne comptait que 31 équipes.
- Franchises regroupées sous leur code actuel : STL → LAR, SD → LAC, OAK → LV. Harmonisation entre sources : LA → LAR, AZ → ARI, JAC → JAX.
- Matchs nuls comptés à part (colonne `Ties`) : 13 entre 2010 et 2025.
- Heures des matchs converties de New York vers Paris dans le pipeline : l'écart varie entre 5 et 6 heures selon les changements d'heure, et la date peut changer.

## 🔍 Particularités des données

- 16 matchs par équipe jusqu'en 2020, 17 depuis 2021.
- 2022 : BUF et CIN n'ont joué que 16 matchs. Leur match de la semaine 17 a été annulé après l'arrêt cardiaque de Damar Hamlin.
- 2017 : le match MIA–TB, reporté à cause de l'ouragan Irma, apparaît en semaine 11.
- 2026 : saison en cours, statistiques partielles.
- Matchs sur terrain neutre (Londres, Munich, Mexico, Super Bowl…) : l'équipe désignée à domicile ne joue pas dans sa ville.
- Un même stade peut apparaître sous plusieurs noms (Tottenham Stadium et Tottenham Hotspur Stadium, Azteca Stadium et Estadio Banorte…).

## 📜 Historique de la source

La première version utilisait un [dataset Kaggle](https://www.kaggle.com/datasets/keonim/nfl-game-scores-dataset-2017-2023/data), remplacé par nflverse (plus à jour, sans clé d'API). Les statistiques 2010-2025 sont identiques entre les deux sources (`exploration/verification_migration.ipynb`).

## 📚 Sources

- Calendrier, scores et équipes : [nflverse](https://github.com/nflverse), via `nflreadpy`

Les logos sont des marques déposées de la NFL et de ses franchises, utilisés à titre illustratif.

## 🔮 Évolutions possibles

Assistant :
- Enrichir l'évaluation (plus de questions, plusieurs exécutions par modèle) et ajouter un « LLM juge » pour vérifier les réponses au-delà des mots-clés.
- Limiter la taille de l'historique envoyé au LLM dans les longues conversations.
- Déployer l'assistant en ligne (Streamlit Community Cloud), avec un redéploiement automatique à chaque push sur `main`.

Données :
- Une dimension stade, pour regrouper les différents noms d'un même stade et indiquer sa ville.
- Une dimension équipe à évolution lente (SCD type 2), pour conserver les anciens noms des franchises déménagées.
- Des statistiques par joueur, à partir des données play-by-play de nflverse.

Industrialisation :
- Airflow avec des services séparés et PostgreSQL.
- Un paramètre Power BI pour le chemin des données, afin d'éviter de le modifier à l'installation.
- Livraison continue : copier le code dans les images Docker, vérifier leur construction dans la CI, puis les publier sur GitHub Container Registry après chaque CI réussie sur `main`.
