from datetime import date

from nfl_bot.database import connect
from nfl_bot.llm import answer, create_client
from nfl_bot.prompt import build_system_prompt


def main():
    con = connect()
    client = create_client()
    messages = [{"role": "system", "content": build_system_prompt(con, date.today())}]

    print("Assistant NFL. Pose ta question (ou 'quitter' pour sortir).\n")

    while True:
        question = input("Toi : ").strip()
        if question.lower() in ("quitter", "exit", "quit"):
            break
        if not question:
            continue

        messages.append({"role": "user", "content": question})
        try:
            reponse, requetes = answer(client, con, messages)
        except Exception as erreur:
            # Erreur côté API (clé invalide, limite de requêtes, réseau...) : on l'affiche sans quitter
            messages.pop()
            print(f"\nErreur de l'API : {erreur}\n")
            continue

        for requete in requetes:
            print(f"\n[SQL] {' '.join(requete.split())}")
        print(f"\nAssistant : {reponse}\n")


if __name__ == "__main__":
    main()