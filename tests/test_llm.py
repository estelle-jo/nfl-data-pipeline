import json

import duckdb
import pytest
from openai import APIStatusError
from openai.types.chat import ChatCompletion

from nfl_bot import llm


# ------------------------------------------------------------
# Un faux LLM : il renvoie des réponses écrites à l'avance, sans appeler d'API
# ------------------------------------------------------------

def reponse_outil(requete, identifiant="appel_1"):
    """Réponse du LLM qui demande l'exécution d'une requête SQL."""
    return ChatCompletion.model_validate({
        "id": "test", "object": "chat.completion", "created": 0, "model": "faux",
        "choices": [{
            "index": 0, "finish_reason": "tool_calls",
            "message": {
                "role": "assistant", "content": None,
                "tool_calls": [{
                    "id": identifiant, "type": "function",
                    "function": {"name": "run_sql", "arguments": json.dumps({"query": requete})},
                }],
            },
        }],
    })


def reponse_texte(texte):
    """Réponse finale du LLM, sans outil."""
    return ChatCompletion.model_validate({
        "id": "test", "object": "chat.completion", "created": 0, "model": "faux",
        "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": texte}}],
    })


class FausseErreurAPI(APIStatusError):
    """Erreur de l'API (429, 503, 401...), sans vraie réponse HTTP.

    On hérite d'APIStatusError pour être attrapée par le code, et on ne garde que status_code,
    la seule information utilisée par llm.py.
    """

    def __init__(self, code):
        Exception.__init__(self, f"Erreur {code}")
        self.status_code = code


class FauxLLM:
    """Imite client.chat.completions.create : renvoie les réponses prévues, dans l'ordre.

    Garde la trace de chaque appel (modèle, tool_choice, messages reçus) pour les vérifier dans les tests.
    """

    def __init__(self, reponses):
        self.reponses = list(reponses)
        self.appels = []
        # Même structure que le vrai client : client.chat.completions.create(...)
        self.chat = self
        self.completions = self

    def create(self, **parametres):
        self.appels.append(parametres)
        reponse = self.reponses.pop(0)
        if isinstance(reponse, Exception):
            raise reponse
        return reponse


@pytest.fixture(autouse=True)
def sans_pause(monkeypatch):
    # Aucune vraie attente pendant les tests
    monkeypatch.setattr(llm.time, "sleep", lambda secondes: None)


@pytest.fixture
def con():
    connexion = duckdb.connect(":memory:")
    connexion.execute("CREATE TABLE dim_team AS SELECT * FROM (VALUES ('KC'), ('BUF')) AS t(Team)")
    return connexion


def nouvelle_conversation():
    return [{"role": "system", "content": "instructions"}, {"role": "user", "content": "question"}]


# ------------------------------------------------------------
# Tests de answer
# ------------------------------------------------------------

def test_answer_execute_la_requete_et_renvoie_la_reponse(con):
    client = FauxLLM([
        reponse_outil("SELECT count(*) AS n FROM dim_team"),
        reponse_texte("Il y a 2 équipes."),
    ])
    messages = nouvelle_conversation()

    reponse, requetes, mesures = llm.answer(client, "faux", con, messages)

    assert reponse == "Il y a 2 équipes."
    assert requetes == ["SELECT count(*) AS n FROM dim_team"]
    assert mesures["appels"] == 2
    # Le résultat de la requête a bien été renvoyé au LLM
    resultat_outil = json.loads(messages[3]["content"])
    assert resultat_outil["lignes"] == [[2]]


def test_answer_impose_l_outil_au_premier_appel(con):
    client = FauxLLM([reponse_outil("SELECT 1"), reponse_texte("OK")])

    llm.answer(client, "faux", con, nouvelle_conversation())

    assert client.appels[0]["tool_choice"] == "required"
    assert client.appels[1]["tool_choice"] == "auto"


def test_answer_interdit_l_outil_au_dernier_appel(con):
    # Le LLM demande des requêtes sans fin : au dernier tour, il doit être obligé de répondre
    reponses = [reponse_outil("SELECT 1", f"appel_{i}") for i in range(llm.MAX_STEPS - 1)]
    reponses.append(reponse_texte("Réponse avec les résultats obtenus."))
    client = FauxLLM(reponses)

    reponse, requetes, mesures = llm.answer(client, "faux", con, nouvelle_conversation())

    assert client.appels[-1]["tool_choice"] == "none"
    assert reponse == "Réponse avec les résultats obtenus."
    assert mesures["appels"] == llm.MAX_STEPS


def test_answer_renvoie_l_erreur_sql_au_llm(con):
    client = FauxLLM([
        reponse_outil("SELECT ColonneInexistante FROM dim_team"),
        reponse_texte("Je corrige."),
    ])
    messages = nouvelle_conversation()

    llm.answer(client, "faux", con, messages)

    resultat_outil = json.loads(messages[3]["content"])
    assert "erreur" in resultat_outil


def test_call_llm_reessaie_apres_une_erreur_429(con):
    client = FauxLLM([FausseErreurAPI(429), reponse_outil("SELECT 1"), reponse_texte("OK")])

    reponse, requetes, mesures = llm.answer(client, "faux", con, nouvelle_conversation())

    assert reponse == "OK"
    assert len(client.appels) == 3


def test_call_llm_ne_reessaie_pas_une_erreur_401(con):
    client = FauxLLM([FausseErreurAPI(401)])

    with pytest.raises(APIStatusError):
        llm.answer(client, "faux", con, nouvelle_conversation())

    assert len(client.appels) == 1


# ------------------------------------------------------------
# Tests de answer_with_fallback
# ------------------------------------------------------------

def test_answer_with_fallback_bascule_sur_le_modele_de_secours(con):
    # Le principal échoue à chaque essai, le secours répond
    erreurs = [FausseErreurAPI(503) for _ in range(llm.MAX_RETRIES)]
    client = FauxLLM(erreurs + [reponse_outil("SELECT 1"), reponse_texte("Réponse du secours")])
    messages = nouvelle_conversation()

    reponse, requetes, mesures, modele = llm.answer_with_fallback(client, ["principal", "secours"], con, messages)

    assert reponse == "Réponse du secours"
    assert modele == "secours"
    assert client.appels[-1]["model"] == "secours"
    # L'historique ne garde que la tentative réussie
    assert [m["role"] for m in messages] == ["system", "user", "assistant", "tool", "assistant"]