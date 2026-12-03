"""Réglages modifiables par l'administrateur."""
from sqlalchemy.orm import Session

from app.models import Parametre


def valeur(db: Session, cle: str) -> int:
    return db.get(Parametre, cle, populate_existing=True).valeur


def enregistrer(db: Session, valeurs: dict[str, int]) -> None:
    """Les nouveaux réglages valent pour les tickets créés ensuite."""
    for cle, nouvelle in valeurs.items():
        db.get(Parametre, cle).valeur = nouvelle
    db.commit()
