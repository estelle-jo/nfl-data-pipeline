import json
import os
import time

from dotenv import load_dotenv
from mistralai.client import Mistral
from mistralai.client.errors import SDKError

from nfl_bot.tools import run_sql

MODEL = "mistral-large-2512"

# Nombre maximum d'appels au LLM pour une question (évite une boucle sans fin)
MAX_STEPS = 6
# Nouvelles tentatives en cas de limite de requêtes (erreur 429)
MAX_RETRIES = 4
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
    load_dotenv()
    api_key = os.getenv("MISTRAL_API_KEY")
    if not api_key:
        raise ValueError("Clé MISTRAL_API_KEY absente : ajoute-la dans le fichier .env")
    return Mistral(api_key=api_key)


def get_text(content):
    # Selon les cas, le contenu est un texte ou une liste de morceaux de texte
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    return "".join(getattr(morceau, "text", "") for morceau in content)


def get_arguments(tool_call):
    arguments = tool_call.function.arguments
    if isinstance(arguments, str):
        return json.loads(arguments)
    return arguments


def call_llm(client, messages, tool_choice):
    for essai in range(MAX_RETRIES):
        time.sleep(PAUSE_ENTRE_APPELS)
        try:
            return client.chat.complete(
                model=MODEL,
                messages=messages,
                tools=TOOLS,
                tool_choice=tool_choice,
                temperature=0,
            )
        except SDKError as erreur:
            if erreur.status_code != 429 or essai == MAX_RETRIES - 1:
                raise
            # Attente de plus en plus longue : 1 s, 2 s, 4 s
            attente = 2 ** (essai + 1)
            print(f"(limite de requêtes atteinte, nouvel essai dans {attente} s)")
            time.sleep(attente)


def answer(client, con, messages):
    """Fait répondre le LLM au dernier message, en exécutant les requêtes qu'il demande.

    messages est modifié : on y ajoute les étapes de la réponse (historique de la conversation).
    Renvoie la réponse et la liste des requêtes SQL exécutées.
    """
    requetes = []

    for etape in range(MAX_STEPS):
        # Au premier appel, le LLM est obligé d'interroger la base avant de répondre
        tool_choice = "any" if etape == 0 else "auto"
        response = call_llm(client, messages, tool_choice)
        message = response.choices[0].message

        # Pas d'outil demandé : c'est la réponse finale
        if not message.tool_calls:
            texte = get_text(message.content)
            messages.append({"role": "assistant", "content": texte})
            return texte, requetes

        messages.append({
            "role": "assistant",
            "content": get_text(message.content),
            "tool_calls": [
                {
                    "id": tool_call.id,
                    "type": "function",
                    "function": {
                        "name": tool_call.function.name,
                        "arguments": json.dumps(get_arguments(tool_call)),
                    },
                }
                for tool_call in message.tool_calls
            ],
        })

        for tool_call in message.tool_calls:
            query = get_arguments(tool_call).get("query", "")
            requetes.append(query)
            resultat = run_sql(con, query)
            messages.append({
                "role": "tool",
                "name": "run_sql",
                "content": json.dumps(resultat, ensure_ascii=False),
                "tool_call_id": tool_call.id,
            })

    return "Je n'ai pas réussi à trouver la réponse. Peux-tu reformuler la question ?", requetes