"""Notifications dans l'application (US13). Elles sont créées par la file d'attente."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.dependances import base_a_jour, exiger_role
from app.models import Notification, Role, Ticket, Utilisateur
from app.schemas import NotificationSortie

router = APIRouter(prefix="/api/notifications", tags=["notifications"])

etudiant = exiger_role(Role.ETUDIANT)


def sortie(db: Session, notification: Notification) -> NotificationSortie:
    ticket = db.get(Ticket, notification.ticket_id) if notification.ticket_id else None
    return NotificationSortie(
        id=notification.id, message=notification.message, lue=notification.lue,
        date_creation=notification.date_creation, ticket_code=ticket.code if ticket else None,
    )


@router.get("", response_model=list[NotificationSortie])
def mes_notifications(db: Session = Depends(base_a_jour),
                      utilisateur: Utilisateur = Depends(etudiant)):
    requete = (
        select(Notification)
        .where(Notification.utilisateur_id == utilisateur.id)
        .order_by(Notification.date_creation.desc(), Notification.id.desc())
    )
    return [sortie(db, n) for n in db.scalars(requete)]


@router.patch("/{identifiant}/lue", response_model=NotificationSortie)
def marquer_lue(identifiant: int, db: Session = Depends(base_a_jour),
                utilisateur: Utilisateur = Depends(etudiant)):
    notification = db.get(Notification, identifiant)
    if notification is None or notification.utilisateur_id != utilisateur.id:
        raise HTTPException(404, "Notification introuvable")
    notification.lue = True
    db.commit()
    return sortie(db, notification)
