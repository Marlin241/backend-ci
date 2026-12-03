"""File d'attente (US09) : premier arrivé, premier servi.

Rejoindre une file et libérer un exemplaire prennent le même verrou : un
exemplaire ne peut pas redevenir disponible pendant qu'un étudiant s'inscrit.
"""
from fastapi import HTTPException
from sqlalchemy import func, select, text, update
from sqlalchemy.orm import Session

from app.models import (Exemplaire, FileAttente, Livre, Notification, StatutExemplaire,
                        StatutFile, Utilisateur)
from app.services import emission, parametres

CLE_VERROU = 20261209


def verrouiller_files(db: Session) -> None:
    """Verrou PostgreSQL gardé jusqu'à la fin de la transaction."""
    if db.get_bind().dialect.name == "postgresql":
        db.execute(text(f"SELECT pg_advisory_xact_lock({CLE_VERROU})"))


def verrouiller_etudiant(db: Session, utilisateur_id: int) -> Utilisateur:
    return db.get(Utilisateur, utilisateur_id, with_for_update=True, populate_existing=True)


def place_active(db: Session, livre_id: int, utilisateur_id: int) -> FileAttente | None:
    return db.scalar(select(FileAttente).where(
        FileAttente.livre_id == livre_id,
        FileAttente.utilisateur_id == utilisateur_id,
        FileAttente.statut == StatutFile.ACTIVE,
    ).execution_options(populate_existing=True))


def rang(db: Session, place: FileAttente) -> int:
    """Position actuelle : les personnes parties ou servies ne comptent plus."""
    return db.scalar(select(func.count()).select_from(FileAttente).where(
        FileAttente.livre_id == place.livre_id,
        FileAttente.statut == StatutFile.ACTIVE,
        FileAttente.position <= place.position,
    ))


def longueur(db: Session, livre_id: int) -> int:
    """Nombre d'étudiants qui attendent ce livre."""
    return db.scalar(select(func.count()).select_from(FileAttente).where(
        FileAttente.livre_id == livre_id, FileAttente.statut == StatutFile.ACTIVE,
    ))


def rejoindre(db: Session, etudiant: Utilisateur, livre_id: int) -> FileAttente:
    verrouiller_files(db)
    verrouiller_etudiant(db, etudiant.id)
    livre = db.get(Livre, livre_id, populate_existing=True)
    if livre is None or not livre.actif:
        raise HTTPException(404, "Livre introuvable")
    if livre_id in emission.livres_en_cours(db, etudiant.id):
        raise HTTPException(409, "Vous avez déjà un ticket actif pour ce livre")
    if place_active(db, livre_id, etudiant.id):
        raise HTTPException(409, "Vous êtes déjà dans la file d'attente de ce livre")
    libre = db.scalar(select(Exemplaire.id).where(
        Exemplaire.livre_id == livre_id, Exemplaire.statut == StatutExemplaire.DISPONIBLE
    ).limit(1))
    if libre is not None:
        raise HTTPException(409, "Un exemplaire est disponible : réservez-le directement")
    dernier = db.scalar(select(func.max(FileAttente.position)).where(FileAttente.livre_id == livre_id))
    place = FileAttente(livre_id=livre_id, utilisateur_id=etudiant.id, position=(dernier or 0) + 1)
    db.add(place)
    db.commit()
    return place


def ma_place(db: Session, etudiant: Utilisateur, livre_id: int) -> FileAttente:
    place = place_active(db, livre_id, etudiant.id)
    if place is None:
        raise HTTPException(404, "Vous n'êtes pas dans la file d'attente de ce livre")
    return place


def quitter(db: Session, etudiant: Utilisateur, livre_id: int) -> None:
    verrouiller_files(db)
    ma_place(db, etudiant, livre_id).statut = StatutFile.ANNULEE
    db.commit()


def servir(db: Session, exemplaire: Exemplaire) -> bool:
    """Donne l'exemplaire au premier inscrit qui respecte le quota, et le prévient.

    Les autres gardent leur place. Retourne False si personne ne peut être servi.
    """
    livre = db.get(Livre, exemplaire.livre_id)
    if not livre.actif:
        return False
    inscrits = db.scalars(select(FileAttente).where(
        FileAttente.livre_id == livre.id, FileAttente.statut == StatutFile.ACTIVE
    ).order_by(FileAttente.position)).all()
    for place in inscrits:
        etudiant = verrouiller_etudiant(db, place.utilisateur_id)
        db.refresh(place)
        if place.statut != StatutFile.ACTIVE or not etudiant.actif:
            continue
        en_cours = emission.livres_en_cours(db, etudiant.id)
        if livre.id in en_cours or len(en_cours) >= parametres.valeur(db, "quota_tickets"):
            continue
        ticket = emission.creer_ticket(db, etudiant.id, exemplaire)
        place.statut = StatutFile.SERVIE
        db.add(Notification(
            utilisateur_id=etudiant.id,
            ticket_id=ticket.id,
            message=(
                f"C'est votre tour : « {livre.titre[:200]} » vous est réservé. "
                f"Retirez-le avec le ticket {ticket.code} avant le "
                f"{ticket.date_expiration:%d/%m/%Y à %H:%M}."
            ),
        ))
        db.flush()
        return True
    return False


def fermer_place(db: Session, livre_id: int, utilisateur_id: int) -> None:
    """L'étudiant a obtenu le livre en le réservant lui-même."""
    place = place_active(db, livre_id, utilisateur_id)
    if place:
        place.statut = StatutFile.SERVIE


def annuler_pour_livre(db: Session, livre_id: int) -> None:
    """À appeler quand un livre est retiré du catalogue (US07)."""
    verrouiller_files(db)
    db.execute(update(FileAttente).where(
        FileAttente.livre_id == livre_id, FileAttente.statut == StatutFile.ACTIVE
    ).values(statut=StatutFile.ANNULEE))
