"""Changements de statut des exemplaires."""
from sqlalchemy.orm import Session

from app.models import Exemplaire, StatutExemplaire
from app.services import file_attente


def liberer(db: Session, exemplaire: Exemplaire) -> None:
    """À appeler chaque fois qu'un exemplaire se libère ou arrive au catalogue.

    Il va au premier de la file d'attente ; sinon il redevient disponible.
    La transaction reste à valider par l'appelant.
    """
    db.flush()  # le ticket qui se termine doit être enregistré avant le suivant
    file_attente.verrouiller_files(db)
    if not file_attente.servir(db, exemplaire):
        exemplaire.statut = StatutExemplaire.DISPONIBLE
