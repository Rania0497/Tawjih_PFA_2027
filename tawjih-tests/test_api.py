# Fait passer le même examen (tests.json) à un modèle de l'API gratuite Groq,
# avec la bibliothèque OpenAI (même code qu'OpenAI, seule l'adresse change).

import csv
import json
import os
import time

from dotenv import find_dotenv, load_dotenv
from openai import OpenAI, RateLimitError

# On réutilise le correcteur du benchmark local, pour une comparaison juste
from benchmark import TESTS_PIEGES, noter

# Cherche le fichier .env dans ce dossier ou dans les dossiers parents (PFA)
load_dotenv(find_dotenv())

# Le client OpenAI, branché sur le serveur de Groq au lieu de celui d'OpenAI
client = OpenAI(
    api_key=os.getenv("GROQ_API_KEY"),
    base_url="https://api.groq.com/openai/v1",
)
MODELE = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")


def afficher_modeles():
    """Affiche les modèles réellement disponibles sur ton compte Groq."""
    noms = sorted(m.id for m in client.models.list().data)
    print("Modèles disponibles sur ton compte Groq")
    for nom in noms:
        print("  ", nom)


def interroger(consigne, entree):
    """Envoie une question à l'API et renvoie (réponse, durée en secondes)."""
    for essai in range(2):
        try:
            debut = time.perf_counter()
            reponse = client.chat.completions.create(
                model=MODELE,
                temperature=0,  # le moins créatif possible
                messages=[
                    {"role": "system", "content": consigne},
                    {"role": "user", "content": entree},
                ],
            )
            duree = time.perf_counter() - debut
            return reponse.choices[0].message.content.strip(), duree
        except RateLimitError:
            # Limite gratuite atteinte : on attend 20 secondes puis on réessaie une fois
            print("Limite de l'API atteinte, pause de 20 secondes...")
            time.sleep(20)
    raise RuntimeError("L'API refuse encore après la pause.")


def main():
    afficher_modeles()
    print(f"\n=== Test du modèle {MODELE} ===")

    with open("tests.json", encoding="utf-8") as f:
        tests = json.load(f)

    lignes, bonnes, pieges_ok, temps_total = [], 0, 0, 0.0
    for test in tests:
        reponse, duree = interroger(test["consigne"], test["entree"])
        correct = noter(test, reponse)
        bonnes += correct
        pieges_ok += correct and test["id"] in TESTS_PIEGES
        temps_total += duree
        print(f"{test['id']}  {'OK  ' if correct else 'FAUX'}  {duree:5.1f} s")
        lignes.append([MODELE, test["id"], test["agent"], correct, round(duree, 1), reponse])

    with open("resultats_api.csv", "w", newline="", encoding="utf-8-sig") as f:
        ecrivain = csv.writer(f, delimiter=";")
        ecrivain.writerow(["modele", "test", "agent", "correct", "duree_s", "reponse"])
        ecrivain.writerows(lignes)

    print("\n=== RÉSUMÉ API ===")
    print(f"Score {bonnes}/{len(tests)}   Pièges {pieges_ok}/{len(TESTS_PIEGES)}   "
          f"Temps moyen {temps_total / len(tests):.1f} s")


if __name__ == "__main__":
    main()