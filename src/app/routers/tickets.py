"""Réservation, consultation, retrait et retour (US03 à US06, US08)."""
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import schemas
from app.dependances import base_a_jour, exiger_role
from app.models import Role, Ticket, Utilisateur
from app.schemas import TicketSortie
from app.services import tickets

router = APIRouter(prefix="/api/tickets", tags=["tickets"])

etudiant = exiger_role(Role.ETUDIANT)
bibliothecaire = exiger_role(Role.BIBLIOTHECAIRE)
etudiant_ou_bibliothecaire = exiger_role(Role.ETUDIANT, Role.BIBLIOTHECAIRE)


@router.post("", status_code=201, response_model=TicketSortie)
def reserver(demande: schemas.DemandeReservation, db: Session = Depends(base_a_jour),
             utilisateur: Utilisateur = Depends(etudiant)):
    """Réserve un exemplaire et crée le ticket virtuel."""
    return TicketSortie.depuis(tickets.reserver(db, utilisateur, demande.livre_id))


@router.get("/moi", response_model=list[TicketSortie])
def mes_tickets(db: Session = Depends(base_a_jour), utilisateur: Utilisateur = Depends(etudiant)):
    requete = (
        select(Ticket)
        .where(Ticket.utilisateur_id == utilisateur.id)
        .order_by(Ticket.date_reservation.desc(), Ticket.id.desc())
    )
    return [TicketSortie.depuis(t) for t in db.scalars(requete)]


@router.get("/{code}", response_model=TicketSortie)
def consulter(code: str, db: Session = Depends(base_a_jour),
              utilisateur: Utilisateur = Depends(etudiant_ou_bibliothecaire)):
    return TicketSortie.depuis(tickets.trouver(db, code, utilisateur))


@router.patch("/{code}/annuler", response_model=TicketSortie)
def annuler(code: str, db: Session = Depends(base_a_jour),
            utilisateur: Utilisateur = Depends(etudiant)):
    return TicketSortie.depuis(tickets.annuler(db, code, utilisateur))


@router.patch("/{code}/valider", response_model=TicketSortie)
def valider(code: str, db: Session = Depends(base_a_jour),
            agent: Utilisateur = Depends(bibliothecaire)):
    """Remet le livre à l'étudiant : le ticket passe à « Retiré »."""
    return TicketSortie.depuis(tickets.valider_retrait(db, code, agent))


@router.patch("/{code}/retour", response_model=TicketSortie)
def retour(code: str, db: Session = Depends(base_a_jour),
           agent: Utilisateur = Depends(bibliothecaire)):
    return TicketSortie.depuis(tickets.enregistrer_retour(db, code, agent))
