"""Tickets du jour (US10) et statistiques (US12), pour le personnel."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from fastapi import APIRouter, Depends

from app.dependances import base_a_jour, exiger_role
from app.horloge import maintenant
from app.models import Exemplaire, Livre, Role, StatutExemplaire, StatutTicket, Ticket
from app.schemas import StatsSortie, TicketSortie

router = APIRouter(
    prefix="/api",
    tags=["Tableau de bord"],
    dependencies=[Depends(exiger_role(Role.BIBLIOTHECAIRE, Role.ADMIN))],
)


def _debut_du_jour():
    return maintenant().replace(hour=0, minute=0, second=0, microsecond=0)


@router.get("/admin/tickets-du-jour", response_model=list[TicketSortie])
def tickets_du_jour(db: Session = Depends(base_a_jour)):
    tickets = db.scalars(
        select(Ticket)
        .where(Ticket.date_reservation >= _debut_du_jour())
        .order_by(Ticket.date_reservation.desc())
    ).all()
    return [TicketSortie.depuis(t) for t in tickets]


@router.get("/stats", response_model=StatsSortie)
def statistiques(db: Session = Depends(base_a_jour)):
    def nb(requete):
        return db.scalar(requete) or 0

    par_statut = {
        statut: nb(select(func.count()).select_from(Exemplaire).where(Exemplaire.statut == statut))
        for statut in StatutExemplaire
    }
    return StatsSortie(
        livres=nb(select(func.count()).select_from(Livre).where(Livre.actif.is_(True))),
        exemplaires=sum(par_statut.values()),
        exemplaires_disponibles=par_statut[StatutExemplaire.DISPONIBLE],
        exemplaires_reserves=par_statut[StatutExemplaire.RESERVE],
        exemplaires_empruntes=par_statut[StatutExemplaire.EMPRUNTE],
        tickets_du_jour=nb(
            select(func.count()).select_from(Ticket).where(Ticket.date_reservation >= _debut_du_jour())
        ),
        tickets_en_attente=nb(
            select(func.count()).select_from(Ticket).where(Ticket.statut == StatutTicket.EN_ATTENTE)
        ),
    )
