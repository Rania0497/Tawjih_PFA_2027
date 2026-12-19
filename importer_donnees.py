# Contrôle puis importe les fichiers CSV de donnees_initiales dans PostgreSQL.
# Étape 1 : vérifie tout. Une seule erreur et rien n'est écrit.
# Étape 2 : importe. Relançable sans créer de doublons (met à jour l'existant).

import csv
import sys
from pathlib import Path

from sqlalchemy import select

from app.database import SessionLocal
from app.models.tables import Ecole, Formation, Seuil, Source

DOSSIER = Path("donnees_initiales")


# ---------- Petits outils de lecture ----------

def lire(nom_fichier):
    """Lit un CSV séparé par ';' et renvoie une liste de dictionnaires."""
    with open(DOSSIER / nom_fichier, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))


def texte(valeur):
    """Case vide devient None (dans la base : vide, jamais inventé)."""
    valeur = (valeur or "").strip()
    return valeur or None


def liste(valeur):
    """'SM|PC|SVT' devient ['SM', 'PC', 'SVT']."""
    return [x.strip() for x in (valeur or "").split("|") if x.strip()]


def nombre(valeur):
    """'14,20' ou '14.2' devient 14.2. Case vide devient None."""
    valeur = texte(valeur)
    return None if valeur is None else float(valeur.replace(",", "."))


def oui_non(valeur):
    """'oui' devient True, 'non' devient False, vide devient None (inconnu)."""
    return {"oui": True, "non": False}.get((valeur or "").strip().lower())


# ---------- Étape 1 : le contrôle ----------

def controler(sources, ecoles, formations, seuils):
    """Renvoie la liste de toutes les erreurs trouvées (vide si tout est bon)."""
    erreurs = []

    def choix(valeur, autorises, ou):
        if valeur not in autorises:
            erreurs.append(f"{ou} : '{valeur}' doit être parmi {autorises}")

    def est_nombre(valeur, ou, entier=False, mini=None, maxi=None, obligatoire=False):
        if texte(valeur) is None:
            if obligatoire:
                erreurs.append(f"{ou} : valeur obligatoire manquante")
            return
        try:
            n = int(valeur) if entier else nombre(valeur)
        except ValueError:
            erreurs.append(f"{ou} : '{valeur}' n'est pas un nombre")
            return
        if (mini is not None and n < mini) or (maxi is not None and n > maxi):
            erreurs.append(f"{ou} : {n} est hors de l'intervalle [{mini}, {maxi}]")

    # Les clés connues, pour vérifier les liens entre fichiers
    cles_sources = {l["cle"] for l in sources}
    cles_ecoles = {l["cle"] for l in ecoles}
    cles_formations = {l["cle"] for l in formations}

    # enumerate(start=2) : la ligne 1 est l'en-tête, donc la 1re donnée est la ligne 2
    for i, l in enumerate(sources, start=2):
        choix(l["type"], ("officielle", "privee"), f"sources.csv ligne {i}")

    for i, l in enumerate(ecoles, start=2):
        ou = f"ecoles.csv ligne {i}"
        choix(l["type"], ("public", "prive"), ou)
        choix(l["source_cle"], cles_sources, ou + " (source_cle)")
        choix((l["reconnue_par_etat"] or "").strip().lower(), ("oui", "non", ""), ou)

    for i, l in enumerate(formations, start=2):
        ou = f"formations.csv ligne {i}"
        choix(l["ecole_cle"], cles_ecoles, ou + " (ecole_cle)")
        choix(l["source_cle"], cles_sources, ou + " (source_cle)")
        est_nombre(l["annee"], ou + " (annee)", entier=True, obligatoire=True)
        est_nombre(l["frais_annuels"], ou + " (frais_annuels)", mini=0)

    for i, l in enumerate(seuils, start=2):
        ou = f"seuils.csv ligne {i}"
        choix(l["formation_cle"], cles_formations, ou + " (formation_cle)")
        choix(l["source_cle"], cles_sources, ou + " (source_cle)")
        choix(l["type"], ("preselection", "admission"), ou)
        choix(l["fiabilite"], ("confirme", "a_confirmer"), ou)
        est_nombre(l["annee"], ou + " (annee)", entier=True, obligatoire=True)
        est_nombre(l["valeur"], ou + " (valeur)", mini=0, maxi=20, obligatoire=True)

    return erreurs


# ---------- Étape 2 : l'import ----------

def trouver_ou_creer(session, modele, **criteres):
    """Cherche une ligne avec ces critères. Si elle n'existe pas, la crée."""
    ligne = session.scalar(select(modele).filter_by(**criteres))
    if ligne is None:
        ligne = modele(**criteres)
        session.add(ligne)
    return ligne


def importer(sources, ecoles, formations, seuils):
    with SessionLocal() as session:
        # Dictionnaires clé lisible vers id de la base
        id_source, id_ecole, id_formation = {}, {}, {}

        for l in sources:
            s = trouver_ou_creer(session, Source, url=l["url"])
            s.nom, s.type = l["nom"], l["type"]
            session.flush()                      # flush : la base donne un id tout de suite
            id_source[l["cle"]] = s.id

        for l in ecoles:
            e = trouver_ou_creer(session, Ecole, nom=l["nom"], ville=texte(l["ville"]))
            e.sigle, e.type = texte(l["sigle"]), l["type"]
            e.site_web, e.telephone = texte(l["site_web"]), texte(l["telephone"])
            e.email, e.adresse = texte(l["email"]), texte(l["adresse"])
            e.reconnue_par_etat = oui_non(l["reconnue_par_etat"])
            e.source_id = id_source[l["source_cle"]]
            session.flush()
            id_ecole[l["cle"]] = e.id

        for l in formations:
            f = trouver_ou_creer(session, Formation, ecole_id=id_ecole[l["ecole_cle"]],
                                 nom=l["nom"], annee=int(l["annee"]))
            f.filieres_bac_acceptees = liste(l["filieres_bac_acceptees"])
            f.duree = texte(l["duree"])
            f.metiers_vises = liste(l["metiers_vises"])
            f.frais_annuels = nombre(l["frais_annuels"])
            f.guide_bourse = texte(l["guide_bourse"])
            f.source_id = id_source[l["source_cle"]]
            session.flush()
            id_formation[l["cle"]] = f.id

        for l in seuils:
            s = trouver_ou_creer(session, Seuil, formation_id=id_formation[l["formation_cle"]],
                                 filiere_bac=l["filiere_bac"], annee=int(l["annee"]),
                                 type=l["type"])
            s.valeur = nombre(l["valeur"])
            s.fiabilite = l["fiabilite"]
            s.source_id = id_source[l["source_cle"]]

        # commit : tout est enregistré d'un coup, ou rien si une erreur survient
        session.commit()

    print("Import terminé :")
    print(f"   {len(sources)} sources, {len(ecoles)} écoles, "
          f"{len(formations)} formations, {len(seuils)} seuils")


def main():
    sources = lire("sources.csv")
    ecoles = lire("ecoles.csv")
    formations = lire("formations.csv")
    seuils = lire("seuils.csv")

    erreurs = controler(sources, ecoles, formations, seuils)
    if erreurs:
        print(f"{len(erreurs)} erreur(s) trouvée(s), rien n'a été importé :")
        for e in erreurs:
            print("   ", e)
        sys.exit(1)

    print("Contrôle réussi, aucune erreur.")
    importer(sources, ecoles, formations, seuils)


if __name__ == "__main__":
    main()