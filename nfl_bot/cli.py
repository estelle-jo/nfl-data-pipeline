import time
from datetime import date

from nfl_bot.database import connect
from nfl_bot.llm import answer_with_fallback, create_client
from nfl_bot.prompt import build_system_prompt


def main():
    con = connect()
    client, models = create_client()
    messages = [{"role": "system", "content": build_system_prompt(con, date.today())}]

    print(f"Assistant NFL ({' puis '.join(models)}). Pose ta question (ou 'quitter' pour sortir).\n")

    while True:
        question = input("Toi : ").strip()
        if question.lower() in ("quitter", "exit", "quit"):
            break
        if not question:
            continue

        taille_avant = len(messages)
        messages.append({"role": "user", "content": question})
        debut = time.perf_counter()
        try:
            reponse, requetes, mesures, model = answer_with_fallback(client, models, con, messages)
        except Exception as erreur:
            # Erreur côté API : on retire tout ce que cette question a ajouté à l'historique, sans quitter
            del messages[taille_avant:]
            print(f"\nErreur de l'API : {erreur}")
            corps = getattr(erreur, "body", None)
            if corps:
                print(f"Détail : {corps}")
            print()
            continue

        for requete in requetes:
            print(f"\n[SQL] {' '.join(requete.split())}")
        print(f"\nAssistant : {reponse}")

        total = time.perf_counter() - debut
        print(
            f"\n[{model}] {total:.1f} s au total : "
            f"LLM {mesures['llm']:.1f} s ({mesures['appels']} appels), "
            f"SQL {mesures['sql'] * 1000:.0f} ms, "
            f"pauses {mesures['attente']:.1f} s\n"
        )


if __name__ == "__main__":
    main()