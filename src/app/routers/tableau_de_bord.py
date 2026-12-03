"""Consultation des tickets par date et statistiques de la bibliothèque."""
from datetime import date as Date, datetime, time, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.dependances import base_a_jour, exiger_role
from app.horloge import maintenant
from app.models import Exemplaire, Livre, Role, StatutExemplaire, StatutTicket, Ticket
from app.schemas import LivreDemandeSortie, StatsSortie, TicketSortie

router = APIRouter(prefix="/api", tags=["Tableau de bord"])


@router.get(
    "/tickets",
    response_model=list[TicketSortie],
    dependencies=[Depends(exiger_role(Role.BIBLIOTHECAIRE, Role.ADMIN))],
)
def tickets_par_date(
    date: Date | None = Query(None, description="Date des réservations au format AAAA-MM-JJ"),
    db: Session = Depends(base_a_jour),
):
    requete = select(Ticket).order_by(Ticket.date_reservation.desc())
    if date is not None:
        debut = datetime.combine(date, time.min)
        requete = requete.where(Ticket.date_reservation >= debut,
                                Ticket.date_reservation < debut + timedelta(days=1))
    tickets = db.scalars(requete).all()
    return [TicketSortie.depuis(ticket) for ticket in tickets]


@router.get(
    "/stats",
    response_model=StatsSortie,
    dependencies=[Depends(exiger_role(Role.ADMIN))],
)
def statistiques(db: Session = Depends(base_a_jour)):
    def nb(requete):
        return db.scalar(requete) or 0

    par_statut = {
        statut: nb(select(func.count()).select_from(Exemplaire).where(Exemplaire.statut == statut))
        for statut in StatutExemplaire
    }
    reservations = nb(select(func.count()).select_from(Ticket))
    retraits = nb(
        select(func.count())
        .select_from(Ticket)
        .where(Ticket.statut.in_((StatutTicket.RETIRE, StatutTicket.RENDU)))
    )
    livres_demandes = db.execute(
        select(
            Livre.id,
            Livre.titre,
            Livre.auteur,
            func.count(Ticket.id).label("reservations"),
        )
        .join(Exemplaire, Exemplaire.livre_id == Livre.id)
        .join(Ticket, Ticket.exemplaire_id == Exemplaire.id)
        .group_by(Livre.id, Livre.titre, Livre.auteur)
        .order_by(func.count(Ticket.id).desc(), Livre.titre)
        .limit(5)
    ).all()
    return StatsSortie(
        livres=nb(select(func.count()).select_from(Livre).where(Livre.actif.is_(True))),
        exemplaires=sum(par_statut.values()),
        exemplaires_disponibles=par_statut[StatutExemplaire.DISPONIBLE],
        exemplaires_reserves=par_statut[StatutExemplaire.RESERVE],
        exemplaires_empruntes=par_statut[StatutExemplaire.EMPRUNTE],
        tickets_du_jour=nb(
            select(func.count())
            .select_from(Ticket)
            .where(Ticket.date_reservation >= maintenant().replace(
                hour=0, minute=0, second=0, microsecond=0
            ))
        ),
        tickets_en_attente=nb(
            select(func.count())
            .select_from(Ticket)
            .where(Ticket.statut == StatutTicket.EN_ATTENTE)
        ),
        reservations=reservations,
        taux_retrait=round(100 * retraits / reservations, 2) if reservations else 0.0,
        livres_plus_demandes=[
            LivreDemandeSortie(
                livre_id=livre_id,
                titre=titre,
                auteur=auteur,
                reservations=nombre,
            )
            for livre_id, titre, auteur, nombre in livres_demandes
        ],
    )
