from datetime import date, datetime

from sqlalchemy import (
    Boolean, CheckConstraint, Date, DateTime, Float, ForeignKey,
    Integer, String, Text, UniqueConstraint, func,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


# ---------- Famille 2 : les sources ----------

class Source(Base):
    __tablename__ = "sources"
    __table_args__ = (CheckConstraint("type IN ('officielle', 'privee')"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    url: Mapped[str] = mapped_column(String(500), unique=True)
    nom: Mapped[str] = mapped_column(String(200))
    type: Mapped[str] = mapped_column(String(20))
    date_derniere_collecte: Mapped[datetime | None] = mapped_column(DateTime)
    statut: Mapped[str] = mapped_column(String(20), default="fonctionne")


# ---------- Famille 1 : les utilisateurs ----------

class Utilisateur(Base):
    __tablename__ = "utilisateurs"
    __table_args__ = (CheckConstraint("parcours IN ('bac', 'emploi')"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True)
    mot_de_passe_chiffre: Mapped[str] = mapped_column(String(255))  # jamais en clair
    nom: Mapped[str | None] = mapped_column(String(100))
    parcours: Mapped[str | None] = mapped_column(String(10))
    langue: Mapped[str] = mapped_column(String(5), default="fr")
    date_creation: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class ProfilBac(Base):
    __tablename__ = "profils_bac"
    __table_args__ = (CheckConstraint("budget IN ('public', 'prive')"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    # unique=True : un utilisateur a un seul profil bac
    utilisateur_id: Mapped[int] = mapped_column(
        ForeignKey("utilisateurs.id", ondelete="CASCADE"), unique=True)
    filiere_bac: Mapped[str | None] = mapped_column(String(50))
    note_regional: Mapped[float | None] = mapped_column(Float)
    note_national: Mapped[float | None] = mapped_column(Float)
    moyenne_generale: Mapped[float | None] = mapped_column(Float)
    ville: Mapped[str | None] = mapped_column(String(100))
    budget: Mapped[str | None] = mapped_column(String(20))
    centres_interet: Mapped[list] = mapped_column(JSONB, default=list)


class ProfilEmploi(Base):
    __tablename__ = "profils_emploi"

    id: Mapped[int] = mapped_column(primary_key=True)
    utilisateur_id: Mapped[int] = mapped_column(
        ForeignKey("utilisateurs.id", ondelete="CASCADE"), unique=True)
    domaine: Mapped[str | None] = mapped_column(String(100))
    niveau_diplome: Mapped[str | None] = mapped_column(String(100))
    competences: Mapped[list] = mapped_column(JSONB, default=list)
    experiences: Mapped[list] = mapped_column(JSONB, default=list)
    langues: Mapped[list] = mapped_column(JSONB, default=list)
    pays_vises: Mapped[list] = mapped_column(JSONB, default=list)
    villes_visees: Mapped[list] = mapped_column(JSONB, default=list)
    type_contrat: Mapped[str | None] = mapped_column(String(50))
    fichier_cv: Mapped[str | None] = mapped_column(String(500))
    # Le CV traduit en nombres par bge-m3 (comparé en Python, pgvector plus tard)
    vecteur_cv: Mapped[list[float] | None] = mapped_column(ARRAY(Float))


# ---------- Famille 3 : l'orientation ----------

class Ecole(Base):
    __tablename__ = "ecoles"
    __table_args__ = (CheckConstraint("type IN ('public', 'prive')"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    nom: Mapped[str] = mapped_column(String(255))
    sigle: Mapped[str | None] = mapped_column(String(50))
    type: Mapped[str] = mapped_column(String(20))
    ville: Mapped[str | None] = mapped_column(String(100))
    site_web: Mapped[str | None] = mapped_column(String(500))
    telephone: Mapped[str | None] = mapped_column(String(50))
    email: Mapped[str | None] = mapped_column(String(255))
    adresse: Mapped[str | None] = mapped_column(Text)
    reconnue_par_etat: Mapped[bool | None] = mapped_column(Boolean)
    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id"))


class Formation(Base):
    __tablename__ = "formations"

    id: Mapped[int] = mapped_column(primary_key=True)
    ecole_id: Mapped[int] = mapped_column(ForeignKey("ecoles.id", ondelete="CASCADE"))
    nom: Mapped[str] = mapped_column(String(255))
    filieres_bac_acceptees: Mapped[list] = mapped_column(JSONB, default=list)
    duree: Mapped[str | None] = mapped_column(String(50))
    metiers_vises: Mapped[list] = mapped_column(JSONB, default=list)
    frais_annuels: Mapped[float | None] = mapped_column(Float)  # vide = gratuit ou inconnu
    guide_bourse: Mapped[str | None] = mapped_column(Text)
    annee: Mapped[int] = mapped_column(Integer)
    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id"))


class Seuil(Base):
    __tablename__ = "seuils"
    __table_args__ = (
        CheckConstraint("type IN ('preselection', 'admission')"),
        CheckConstraint("fiabilite IN ('confirme', 'a_confirmer')"),
        # Un seul seuil par formation, filière, année et type : pas de doublon
        UniqueConstraint("formation_id", "filiere_bac", "annee", "type"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    formation_id: Mapped[int] = mapped_column(ForeignKey("formations.id", ondelete="CASCADE"))
    filiere_bac: Mapped[str] = mapped_column(String(50))
    annee: Mapped[int] = mapped_column(Integer)
    valeur: Mapped[float] = mapped_column(Float)
    type: Mapped[str] = mapped_column(String(20))
    fiabilite: Mapped[str] = mapped_column(String(20), default="confirme")
    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id"))


class CalendrierConcours(Base):
    __tablename__ = "calendrier_concours"

    id: Mapped[int] = mapped_column(primary_key=True)
    formation_id: Mapped[int] = mapped_column(ForeignKey("formations.id", ondelete="CASCADE"))
    annee: Mapped[int] = mapped_column(Integer)
    date_ouverture: Mapped[date | None] = mapped_column(Date)
    date_cloture: Mapped[date | None] = mapped_column(Date)
    date_concours: Mapped[date | None] = mapped_column(Date)
    plateforme_candidature: Mapped[str | None] = mapped_column(String(500))
    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id"))


class SujetConcours(Base):
    __tablename__ = "sujets_concours"
    __table_args__ = (CheckConstraint("type_source IN ('officielle', 'privee')"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    ecole_id: Mapped[int] = mapped_column(ForeignKey("ecoles.id", ondelete="CASCADE"))
    annee: Mapped[int] = mapped_column(Integer)
    matiere: Mapped[str] = mapped_column(String(100))
    fichier_pdf: Mapped[str | None] = mapped_column(String(500))   # vide si source privée
    fichier_corrige: Mapped[str | None] = mapped_column(String(500))
    lien_origine: Mapped[str] = mapped_column(String(500))
    type_source: Mapped[str] = mapped_column(String(20))
    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id"))


# ---------- Famille 4 : l'emploi ----------

class Offre(Base):
    __tablename__ = "offres"

    id: Mapped[int] = mapped_column(primary_key=True)
    titre: Mapped[str] = mapped_column(String(255))
    entreprise: Mapped[str | None] = mapped_column(String(255))
    pays: Mapped[str | None] = mapped_column(String(100))
    ville: Mapped[str | None] = mapped_column(String(100))
    type_contrat: Mapped[str | None] = mapped_column(String(50))
    description: Mapped[str | None] = mapped_column(Text)
    competences_requises: Mapped[list] = mapped_column(JSONB, default=list)
    langue: Mapped[str | None] = mapped_column(String(10))
    lien_offre: Mapped[str] = mapped_column(String(500), unique=True)  # évite les doublons
    email_officiel: Mapped[str | None] = mapped_column(String(255))
    page_carriere: Mapped[str | None] = mapped_column(String(500))
    lien_profil_recruteur: Mapped[str | None] = mapped_column(String(500))  # lien seulement
    date_publication: Mapped[date | None] = mapped_column(Date)
    date_collecte: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    vecteur_offre: Mapped[list[float] | None] = mapped_column(ARRAY(Float))
    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id"))


class Candidature(Base):
    __tablename__ = "candidatures"
    __table_args__ = (CheckConstraint(
        "statut IN ('preparee', 'envoyee', 'relancee', 'entretien', 'refusee', 'acceptee')"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    utilisateur_id: Mapped[int] = mapped_column(ForeignKey("utilisateurs.id", ondelete="CASCADE"))
    offre_id: Mapped[int] = mapped_column(ForeignKey("offres.id"))
    cv_adapte: Mapped[str | None] = mapped_column(String(500))
    lettre: Mapped[str | None] = mapped_column(Text)
    statut: Mapped[str] = mapped_column(String(20), default="preparee")
    date_envoi: Mapped[datetime | None] = mapped_column(DateTime)
    date_relance: Mapped[datetime | None] = mapped_column(DateTime)


# ---------- Famille 5 : le suivi personnel ----------

class Favori(Base):
    __tablename__ = "favoris"
    __table_args__ = (UniqueConstraint("utilisateur_id", "formation_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    utilisateur_id: Mapped[int] = mapped_column(ForeignKey("utilisateurs.id", ondelete="CASCADE"))
    formation_id: Mapped[int] = mapped_column(ForeignKey("formations.id", ondelete="CASCADE"))


class Rappel(Base):
    __tablename__ = "rappels"
    __table_args__ = (CheckConstraint("type IN ('concours', 'offre')"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    utilisateur_id: Mapped[int] = mapped_column(ForeignKey("utilisateurs.id", ondelete="CASCADE"))
    type: Mapped[str] = mapped_column(String(20))
    element_id: Mapped[int] = mapped_column(Integer)  # id du concours ou de l'offre
    date_prevue: Mapped[datetime] = mapped_column(DateTime)
    envoye: Mapped[bool] = mapped_column(Boolean, default=False)


class Entrainement(Base):
    __tablename__ = "entrainements"

    id: Mapped[int] = mapped_column(primary_key=True)
    utilisateur_id: Mapped[int] = mapped_column(ForeignKey("utilisateurs.id", ondelete="CASCADE"))
    sujet_id: Mapped[int | None] = mapped_column(ForeignKey("sujets_concours.id"))
    question: Mapped[str] = mapped_column(Text)
    reponse_eleve: Mapped[str | None] = mapped_column(Text)
    correction: Mapped[str | None] = mapped_column(Text)
    verifiee_par_python: Mapped[bool] = mapped_column(Boolean, default=False)
    date: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class Conversation(Base):
    __tablename__ = "conversations"

    id: Mapped[int] = mapped_column(primary_key=True)
    utilisateur_id: Mapped[int] = mapped_column(ForeignKey("utilisateurs.id", ondelete="CASCADE"))
    message: Mapped[str] = mapped_column(Text)
    reponse: Mapped[str] = mapped_column(Text)
    agents_utilises: Mapped[list] = mapped_column(JSONB, default=list)
    date: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())