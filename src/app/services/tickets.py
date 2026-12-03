"""Règles métier des tickets (cahier des charges, section 5).

Les verrous « FOR UPDATE » de PostgreSQL empêchent deux requêtes simultanées de
prendre le même exemplaire ou de dépasser le quota.
"""
import secrets
from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.horloge import maintenant
from app.models import Exemplaire, Livre, Role, StatutExemplaire, StatutTicket, Ticket, Utilisateur
from app.services import exemplaires, parametres

STATUTS_ACTIFS = (StatutTicket.EN_ATTENTE, StatutTicket.RETIRE)
# Sans 0/O, 1/I/L ni U : le code se lit et se dicte sans erreur au guichet.
ALPHABET = "23456789ABCDEFGHJKMNPQRSTVWXYZ"


def appliquer_expirations(db: Session) -> None:
    """Expire les tickets non retirés à temps et libère leurs exemplaires."""
    echus = db.scalars(
        select(Ticket)
        .where(Ticket.statut == StatutTicket.EN_ATTENTE, Ticket.date_expiration <= maintenant())
        .order_by(Ticket.date_expiration)
        # skip_locked : un ticket en cours de traitement ailleurs sera revu plus tard.
        .with_for_update(skip_locked=True)
        .execution_options(populate_existing=True)
    ).all()
    for ticket in echus:
        ticket.statut = StatutTicket.EXPIRE
        exemplaires.liberer(db, verrouiller_exemplaire(db, ticket.exemplaire_id))
    db.commit()


def reserver(db: Session, etudiant: Utilisateur, livre_id: int) -> Ticket:
    # Les réservations d'un même étudiant passent une par une : le quota tient.
    db.execute(select(Utilisateur.id).where(Utilisateur.id == etudiant.id).with_for_update())

    livre = db.get(Livre, livre_id, populate_existing=True)
    if livre is None or not livre.actif:
        raise HTTPException(404, "Livre introuvable")

    livres_en_cours = db.scalars(
        select(Exemplaire.livre_id)
        .join(Ticket, Ticket.exemplaire_id == Exemplaire.id)
        .where(Ticket.utilisateur_id == etudiant.id, Ticket.statut.in_(STATUTS_ACTIFS))
    ).all()
    if livre_id in livres_en_cours:
        raise HTTPException(409, "Vous avez déjà un ticket actif pour ce livre")
    quota = parametres.valeur(db, "quota_tickets")
    if len(livres_en_cours) >= quota:
        raise HTTPException(409, f"Quota atteint : {quota} tickets actifs au maximum")

    exemplaire = db.scalar(
        select(Exemplaire)
        .where(Exemplaire.livre_id == livre_id, Exemplaire.statut == StatutExemplaire.DISPONIBLE)
        .order_by(Exemplaire.id)
        .limit(1)
        .with_for_update(skip_locked=True)
        .execution_options(populate_existing=True)
    )
    if exemplaire is None:
        raise HTTPException(409, "Aucun exemplaire disponible pour ce livre")

    ticket = creer_ticket(db, etudiant.id, exemplaire)
    db.commit()
    return ticket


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
    return ticket


def nouveau_code(db: Session, annee: int) -> str:
    while True:
        code = f"BIB-{annee}-" + "".join(secrets.choice(ALPHABET) for _ in range(6))
        if db.scalar(select(Ticket.id).where(Ticket.code == code)) is None:
            return code


def trouver(db: Session, code: str, demandeur: Utilisateur, verrouiller: bool = False) -> Ticket:
    """Un étudiant ne voit que ses tickets ; les autres lui sont « introuvables »."""
    requete = select(Ticket).where(Ticket.code == code.strip().upper())
    if verrouiller:
        requete = requete.with_for_update().execution_options(populate_existing=True)
    ticket = db.scalar(requete)
    etranger = ticket is not None and demandeur.role == Role.ETUDIANT and ticket.utilisateur_id != demandeur.id
    if ticket is None or etranger:
        raise HTTPException(404, "Ticket introuvable")
    return ticket


def verrouiller_exemplaire(db: Session, exemplaire_id: int) -> Exemplaire:
    return db.get(Exemplaire, exemplaire_id, with_for_update=True, populate_existing=True)


def exiger_statut(ticket: Ticket, attendu: StatutTicket, action: str) -> None:
    if ticket.statut != attendu:
        libelle = {
            StatutTicket.EN_ATTENTE: "en attente de retrait", StatutTicket.RETIRE: "retiré",
            StatutTicket.RENDU: "rendu", StatutTicket.ANNULE: "annulé", StatutTicket.EXPIRE: "expiré",
        }[ticket.statut]
        raise HTTPException(409, f"{action} impossible : le ticket est {libelle}")


def annuler(db: Session, code: str, etudiant: Utilisateur) -> Ticket:
    ticket = trouver(db, code, etudiant, verrouiller=True)
    exiger_statut(ticket, StatutTicket.EN_ATTENTE, "Annulation")
    ticket.statut = StatutTicket.ANNULE
    exemplaires.liberer(db, verrouiller_exemplaire(db, ticket.exemplaire_id))
    db.commit()
    return ticket


def valider_retrait(db: Session, code: str, agent: Utilisateur) -> Ticket:
    ticket = trouver(db, code, agent, verrouiller=True)
    exiger_statut(ticket, StatutTicket.EN_ATTENTE, "Retrait")
    instant = maintenant()
    if ticket.date_expiration <= instant:
        raise HTTPException(409, "Retrait impossible : le ticket est expiré")
    ticket.statut = StatutTicket.RETIRE
    ticket.date_retrait = instant
    ticket.date_retour_prevue = instant + timedelta(days=parametres.valeur(db, "duree_pret_j"))
    verrouiller_exemplaire(db, ticket.exemplaire_id).statut = StatutExemplaire.EMPRUNTE
    db.commit()
    return ticket


def enregistrer_retour(db: Session, code: str, agent: Utilisateur) -> Ticket:
    ticket = trouver(db, code, agent, verrouiller=True)
    exiger_statut(ticket, StatutTicket.RETIRE, "Retour")
    ticket.statut = StatutTicket.RENDU
    ticket.date_retour = maintenant()
    exemplaires.liberer(db, verrouiller_exemplaire(db, ticket.exemplaire_id))
    db.commit()
    return ticket
