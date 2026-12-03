"""Réglages modifiables par l'administrateur."""
from sqlalchemy.orm import Session

from app.models import Parametre


def valeur(db: Session, cle: str) -> int:
    return db.get(Parametre, cle, populate_existing=True).valeur
