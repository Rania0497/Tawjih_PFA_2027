# app/services/orientation.py
# Classement des formations en sûres, possibles et ambitieuses.
# Règle 1 : les chiffres viennent de la base et sont calculés par Python, jamais par l'IA.

from sqlalchemy import select

from app.models.tables import Ecole, Formation, Seuil, Source

# Écart (en points) entre la moyenne de l'élève et le dernier seuil connu
MARGE_SURE = 1.0        # au moins 1 point au-dessus du seuil
MARGE_AMBITIEUSE = 1.0  # jusqu'à 1 point en dessous du seuil

FILIERES = {
    "SM": "Sciences Mathématiques (A ou B)",
    "PC": "Sciences Physiques et Chimiques",
    "SVT": "Sciences de la Vie et de la Terre",
    "ST": "Sciences et Technologies (STE ou STM)",
    "ECO": "Sciences Économiques et Gestion",
    "LET": "Lettres et Sciences Humaines",
    "PRO": "Baccalauréat Professionnel",
}


def moyenne_preselection(profil):
    """75 % de l'examen national + 25 % de l'examen régional, ou la moyenne générale."""
    if profil.note_national is not None and profil.note_regional is not None:
        return round(0.75 * profil.note_national + 0.25 * profil.note_regional, 2)
    return profil.moyenne_generale


def classer(db, profil):
    """Renvoie (moyenne, liste de recommandations triées) pour un profil bac."""
    moyenne = moyenne_preselection(profil)
    if moyenne is None or not profil.filiere_bac:
        return None, []

    requete = select(Formation, Ecole).join(Ecole, Ecole.id == Formation.ecole_id)
    if profil.budget == "public":
        requete = requete.where(Ecole.type == "public")

    resultats = []
    for formation, ecole in db.execute(requete).all():
        # Le seuil le plus récent pour la filière de l'élève
        seuil = db.scalars(
            select(Seuil)
            .where(Seuil.formation_id == formation.id,
                   Seuil.filiere_bac == profil.filiere_bac,
                   Seuil.type == "preselection")
            .order_by(Seuil.annee.desc())
        ).first()
        if seuil is None:
            continue  # pas de seuil connu : on ne devine pas

        ecart = round(moyenne - seuil.valeur, 2)
        if ecart >= MARGE_SURE:
            categorie = "sure"
        elif ecart >= 0:
            categorie = "possible"
        elif ecart >= -MARGE_AMBITIEUSE:
            categorie = "ambitieuse"
        else:
            continue

        position = "au-dessus du" if ecart >= 0 else "en dessous du"
        explication = (f"Votre moyenne de présélection ({moyenne:.2f}) est {abs(ecart):.2f} "
                       f"point(s) {position} seuil {seuil.annee} ({seuil.valeur:.2f}).")
        source = db.get(Source, seuil.source_id)
        resultats.append({
            "ecole": ecole, "formation": formation, "seuil": seuil, "source": source,
            "categorie": categorie, "ecart": ecart, "explication": explication,
        })

    ordre = {"sure": 0, "possible": 1, "ambitieuse": 2}
    resultats.sort(key=lambda r: (ordre[r["categorie"]], -r["ecart"]))
    return moyenne, resultats
