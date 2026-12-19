# app/routes/auth.py
# Inscription, connexion et déconnexion.

import re

from fastapi import APIRouter, Form, Request
from sqlalchemy import select

from app.database import SessionLocal
from app.models.tables import Utilisateur
from app.services.securite import chiffrer_mot_de_passe, verifier_mot_de_passe
from app.web import message, rendre, vers

router = APIRouter()

EMAIL_VALIDE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def suivant_sur(suivant: str) -> str:
    """N'accepte qu'une adresse interne au site (évite les redirections vers un autre site)."""
    return suivant if suivant.startswith("/") and not suivant.startswith("//") else "/tableau-de-bord"


@router.get("/inscription")
def inscription_page(request: Request):
    return rendre(request, "inscription.html", valeurs={}, erreurs=[])


@router.post("/inscription")
def inscription(request: Request,
                nom: str = Form(""), email: str = Form(""),
                mot_de_passe: str = Form(""), confirmation: str = Form(""),
                parcours: str = Form(""), consentement: str = Form("")):
    email = email.strip().lower()
    erreurs = []
    if not nom.strip():
        erreurs.append("Indiquez votre nom.")
    if not EMAIL_VALIDE.match(email):
        erreurs.append("L'adresse e-mail n'est pas valide.")
    if len(mot_de_passe) < 8:
        erreurs.append("Le mot de passe doit contenir au moins 8 caractères.")
    if mot_de_passe != confirmation:
        erreurs.append("Les deux mots de passe ne sont pas identiques.")
    if parcours not in ("bac", "emploi"):
        erreurs.append("Choisissez votre situation.")
    if consentement != "oui":
        erreurs.append("Vous devez accepter l'utilisation de vos données pour créer un compte.")

    with SessionLocal() as db:
        if not erreurs and db.scalar(select(Utilisateur).where(Utilisateur.email == email)):
            erreurs.append("Un compte existe déjà avec cette adresse e-mail.")
        if erreurs:
            valeurs = {"nom": nom, "email": email, "parcours": parcours}
            return rendre(request, "inscription.html", valeurs=valeurs, erreurs=erreurs)

        utilisateur = Utilisateur(nom=nom.strip(), email=email, parcours=parcours,
                                  mot_de_passe_chiffre=chiffrer_mot_de_passe(mot_de_passe))
        db.add(utilisateur)
        db.commit()
        request.session["utilisateur_id"] = utilisateur.id

    message(request, "Votre compte est créé. Complétez votre profil pour obtenir vos recommandations.")
    return vers("/profil")


@router.get("/connexion")
def connexion_page(request: Request, suivant: str = "/tableau-de-bord"):
    return rendre(request, "connexion.html", suivant=suivant_sur(suivant), email="", erreur=None)


@router.post("/connexion")
def connexion(request: Request, email: str = Form(""), mot_de_passe: str = Form(""),
              suivant: str = Form("/tableau-de-bord")):
    email = email.strip().lower()
    with SessionLocal() as db:
        utilisateur = db.scalar(select(Utilisateur).where(Utilisateur.email == email))
    if utilisateur is None or not verifier_mot_de_passe(mot_de_passe, utilisateur.mot_de_passe_chiffre):
        # Message volontairement vague : on ne dit pas si c'est l'e-mail ou le mot de passe
        return rendre(request, "connexion.html", suivant=suivant_sur(suivant), email=email,
                      erreur="E-mail ou mot de passe incorrect.")
    request.session.clear()
    request.session["utilisateur_id"] = utilisateur.id
    message(request, f"Bienvenue {utilisateur.nom}.")
    return vers(suivant_sur(suivant))


@router.post("/deconnexion")
def deconnexion(request: Request):
    request.session.clear()
    message(request, "Vous êtes déconnecté. Vous pouvez continuer en invité.", "info")
    return vers("/")
