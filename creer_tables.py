# Crée dans PostgreSQL toutes les tables décrites dans app/models/tables.py.
# On peut le relancer sans risque : une table qui existe déjà n'est pas touchée.

from app.database import Base, engine
from app.models import tables  # noqa: F401  (l'import suffit à enregistrer les tables)

if __name__ == "__main__":
    Base.metadata.create_all(engine)
    print(f"{len(Base.metadata.tables)} tables présentes dans la base tawjih")
    for nom in sorted(Base.metadata.tables):
        print("  ", nom)