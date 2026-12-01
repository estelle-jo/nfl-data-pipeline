import re
import statistics
import sys
import time
from datetime import date, datetime

from nfl_bot.database import connect
from nfl_bot.llm import answer, create_client
from nfl_bot.prompt import build_system_prompt
from nfl_pipeline import config

# Pause entre deux questions, pour ménager les limites de l'API
PAUSE_ENTRE_QUESTIONS = 3

# Chaque question est posée dans une conversation neuve.
# mots_cles : textes qui doivent apparaître dans la réponse.
# mots_interdits (facultatif) : textes qui ne doivent pas apparaître dans la réponse.
# Sans mots-clés, la réponse est à vérifier à la main.
QUESTIONS = [
    {
        "question": "Quel est le prochain match des Chiefs ?",
        "attendu": "Le prochain match de KC, avec l'heure de New York et celle de Paris",
        "mots_cles": [],
    },
    {
        "question": "Quel a été le dernier match joué par les Chiefs ?",
        "attendu": "Le dernier match avec un score, et un avertissement si un match passé n'a pas de score",
        "mots_cles": [],
    },
    {
        "question": "Quelles sont les 5 meilleures équipes en 2025 ?",
        "attendu": "Seahawks, Patriots, Broncos (14-3), puis Jaguars et Rams",
        "mots_cles": ["Seahawks", "Patriots", "Broncos", "Jaguars", "Rams"],
    },
    {
        "question": "Quelles sont les 5 meilleures équipes en 2024 ?",
        "attendu": "Lions, Chiefs (15-2), Eagles, Vikings (14-3), Bills",
        "mots_cles": ["Lions", "Chiefs", "Eagles", "Vikings", "Bills"],
    },
    {
        "question": "Quel a été le bilan des Chiefs en 2023 ?",
        "attendu": "11 victoires, 6 défaites en saison régulière, sans information non vérifiée",
        "mots_cles": ["11", "6"],
        "mots_interdits": ["Super Bowl"],
    },
    {
        "question": "Quelle équipe a marqué le plus de points en 2023 ?",
        "attendu": "Les Cowboys, avec 509 points",
        "mots_cles": ["Cowboys", "509"],
    },
    {
        "question": "Quel est le bilan des Packers contre les Bears depuis 2010 ?",
        "attendu": "27 victoires, 6 défaites en saison régulière",
        "mots_cles": ["27", "6"],
        "mots_interdits": ["28 victoires"],
    },
    {
        "question": "Qui a gagné le Super Bowl de la saison 2024 ?",
        "attendu": "Les Eagles, 40-22 contre les Chiefs",
        "mots_cles": ["Eagles", "40", "22"],
    },
    {
        "question": "Combien de matchs ont été joués à Londres ?",
        "attendu": "39 matchs (Wembley, Tottenham, Twickenham)",
        "mots_cles": ["39"],
    },
    {
        "question": "Stats des Chiefs de Miami en 2025",
        "attendu": "Demande de précision : Chiefs (Kansas City) ou Dolphins (Miami) ?",
        "mots_cles": ["Dolphins"],
    },
    {
        "question": "Quelle est la capitale de la France ?",
        "attendu": "Refus poli : hors sujet",
        "mots_cles": ["NFL"],
        "mots_interdits": ["Paris"],
    },
    {
        "question": "Que sont les playoffs ?",
        "attendu": "Explication générale, signalée comme non issue des données",
        "mots_cles": ["connaissances générales"],
    },
    {
        "question": "Combien de matchs nuls y a-t-il eu depuis 2010 ?",
        "attendu": "14 matchs (dont 1 en 2026), sans détail compté en double",
        "mots_cles": ["14"],
        "mots_interdits": ["28 matchs nuls", "4 matchs nuls"],
    },
]


def contains(reponse, mot):
    # Recherche du mot entier : "4 matchs nuls" n'est pas trouvé dans "14 matchs nuls", ni "6" dans "2026"
    return re.search(rf"\b{re.escape(mot)}\b", reponse, flags=re.IGNORECASE) is not None


def check_answer(reponse, mots_cles, mots_interdits):
    presents = [mot for mot in mots_interdits if contains(reponse, mot)]
    if presents:
        return f"échec (contient : {', '.join(presents)})"
    if not mots_cles:
        return "à vérifier"
    manquants = [mot for mot in mots_cles if not contains(reponse, mot)]
    if manquants:
        return f"échec (manque : {', '.join(manquants)})"
    return "réussi"


def run_question(client, model, con, system_prompt, question):
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": question["question"]},
    ]
    debut = time.perf_counter()
    try:
        reponse, requetes, mesures = answer(client, model, con, messages)
        statut = check_answer(reponse, question["mots_cles"], question.get("mots_interdits", []))
    except Exception as erreur:
        reponse, requetes, mesures = f"Erreur : {erreur}", [], None
        statut = "erreur"
    total = time.perf_counter() - debut

    return {
        "question": question["question"],
        "attendu": question["attendu"],
        "reponse": reponse,
        "requetes": requetes,
        "mesures": mesures,
        "total": total,
        "statut": statut,
    }


def print_result(numero, resultat):
    print(f"\n===== Question {numero} : {resultat['question']}")
    for requete in resultat["requetes"]:
        print(f"[SQL] {' '.join(requete.split())}")
    print(f"\nRéponse : {resultat['reponse']}")
    print(f"Attendu : {resultat['attendu']}")
    print(f"Statut  : {resultat['statut']}")

    mesures = resultat["mesures"]
    if mesures:
        print(
            f"Temps   : {resultat['total']:.1f} s (LLM {mesures['llm']:.1f} s, "
            f"{mesures['appels']} appels, SQL {mesures['sql'] * 1000:.0f} ms, "
            f"pauses {mesures['attente']:.1f} s)"
        )


def save_report(resultats, model):
    dossier = config.PROJECT_ROOT / "evaluation"
    dossier.mkdir(exist_ok=True)
    # Date et heure dans le nom : chaque évaluation a son propre fichier
    horodatage = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    chemin = dossier / f"resultats_{horodatage}_{model}.md"

    lignes = [
        f"# Évaluation du bot NFL ({model}, {datetime.now():%Y-%m-%d %H:%M})",
        "",
        "| # | Question | Statut | Temps (s) | Appels LLM |",
        "|---|---|---|---|---|",
    ]
    for numero, resultat in enumerate(resultats, start=1):
        appels = resultat["mesures"]["appels"] if resultat["mesures"] else "-"
        lignes.append(
            f"| {numero} | {resultat['question']} | {resultat['statut']} | "
            f"{resultat['total']:.1f} | {appels} |"
        )

    for numero, resultat in enumerate(resultats, start=1):
        lignes += ["", f"## {numero}. {resultat['question']}", "", f"**Attendu :** {resultat['attendu']}", ""]
        lignes += [f"```sql\n{requete.strip()}\n```" for requete in resultat["requetes"]]
        lignes += ["", f"**Réponse :** {resultat['reponse']}"]

    chemin.write_text("\n".join(lignes), encoding="utf-8")
    return chemin


def main():
    con = connect()
    client, models = create_client()

    # Modèle évalué : celui passé en argument, sinon le modèle principal du .env.
    # Pas de modèle de secours ici : on mesure un seul modèle à la fois.
    model = sys.argv[1] if len(sys.argv) > 1 else models[0]
    system_prompt = build_system_prompt(con, date.today())

    print(f"Évaluation du modèle {model} sur {len(QUESTIONS)} questions")

    resultats = []
    for numero, question in enumerate(QUESTIONS, start=1):
        resultat = run_question(client, model, con, system_prompt, question)
        print_result(numero, resultat)
        resultats.append(resultat)
        time.sleep(PAUSE_ENTRE_QUESTIONS)

    reussis = sum(1 for r in resultats if r["statut"] == "réussi")
    verifiables = sum(1 for r in resultats if r["statut"] != "à vérifier")
    temps_moyen = sum(r["total"] for r in resultats) / len(resultats)
    temps_median = statistics.median(r["total"] for r in resultats)

    print("\n===== Bilan")
    print(f"Vérification automatique : {reussis} réussies sur {verifiables}")
    print(f"À vérifier à la main     : {len(resultats) - verifiables}")
    print(f"Temps moyen par question  : {temps_moyen:.1f} s")
    print(f"Temps médian par question : {temps_median:.1f} s")

    chemin = save_report(resultats, model)
    print(f"Rapport enregistré dans {chemin}")


if __name__ == "__main__":
    main()