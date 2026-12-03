"""Émission des tickets, partagée par la réservation et la file d'attente."""
import secrets
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.horloge import maintenant
from app.models import Exemplaire, StatutExemplaire, StatutTicket, Ticket
from app.services import parametres

STATUTS_ACTIFS = (StatutTicket.EN_ATTENTE, StatutTicket.RETIRE)
# Sans 0/O, 1/I/L ni U : le code se lit et se dicte sans erreur au guichet.
ALPHABET = "23456789ABCDEFGHJKMNPQRSTVWXYZ"


def livres_en_cours(db: Session, utilisateur_id: int) -> list[int]:
    """Un identifiant de livre par ticket actif de l'étudiant."""
    return list(db.scalars(
        select(Exemplaire.livre_id)
        .join(Ticket, Ticket.exemplaire_id == Exemplaire.id)
        .where(Ticket.utilisateur_id == utilisateur_id, Ticket.statut.in_(STATUTS_ACTIFS))
    ))


def creer_ticket(db: Session, utilisateur_id: int, exemplaire: Exemplaire) -> Ticket:
    """Bloque l'exemplaire (déjà verrouillé) et émet le ticket, sans valider la transaction."""
    instant = maintenant()
    exemplaire.statut = StatutExemplaire.RESERVE
    ticket = Ticket(
        code=nouveau_code(db, instant.year),
        utilisateur_id=utilisateur_id,
        exemplaire_id=exemplaire.id,
        date_reservation=instant,
        date_expiration=instant + timedelta(hours=parametres.valeur(db, "duree_validite_h")),
    )
    db.add(ticket)
    db.flush()
    return ticket


def nouveau_code(db: Session, annee: int) -> str:
    while True:
        code = f"BIB-{annee}-" + "".join(secrets.choice(ALPHABET) for _ in range(6))
        if db.scalar(select(Ticket.id).where(Ticket.code == code)) is None:
            return code
