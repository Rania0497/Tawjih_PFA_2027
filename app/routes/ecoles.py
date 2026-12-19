# app/routes/ecoles.py
# Recherche d'écoles et fiche école, lues directement dans la base.

from collections import defaultdict

from fastapi import APIRouter, HTTPException, Request
from sqlalchemy import func, select

from app.database import SessionLocal
from app.models.tables import Ecole, Favori, Formation, Seuil, Source, SujetConcours
from app.services.orientation import FILIERES
from app.web import rendre

router = APIRouter()


@router.get("/ecoles")
def recherche_ecoles(request: Request, q: str = "", ville: str = "", type: str = ""):
    with SessionLocal() as db:
        requete = select(Ecole)
        if q:
            requete = requete.where(Ecole.nom.ilike(f"%{q}%") | Ecole.sigle.ilike(f"%{q}%"))
        if ville:
            requete = requete.where(Ecole.ville == ville)
        if type in ("public", "prive"):
            requete = requete.where(Ecole.type == type)
        ecoles = db.scalars(requete.order_by(Ecole.nom)).all()

        # Nombre de formations par école, en une seule requête
        nb_formations = dict(db.execute(
            select(Formation.ecole_id, func.count()).group_by(Formation.ecole_id)).all())
        villes = db.scalars(select(Ecole.ville).where(Ecole.ville.is_not(None)).distinct()).all()

    return rendre(request, "ecoles.html", page="ecoles", ecoles=ecoles,
                  nb_formations=nb_formations, villes=sorted(villes),
                  q=q, ville=ville, type=type)


@router.get("/ecoles/{ecole_id}")
def fiche_ecole(request: Request, ecole_id: int):
    utilisateur_id = request.session.get("utilisateur_id")
    with SessionLocal() as db:
        ecole = db.get(Ecole, ecole_id)
        if ecole is None:
            raise HTTPException(status_code=404)
        source_ecole = db.get(Source, ecole.source_id)
        formations = db.scalars(select(Formation).where(Formation.ecole_id == ecole_id)).all()

        # Pour chaque formation : seuils groupés par année (la plus récente d'abord)
        seuils_par_formation, sources = {}, {}
        for f in formations:
            par_annee = defaultdict(list)
            for s in db.scalars(select(Seuil).where(Seuil.formation_id == f.id)
                                .order_by(Seuil.annee.desc(), Seuil.filiere_bac)).all():
                par_annee[s.annee].append(s)
                sources.setdefault(s.source_id, db.get(Source, s.source_id))
            seuils_par_formation[f.id] = dict(par_annee)

        sujets = db.scalars(select(SujetConcours).where(SujetConcours.ecole_id == ecole_id)
                            .order_by(SujetConcours.annee.desc())).all()
        favoris = set()
        if utilisateur_id:
            favoris = set(db.scalars(select(Favori.formation_id)
                                     .where(Favori.utilisateur_id == utilisateur_id)).all())

    return rendre(request, "ecole.html", page="ecoles", ecole=ecole, source_ecole=source_ecole,
                  formations=formations, seuils_par_formation=seuils_par_formation,
                  sources=sources, sujets=sujets, favoris=favoris, filieres=FILIERES)
