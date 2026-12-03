"""Rejoindre une file d'attente, voir sa position, la quitter (US09)."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.dependances import base_a_jour, exiger_role
from app.models import FileAttente, Role, Utilisateur
from app.schemas import PlaceFile
from app.services import file_attente

router = APIRouter(prefix="/api/livres/{livre_id}/file-attente", tags=["file d'attente"])

etudiant = exiger_role(Role.ETUDIANT)


def sortie(db: Session, place: FileAttente) -> PlaceFile:
    return PlaceFile(livre_id=place.livre_id, position=file_attente.rang(db, place),
                     total=file_attente.longueur(db, place.livre_id),
                     date_inscription=place.date_inscription)


@router.post("", status_code=201, response_model=PlaceFile)
def rejoindre(livre_id: int, db: Session = Depends(base_a_jour),
              utilisateur: Utilisateur = Depends(etudiant)):
    """Possible seulement si aucun exemplaire n'est disponible."""
    return sortie(db, file_attente.rejoindre(db, utilisateur, livre_id))


@router.get("/moi", response_model=PlaceFile)
def ma_position(livre_id: int, db: Session = Depends(base_a_jour),
                utilisateur: Utilisateur = Depends(etudiant)):
    return sortie(db, file_attente.ma_place(db, utilisateur, livre_id))


@router.delete("/moi", status_code=204)
def quitter(livre_id: int, db: Session = Depends(base_a_jour),
            utilisateur: Utilisateur = Depends(etudiant)):
    file_attente.quitter(db, utilisateur, livre_id)
