import time
from datetime import date

import streamlit as st

from nfl_bot.database import connect
from nfl_bot.llm import answer_with_fallback, create_client
from nfl_bot.prompt import build_system_prompt

EXEMPLES = [
    "Quel est le prochain match des Chiefs ?",
    "Quelles sont les 5 meilleures équipes en 2025 ?",
    "Quel est le bilan des Packers contre les Bears depuis 2010 ?",
    "Combien de matchs ont été joués à Londres ?",
]

st.set_page_config(page_title="Assistant NFL", page_icon="🏈")


@st.cache_resource
def get_client():
    # Un seul client pour toute l'application : il est créé au premier chargement, puis réutilisé
    return create_client()


def start_conversation():
    # Chaque visiteur a sa propre base DuckDB et sa propre conversation
    st.session_state.con = connect()
    prompt = build_system_prompt(st.session_state.con, date.today())
    # messages : l'historique envoyé au LLM ; affichage : ce qu'on montre à l'écran
    st.session_state.messages = [{"role": "system", "content": prompt}]
    st.session_state.affichage = []


def show_message(message):
    with st.chat_message(message["role"]):
        st.markdown(message["contenu"])
        if message.get("requetes"):
            with st.expander(f"Requêtes SQL ({len(message['requetes'])})"):
                for requete in message["requetes"]:
                    st.code(requete.strip(), language="sql")
        if message.get("infos"):
            st.caption(message["infos"])


client, models = get_client()
if "messages" not in st.session_state:
    start_conversation()

# ---- Barre latérale ----
with st.sidebar:
    st.header("Assistant NFL")
    st.write("Questions sur les matchs et les statistiques de la NFL depuis 2010.")
    st.caption(f"Modèle : {' puis '.join(models)}")

    st.subheader("Exemples")
    question_exemple = None
    for exemple in EXEMPLES:
        if st.button(exemple, width="stretch"):
            question_exemple = exemple

    if st.button("Nouvelle conversation", type="primary", width="stretch"):
        start_conversation()
        st.rerun()

# ---- Conversation ----
st.title("🏈 Assistant NFL")

for message in st.session_state.affichage:
    show_message(message)

question = st.chat_input("Pose ta question sur la NFL") or question_exemple

if question:
    message_utilisateur = {"role": "user", "contenu": question}
    st.session_state.affichage.append(message_utilisateur)
    show_message(message_utilisateur)

    messages = st.session_state.messages
    taille_avant = len(messages)
    messages.append({"role": "user", "content": question})

    with st.chat_message("assistant"):
        with st.spinner("Recherche dans les données..."):
            debut = time.perf_counter()
            try:
                reponse, requetes, mesures, model = answer_with_fallback(
                    client, models, st.session_state.con, messages
                )
                erreur = None
            except Exception as exception:
                # Erreur côté API : on retire la question de l'historique et on l'affiche
                del messages[taille_avant:]
                erreur = exception
            total = time.perf_counter() - debut

    if erreur:
        st.error(f"Le service est momentanément indisponible, réessaie dans un instant. ({erreur})")
    else:
        message_assistant = {
            "role": "assistant",
            "contenu": reponse,
            "requetes": requetes,
            "infos": f"{model} · {total:.1f} s · {mesures['appels']} appels au modèle",
        }
        st.session_state.affichage.append(message_assistant)
        # Nouvel affichage complet de la page, avec la réponse à sa place
        st.rerun()