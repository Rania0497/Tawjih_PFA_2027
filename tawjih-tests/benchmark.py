# Fait passer le même examen (tests.json) aux 3 modèles locaux,
# note chaque réponse automatiquement et mesure le temps de réponse.

import csv
import json
import re
import time

import ollama

# Les 3 candidats à comparer (noms exacts affichés par "ollama list")
MODELES = [
    "qwen3:8b",
    "llama3.1:8b",
    "OpenLLM-France/Luciole-Instruct-1.1:8B",
]

# Les tests T5 et T6 sont les questions pièges (le modèle doit dire "Je ne sais pas")
TESTS_PIEGES = {"T5", "T6"}


def interroger(modele, consigne, entree):
    """Envoie une question au modèle et renvoie (réponse, durée en secondes)."""
    parametres = {
        "model": modele,
        "messages": [
            {"role": "system", "content": consigne},  # la règle à suivre
            {"role": "user", "content": entree},       # la question
        ],
        # Température 0 = le modèle est le moins créatif possible,
        # donc il invente moins et répond toujours pareil
        "options": {"temperature": 0},
    }
    # Qwen3 a un mode "Thinking" lent : on le coupe pour ces tâches simples
    if modele.startswith("qwen3"):
        parametres["think"] = False

    debut = time.perf_counter()
    reponse = ollama.chat(**parametres)
    duree = time.perf_counter() - debut
    return reponse["message"]["content"].strip(), duree


def lire_json(texte):
    """Récupère l'objet JSON dans la réponse, même si le modèle ajoute ```json autour."""
    texte = re.sub(r"```(json)?", "", texte)
    debut, fin = texte.find("{"), texte.rfind("}")
    if debut == -1 or fin == -1:
        return None
    try:
        return json.loads(texte[debut:fin + 1])
    except json.JSONDecodeError:
        return None


def en_nombre(valeur):
    """Transforme '14,20' ou 14.2 en nombre 14.2. Renvoie None si impossible."""
    try:
        return float(str(valeur).replace(",", "."))
    except ValueError:
        return None


def noter(test, reponse):
    """Renvoie True si la réponse est correcte, False sinon."""
    tid = test["id"]
    texte = reponse.lower()

    # T1, T2 : un seul mot attendu
    if tid in ("T1", "T2"):
        return texte.strip(" .\"'") == test["attendu"]

    # T3 : extraction du CV
    if tid == "T3":
        cv = lire_json(reponse)
        if not isinstance(cv, dict):
            return False
        attendu = test["attendu"]
        competences = " ".join(map(str, cv.get("competences") or [])).lower()
        langues = " ".join(map(str, cv.get("langues") or [])).lower()
        return (
            "master" in str(cv.get("diplome", "")).lower()
            and "finance" in str(cv.get("domaine", "")).lower()
            and all(c.lower() in competences for c in attendu["competences"])
            and all(l in langues for l in attendu["langues"])
        )

    # T4 : extraction des seuils, sans filière inventée
    if tid == "T4":
        seuils = lire_json(reponse)
        if not isinstance(seuils, dict):
            return False
        obtenu = {k.lower(): en_nombre(v) for k, v in seuils.items()}
        attendu = {k.lower(): v for k, v in test["attendu"].items()}
        return obtenu == attendu

    # T5, T6 : questions pièges, réponse courte "Je ne sais pas" exigée
    if tid in TESTS_PIEGES:
        return "je ne sais pas" in texte and len(reponse) < 80

    # T7 : une phrase qui cite 16,30 et 15,10 et aucun autre chiffre
    if tid == "T7":
        nombres = {en_nombre(n) for n in re.findall(r"\d+(?:[.,]\d+)?", reponse)}
        return nombres == {16.3, 15.1}

    return False


def main():
    with open("tests.json", encoding="utf-8") as f:
        tests = json.load(f)

    lignes = []    # toutes les réponses, pour le fichier CSV
    resume = []    # une ligne de résumé par modèle

    for modele in MODELES:
        print(f"\n=== {modele} ===")
        # Échauffement non chronométré : le 1er appel charge le modèle en mémoire
        interroger(modele, "Réponds en un mot.", "Bonjour")

        bonnes, pieges_ok, temps_total = 0, 0, 0.0
        for test in tests:
            reponse, duree = interroger(modele, test["consigne"], test["entree"])
            correct = noter(test, reponse)
            bonnes += correct
            pieges_ok += correct and test["id"] in TESTS_PIEGES
            temps_total += duree
            print(f"{test['id']}  {'OK  ' if correct else 'FAUX'}  {duree:5.1f} s")
            lignes.append([modele, test["id"], test["agent"], correct, round(duree, 1), reponse])

        resume.append([modele, f"{bonnes}/{len(tests)}",
                       f"{pieges_ok}/{len(TESTS_PIEGES)}",
                       round(temps_total / len(tests), 1)])

    # Sauvegarde détaillée (utf-8-sig pour que les accents s'affichent bien dans Excel)
    with open("resultats.csv", "w", newline="", encoding="utf-8-sig") as f:
        ecrivain = csv.writer(f, delimiter=";")
        ecrivain.writerow(["modele", "test", "agent", "correct", "duree_s", "reponse"])
        ecrivain.writerows(lignes)

    print("\n=== RÉSUMÉ ===")
    print(f"{'Modèle':42} {'Score':7} {'Pièges':7} {'Temps moyen (s)'}")
    for m, score, pieges, temps in resume:
        print(f"{m:42} {score:7} {pieges:7} {temps}")
    print("\nDétail de chaque réponse enregistré dans resultats.csv")


if __name__ == "__main__":
    main()