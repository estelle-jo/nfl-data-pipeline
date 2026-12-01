import re

import duckdb

MAX_ROWS = 50

MOTS_INTERDITS = [
    "insert", "update", "delete", "drop", "create", "alter", "attach", "detach",
    "copy", "export", "import", "install", "load", "pragma", "set", "call",
]


def check_query(query):
    requete = query.strip().rstrip(";").strip()

    if ";" in requete:
        return "Une seule requête à la fois."

    premier_mot = requete.split(maxsplit=1)[0].lower() if requete else ""
    if premier_mot not in ("select", "with"):
        return "Seules les requêtes de lecture (SELECT ou WITH) sont autorisées."

    for mot in MOTS_INTERDITS:
        if re.search(rf"\b{mot}\b", requete, flags=re.IGNORECASE):
            return f"Mot-clé interdit dans la requête : {mot.upper()}."

    return None


def to_simple_value(valeur):
    # Les dates et heures sont converties en texte pour pouvoir être envoyées au LLM
    if valeur is None or isinstance(valeur, (bool, int, float, str)):
        return valeur
    return str(valeur)


def run_sql(con, query, max_rows=MAX_ROWS):
    probleme = check_query(query)
    if probleme:
        return {"erreur": probleme}

    requete = query.strip().rstrip(";")
    try:
        resultat = con.execute(requete)
        colonnes = [description[0] for description in resultat.description]
        lignes = resultat.fetchmany(max_rows + 1)
    except duckdb.Error as erreur:
        # L'erreur est renvoyée au LLM pour qu'il corrige sa requête
        return {"erreur": str(erreur)}

    tronque = len(lignes) > max_rows
    lignes = lignes[:max_rows]

    return {
        "colonnes": colonnes,
        "lignes": [[to_simple_value(valeur) for valeur in ligne] for ligne in lignes],
        "nb_lignes": len(lignes),
        "tronque": tronque,
    }