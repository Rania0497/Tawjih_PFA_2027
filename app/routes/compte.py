# app/routes/compte.py
# Pages réservées aux utilisateurs connectés : tableau de bord, profil,
# recommandations, calendrier, favoris, candidatures et paramètres.

from fastapi import APIRouter, Form, Request
from sqlalchemy import func, select

from app.database import SessionLocal
from app.models.tables import (CalendrierConcours, Candidature, Ecole, Favori, Formation,
                               Offre, ProfilBac, ProfilEmploi, Utilisateur)
from app.services.orientation import FILIERES, classer, moyenne_preselection
from app.services.securite import chiffrer_mot_de_passe, verifier_mot_de_passe
from app.web import message, rendre, utilisateur_courant, vers, vers_connexion

router = APIRouter()


def nombre_ou_vide(valeur: str):
    """'14,5' devient 14.5 ; une case vide devient None ; une note hors de 0 à 20 est refusée."""
    valeur = (valeur or "").strip().replace(",", ".")
    if not valeur:
        return None
    note = float(valeur)
    if not 0 <= note <= 20:
        raise ValueError
    return note


def liste_depuis_texte(valeur: str):
    """'Python, SQL ; Excel' devient ['Python', 'SQL', 'Excel']."""
    return [x.strip() for x in (valeur or "").replace(";", ",").split(",") if x.strip()]


@router.get("/tableau-de-bord")
def tableau_de_bord(request: Request):
    utilisateur = utilisateur_courant(request)
    if utilisateur is None:
        return vers_connexion(request)
    with SessionLocal() as db:
        profil_bac = db.scalar(select(ProfilBac).where(ProfilBac.utilisateur_id == utilisateur.id))
        profil_emploi = db.scalar(select(ProfilEmploi).where(ProfilEmploi.utilisateur_id == utilisateur.id))
        nb_favoris = db.scalar(select(func.count()).select_from(Favori)
                               .where(Favori.utilisateur_id == utilisateur.id))
        nb_candidatures = db.scalar(select(func.count()).select_from(Candidature)
                                    .where(Candidature.utilisateur_id == utilisateur.id))
    profil_complet = (profil_bac is not None and moyenne_preselection(profil_bac) is not None
                      and profil_bac.filiere_bac) if utilisateur.parcours == "bac" \
        else (profil_emploi is not None and bool(profil_emploi.domaine))
    return rendre(request, "tableau_de_bord.html", page="tableau", profil_complet=profil_complet,
                  nb_favoris=nb_favoris, nb_candidatures=nb_candidatures)


@router.get("/profil")
def profil_page(request: Request):
    utilisateur = utilisateur_courant(request)
    if utilisateur is None:
        return vers_connexion(request)
    with SessionLocal() as db:
        profil_bac = db.scalar(select(ProfilBac).where(ProfilBac.utilisateur_id == utilisateur.id))
        profil_emploi = db.scalar(select(ProfilEmploi).where(ProfilEmploi.utilisateur_id == utilisateur.id))
    return rendre(request, "profil.html", page="tableau", profil_bac=profil_bac,
                  profil_emploi=profil_emploi, filieres=FILIERES, erreurs=[])


@router.post("/profil/parcours")
def changer_parcours(request: Request, parcours: str = Form("")):
    utilisateur = utilisateur_courant(request)
    if utilisateur is None:
        return vers_connexion(request)
    if parcours in ("bac", "emploi"):
        with SessionLocal() as db:
            db.get(Utilisateur, utilisateur.id).parcours = parcours
            db.commit()
        message(request, "Votre parcours a été changé.")
    return vers("/profil")


@router.post("/profil/bac")
def enregistrer_profil_bac(request: Request, filiere_bac: str = Form(""),
                           note_national: str = Form(""), note_regional: str = Form(""),
                           moyenne_generale: str = Form(""), ville: str = Form(""),
                           budget: str = Form(""), centres_interet: str = Form("")):
    utilisateur = utilisateur_courant(request)
    if utilisateur is None:
        return vers_connexion(request)
    try:
        notes = [nombre_ou_vide(n) for n in (note_national, note_regional, moyenne_generale)]
    except ValueError:
        message(request, "Les notes doivent être des nombres entre 0 et 20.", "erreur")
        return vers("/profil")
    with SessionLocal() as db:
        profil = db.scalar(select(ProfilBac).where(ProfilBac.utilisateur_id == utilisateur.id))
        if profil is None:
            profil = ProfilBac(utilisateur_id=utilisateur.id)
            db.add(profil)
        profil.filiere_bac = filiere_bac if filiere_bac in FILIERES else None
        profil.note_national, profil.note_regional, profil.moyenne_generale = notes
        profil.ville = ville.strip() or None
        profil.budget = budget if budget in ("public", "prive") else None
        profil.centres_interet = liste_depuis_texte(centres_interet)
        db.commit()
    message(request, "Profil enregistré.")
    return vers("/recommandations")


@router.post("/profil/emploi")
def enregistrer_profil_emploi(request: Request, domaine: str = Form(""),
                              niveau_diplome: str = Form(""), competences: str = Form(""),
                              langues: str = Form(""), pays_vises: str = Form(""),
                              villes_visees: str = Form(""), type_contrat: str = Form("")):
    utilisateur = utilisateur_courant(request)
    if utilisateur is None:
        return vers_connexion(request)
    with SessionLocal() as db:
        profil = db.scalar(select(ProfilEmploi).where(ProfilEmploi.utilisateur_id == utilisateur.id))
        if profil is None:
            profil = ProfilEmploi(utilisateur_id=utilisateur.id)
            db.add(profil)
        profil.domaine = domaine.strip() or None
        profil.niveau_diplome = niveau_diplome.strip() or None
        profil.competences = liste_depuis_texte(competences)
        profil.langues = liste_depuis_texte(langues)
        profil.pays_vises = liste_depuis_texte(pays_vises)
        profil.villes_visees = liste_depuis_texte(villes_visees)
        profil.type_contrat = type_contrat.strip() or None
        db.commit()
    message(request, "Profil enregistré.")
    return vers("/emploi")


@router.get("/recommandations")
def recommandations(request: Request):
    utilisateur = utilisateur_courant(request)
    if utilisateur is None:
        return vers_connexion(request)
    with SessionLocal() as db:
        profil = db.scalar(select(ProfilBac).where(ProfilBac.utilisateur_id == utilisateur.id))
        moyenne, resultats = classer(db, profil) if profil else (None, [])
    return rendre(request, "recommandations.html", page="tableau", profil=profil,
                  moyenne=moyenne, resultats=resultats, filieres=FILIERES)


@router.post("/favoris/{formation_id}")
def basculer_favori(request: Request, formation_id: int, retour: str = Form("/ecoles")):
    utilisateur = utilisateur_courant(request)
    if utilisateur is None:
        return vers_connexion(request)
    with SessionLocal() as db:
        favori = db.scalar(select(Favori).where(Favori.utilisateur_id == utilisateur.id,
                                                Favori.formation_id == formation_id))
        if favori:
            db.delete(favori)
            message(request, "Formation retirée de vos favoris.", "info")
        elif db.get(Formation, formation_id):
            db.add(Favori(utilisateur_id=utilisateur.id, formation_id=formation_id))
            message(request, "Formation ajoutée à vos favoris. Ses dates apparaîtront dans votre calendrier.")
        db.commit()
    return vers(retour if retour.startswith("/") else "/ecoles")


@router.get("/calendrier")
def calendrier(request: Request):
    utilisateur = utilisateur_courant(request)
    if utilisateur is None:
        return vers_connexion(request)
    with SessionLocal() as db:
        lignes = db.execute(
            select(Formation, Ecole, CalendrierConcours)
            .join(Favori, Favori.formation_id == Formation.id)
            .join(Ecole, Ecole.id == Formation.ecole_id)
            .outerjoin(CalendrierConcours, CalendrierConcours.formation_id == Formation.id)
            .where(Favori.utilisateur_id == utilisateur.id)
            .order_by(CalendrierConcours.date_cloture)
        ).all()
    return rendre(request, "calendrier.html", page="tableau", lignes=lignes)


@router.get("/candidatures")
def candidatures(request: Request):
    utilisateur = utilisateur_courant(request)
    if utilisateur is None:
        return vers_connexion(request)
    with SessionLocal() as db:
        lignes = db.execute(
            select(Candidature, Offre).join(Offre, Offre.id == Candidature.offre_id)
            .where(Candidature.utilisateur_id == utilisateur.id)
            .order_by(Candidature.id.desc())
        ).all()
    return rendre(request, "candidatures.html", page="tableau", lignes=lignes)


@router.get("/parametres")
def parametres(request: Request):
    utilisateur = utilisateur_courant(request)
    if utilisateur is None:
        return vers_connexion(request)
    return rendre(request, "parametres.html", page="tableau")


@router.post("/parametres/mot-de-passe")
def changer_mot_de_passe(request: Request, actuel: str = Form(""),
                         nouveau: str = Form(""), confirmation: str = Form("")):
    utilisateur = utilisateur_courant(request)
    if utilisateur is None:
        return vers_connexion(request)
    if not verifier_mot_de_passe(actuel, utilisateur.mot_de_passe_chiffre):
        message(request, "Le mot de passe actuel est incorrect.", "erreur")
    elif len(nouveau) < 8 or nouveau != confirmation:
        message(request, "Le nouveau mot de passe doit faire 8 caractères et être confirmé.", "erreur")
    else:
        with SessionLocal() as db:
            db.get(Utilisateur, utilisateur.id).mot_de_passe_chiffre = chiffrer_mot_de_passe(nouveau)
            db.commit()
        message(request, "Mot de passe modifié.")
    return vers("/parametres")


@router.post("/parametres/supprimer")
def supprimer_compte(request: Request, confirmation: str = Form("")):
    utilisateur = utilisateur_courant(request)
    if utilisateur is None:
        return vers_connexion(request)
    if confirmation != "SUPPRIMER":
        message(request, "Écrivez SUPPRIMER en majuscules pour confirmer.", "erreur")
        return vers("/parametres")
    with SessionLocal() as db:
        # ondelete=CASCADE supprime aussi profils, favoris, candidatures et historique
        db.delete(db.get(Utilisateur, utilisateur.id))
        db.commit()
    request.session.clear()
    message(request, "Votre compte et toutes vos données ont été supprimés.", "info")
    return vers("/")
