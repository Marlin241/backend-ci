"""Connexion à la base et sessions SQLAlchemy."""
from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import url_base_de_donnees


class Base(DeclarativeBase):
    pass


def creer_moteur(url):
    if str(url).startswith("sqlite"):
        return create_engine(url, connect_args={"check_same_thread": False})
    # pool_pre_ping : on se reconnecte seul après un redémarrage de PostgreSQL.
    return create_engine(url, pool_pre_ping=True, connect_args={"connect_timeout": 3})


moteur = creer_moteur(url_base_de_donnees())
SessionLocale = sessionmaker(bind=moteur, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    """Dépendance FastAPI : une session par requête."""
    with SessionLocale() as session:
        yield session
