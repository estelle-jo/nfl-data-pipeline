import json
import os
import time

from dotenv import load_dotenv
from openai import APIStatusError, APITimeoutError, OpenAI

from nfl_bot.tools import run_sql

# Nombre maximum d'appels au LLM pour une question (évite une boucle sans fin)
MAX_STEPS = 6

# Nouvelles tentatives en cas de limite de requêtes (erreur 429)
MAX_RETRIES = 5

# Pause avant chaque appel, pour respecter la limite de l'offre gratuite
PAUSE_ENTRE_APPELS = 1.5

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "run_sql",
            "description": (
                "Exécute une requête SQL en lecture seule (SELECT ou WITH, dialecte DuckDB) "
                "sur la base NFL et renvoie au maximum 50 lignes. "
                "En cas d'erreur, le message de la base est renvoyé : corrige alors la requête."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "La requête SQL à exécuter."}
                },
                "required": ["query"],
            },
        },
    }
]


def create_client():
    # Fournisseur choisi dans le .env : toute API compatible avec le format d'OpenAI (Gemini, Mistral...)
    load_dotenv()
    api_key = os.getenv("LLM_API_KEY")
    base_url = os.getenv("LLM_BASE_URL")
    model = os.getenv("LLM_MODEL")
    fallback_model = os.getenv("LLM_FALLBACK_MODEL")
    if not api_key or not base_url or not model:
        raise ValueError("LLM_API_KEY, LLM_BASE_URL et LLM_MODEL doivent être renseignés dans le fichier .env")

    # Modèle principal, puis modèle de secours s'il est renseigné
    models = [model]
    if fallback_model:
        models.append(fallback_model)

    # max_retries=0 : seules nos nouvelles tentatives (dans call_llm) s'appliquent, et elles sont visibles
    # timeout=20 : un appel sans réponse au bout de 20 s est abandonné, puis relancé par call_llm
    client = OpenAI(api_key=api_key, base_url=base_url, max_retries=0, timeout=20)
    return client, models


def get_arguments(tool_call):
    arguments = tool_call.function.arguments
    if isinstance(arguments, str):
        return json.loads(arguments)
    return arguments


def call_llm(client, model, messages, tool_choice, mesures):
    for essai in range(MAX_RETRIES):
        time.sleep(PAUSE_ENTRE_APPELS)
        mesures["attente"] += PAUSE_ENTRE_APPELS

        debut = time.perf_counter()
        try:
            response = client.chat.completions.create(
                model=model,
                messages=messages,
                tools=TOOLS,
                tool_choice=tool_choice,
                temperature=0,
            )
            mesures["llm"] += time.perf_counter() - debut
            mesures["appels"] += 1
            return response
        except APITimeoutError:
            # Appel trop lent (file d'attente chez le fournisseur) : on le relance
            mesures["llm"] += time.perf_counter() - debut
            if essai == MAX_RETRIES - 1:
                raise
            print("(réponse trop lente, nouvel essai)")
        except APIStatusError as erreur:
            mesures["llm"] += time.perf_counter() - debut
            # 429 : trop de requêtes ; 503 : modèle surchargé. Les deux sont passagères.
            if erreur.status_code not in (429, 503) or essai == MAX_RETRIES - 1:
                raise
            # Attente de plus en plus longue : 2 s, 4 s, 8 s, 16 s
            attente = 2 ** (essai + 1)
            print(f"(API indisponible ou limite atteinte, nouvel essai dans {attente} s)")
            time.sleep(attente)
            mesures["attente"] += attente


def answer(client, model, con, messages):
    """Fait répondre le LLM au dernier message, en exécutant les requêtes qu'il demande.

    messages est modifié : on y ajoute les étapes de la réponse (historique de la conversation).
    Renvoie la réponse, la liste des requêtes SQL exécutées et les mesures de temps.
    """
    requetes = []
    # Temps passé à attendre le LLM, à exécuter le SQL, et en pauses volontaires (secondes)
    mesures = {"appels": 0, "llm": 0.0, "sql": 0.0, "attente": 0.0}

    for etape in range(MAX_STEPS):
        # Premier appel : outil obligatoire, pour interroger la base avant de répondre.
        # Dernier appel : outil interdit, pour répondre avec les résultats déjà obtenus.
        if etape == 0:
            tool_choice = "required"
        elif etape == MAX_STEPS - 1:
            tool_choice = "none"
        else:
            tool_choice = "auto"
        response = call_llm(client, model, messages, tool_choice, mesures)
        message = response.choices[0].message

        # Pas d'outil demandé : c'est la réponse finale
        if not message.tool_calls:
            texte = message.content or ""
            messages.append({"role": "assistant", "content": texte})
            return texte, requetes, mesures

        # On renvoie le message tel que reçu : il peut contenir des informations propres au fournisseur
        # (par exemple les "thought signatures" de Gemini), exigées au tour suivant
        messages.append(message.model_dump(exclude_none=True))

        for tool_call in message.tool_calls:
            query = get_arguments(tool_call).get("query", "")
            requetes.append(query)
            debut = time.perf_counter()
            resultat = run_sql(con, query)
            mesures["sql"] += time.perf_counter() - debut
            messages.append({
                "role": "tool",
                "content": json.dumps(resultat, ensure_ascii=False),
                "tool_call_id": tool_call.id,
            })

    return "Je n'ai pas réussi à trouver la réponse. Peux-tu reformuler la question ?", requetes, mesures


def answer_with_fallback(client, models, con, messages):
    """Essaie de répondre avec le modèle principal, puis avec le modèle de secours en cas d'échec de l'API.

    Renvoie la réponse, les requêtes, les mesures et le nom du modèle qui a répondu.
    """
    for numero, model in enumerate(models):
        taille_avant = len(messages)
        try:
            reponse, requetes, mesures = answer(client, model, con, messages)
            return reponse, requetes, mesures, model
        except (APIStatusError, APITimeoutError):
            # On efface la tentative ratée : la question est reposée entière au modèle suivant
            del messages[taille_avant:]
            if numero == len(models) - 1:
                raise
            print(f"({model} indisponible, bascule sur {models[numero + 1]})")