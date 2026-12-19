# app/web.py
# Outils partagés par toutes les routes : affichage des pages,
# utilisateur connecté, messages et redirections.

from pathlib import Path
from urllib.parse import quote

from fastapi import Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from app.database import SessionLocal
from app.models.tables import Utilisateur

DOSSIER_APP = Path(__file__).parent
DOSSIER_PHOTOS = DOSSIER_APP / "static" / "img" / "photos"

templates = Jinja2Templates(directory=DOSSIER_APP / "templates")


def photo(nom):
    """Adresse de la photo si le fichier existe, sinon None (le motif de secours s'affiche)."""
    for extension in (".jpg", ".jpeg", ".webp", ".png"):
        if (DOSSIER_PHOTOS / f"{nom}{extension}").exists():
            return f"/static/img/photos/{nom}{extension}"
    return None


# photo() devient utilisable directement dans les templates
templates.env.globals["photo"] = photo


def utilisateur_courant(request: Request):
    """Renvoie l'utilisateur connecté, ou None pour un invité."""
    identifiant = request.session.get("utilisateur_id")
    if not identifiant:
        return None
    with SessionLocal() as db:
        utilisateur = db.get(Utilisateur, identifiant)
    if utilisateur is None:              # compte supprimé entre-temps
        request.session.clear()
    return utilisateur


def message(request: Request, texte: str, genre: str = "succes"):
    """Garde un message à afficher une seule fois sur la page suivante."""
    request.session["message"] = {"texte": texte, "genre": genre}


def rendre(request: Request, nom_template: str, page: str = "", **contexte):
    """Affiche un template avec les informations communes à toutes les pages."""
    contexte.update(
        page=page,
        utilisateur=utilisateur_courant(request),
        message=request.session.pop("message", None),
    )
    return templates.TemplateResponse(request, nom_template, contexte)


def vers(adresse: str):
    """Redirection après un formulaire (303 : le navigateur refait un GET)."""
    return RedirectResponse(adresse, status_code=303)


def vers_connexion(request: Request):
    """Envoie un invité vers la connexion, puis le ramène sur la page demandée."""
    message(request, "Connectez-vous pour accéder à cette page.", "info")
    return vers(f"/connexion?suivant={quote(request.url.path)}")
