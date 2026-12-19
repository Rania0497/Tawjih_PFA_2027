# Connexion unique à la base PostgreSQL, partagée par tout le projet.

import os

from dotenv import find_dotenv, load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

# Lit le fichier .env (cherche aussi dans les dossiers parents)
load_dotenv(find_dotenv())

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL est absent du fichier .env")

# Le moteur : il garde la connexion ouverte vers PostgreSQL
engine = create_engine(DATABASE_URL)

# Fabrique de sessions : une session = une conversation avec la base
SessionLocal = sessionmaker(bind=engine, autoflush=False)


class Base(DeclarativeBase):
    """Classe mère de toutes les tables du projet."""
    pass