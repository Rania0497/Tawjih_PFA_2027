# app/main.py
# Point d'entrée du site Tawjih : crée l'application, branche les sessions,
# les fichiers statiques et toutes les routes.

import os

from dotenv import find_dotenv, load_dotenv
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.sessions import SessionMiddleware

from app.routes import auth, compte, ecoles, pages
from app.web import DOSSIER_APP, rendre

load_dotenv(find_dotenv())

CLE_SECRETE = os.getenv("SECRET_KEY")
if not CLE_SECRETE:
    raise RuntimeError("SECRET_KEY est absent du fichier .env")

app = FastAPI(title="Tawjih")

# La session est un cookie signé : il retient qui est connecté.
# Un invité n'a rien dans sa session, donc rien n'est sauvegardé pour lui.
app.add_middleware(SessionMiddleware, secret_key=CLE_SECRETE,
                   same_site="lax", max_age=7 * 24 * 3600)

app.mount("/static", StaticFiles(directory=DOSSIER_APP / "static"), name="static")

# Chaque fichier de routes gère une partie du site
app.include_router(pages.router)
app.include_router(auth.router)
app.include_router(compte.router)
app.include_router(ecoles.router)


@app.exception_handler(StarletteHTTPException)
async def page_erreur(request: Request, exc: StarletteHTTPException):
    """Affiche une page d'erreur au style du site au lieu du texte brut."""
    titre = "Page introuvable" if exc.status_code == 404 else "Une erreur est survenue"
    reponse = rendre(request, "erreur.html", titre=titre, code=exc.status_code)
    reponse.status_code = exc.status_code
    return reponse
