# app/routes/pages.py
# Pages publiques : accueil, emploi, informations, et pages des agents à venir.

from fastapi import APIRouter, HTTPException, Request
from sqlalchemy import select

from app.database import SessionLocal
from app.models.tables import Offre, Source
from app.web import rendre

router = APIRouter()


@router.get("/")
def accueil(request: Request):
    return rendre(request, "accueil.html", page="accueil")


@router.get("/emploi")
def emploi(request: Request, q: str = "", pays: str = ""):
    """Liste des offres actives de la base (vide tant que l'Agent Veille Emploi n'a pas tourné)."""
    with SessionLocal() as db:
        requete = select(Offre).where(Offre.active.is_(True))
        if q:
            requete = requete.where(Offre.titre.ilike(f"%{q}%"))
        if pays:
            requete = requete.where(Offre.pays == pays)
        offres = db.scalars(requete.order_by(Offre.date_collecte.desc())).all()
        tous_pays = db.scalars(select(Offre.pays).where(Offre.pays.is_not(None)).distinct()).all()
    return rendre(request, "emploi.html", page="emploi", offres=offres,
                  q=q, pays=pays, tous_pays=sorted(tous_pays))


@router.get("/offres/{offre_id}")
def fiche_offre(request: Request, offre_id: int):
    with SessionLocal() as db:
        offre = db.get(Offre, offre_id)
        if offre is None:
            raise HTTPException(status_code=404)
        source = db.get(Source, offre.source_id)
    return rendre(request, "offre.html", page="emploi", offre=offre, source=source)


# Pages des agents qui arrivent dans les prochaines étapes.
# Elles expliquent honnêtement ce qui viendra, sans faux boutons.
A_VENIR = {
    "assistant": ("Assistant", "assistant",
                  "Posez vos questions sur les écoles, les concours ou l'emploi. L'Orchestrateur "
                  "transmettra votre demande aux agents spécialisés, et vous verrez lequel travaille.",
                  "Étape 13, l'Orchestrateur et l'assistant conversationnel"),
    "entrainement": ("Entraînement aux concours", "ecoles",
                     "Choisissez un concours, recevez des exercices du même style que les anciens "
                     "sujets et demandez une correction détaillée, vérifiée par le calcul.",
                     "Étape 15, l'Agent Concours et l'Agent Entraînement"),
    "entretien": ("Simulation d'entretien", "emploi",
                  "Choisissez une offre et entraînez-vous. L'agent pose des questions sur le "
                  "poste et vous donne un retour sur chaque réponse.",
                  "Étape 22, l'Agent Entretien"),
}


@router.get("/assistant")
@router.get("/entrainement")
@router.get("/entretien")
def page_a_venir(request: Request):
    cle = request.url.path.strip("/")
    titre, page, description, etape = A_VENIR[cle]
    return rendre(request, "a_venir.html", page=page, titre=titre,
                  description=description, etape=etape)


@router.get("/a-propos")
def a_propos(request: Request):
    return rendre(request, "a_propos.html", page="a-propos")


@router.get("/confidentialite")
def confidentialite(request: Request):
    return rendre(request, "confidentialite.html")


@router.get("/conditions")
def conditions(request: Request):
    return rendre(request, "conditions.html")
