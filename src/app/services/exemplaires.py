"""Changements de statut des exemplaires."""
from sqlalchemy.orm import Session

from app.models import Exemplaire, StatutExemplaire


def liberer(db: Session, exemplaire: Exemplaire) -> None:
    """Appelée après une annulation, une expiration ou un retour.

    La file d'attente (US09) viendra ici : servir le premier inscrit avant de
    rendre l'exemplaire disponible.
    """
    exemplaire.statut = StatutExemplaire.DISPONIBLE
