"""Gestion du catalogue par le bibliothécaire : livres et exemplaires (US07)."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.dependances import base_a_jour, exiger_role
from app.models import Exemplaire, Livre, Role, StatutExemplaire, Ticket
from app.schemas import (
    ExemplaireCreation,
    ExemplaireModification,
    ExemplaireSortie,
    LivreCreation,
    LivreDetail,
    LivreModification,
)
from app.services import emission, exemplaires, file_attente
from app.services.tickets import verrouiller_exemplaire

router = APIRouter(
    prefix="/api",
    tags=["Gestion du catalogue"],
    dependencies=[Depends(exiger_role(Role.BIBLIOTHECAIRE, Role.ADMIN))],
)


def _livre_actif(db: Session, livre_id: int) -> Livre:
    livre = db.get(Livre, livre_id)
    if livre is None or not livre.actif:
        raise HTTPException(404, "Livre introuvable")
    return livre


@router.post("/livres", response_model=LivreDetail, status_code=201)
def ajouter_livre(donnees: LivreCreation, db: Session = Depends(base_a_jour)):
    livre = Livre(**donnees.model_dump())
    db.add(livre)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Un livre avec cet ISBN existe déjà")
    db.refresh(livre)
    return livre


@router.put("/livres/{livre_id}", response_model=LivreDetail)
def modifier_livre(livre_id: int, donnees: LivreModification, db: Session = Depends(base_a_jour)):
    livre = _livre_actif(db, livre_id)
    for champ, valeur in donnees.model_dump(exclude_unset=True).items():
        setattr(livre, champ, valeur)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Un livre avec cet ISBN existe déjà")
    db.refresh(livre)
    return livre


@router.delete("/livres/{livre_id}", status_code=204)
def retirer_livre(livre_id: int, db: Session = Depends(base_a_jour)):
    """Retrait logique : le livre disparaît du catalogue, l'historique des tickets reste."""
    livre = _livre_actif(db, livre_id)
    # Une réservation en cours sur ce livre se termine avant que ses exemplaires soient examinés.
    db.execute(select(Exemplaire.id).where(Exemplaire.livre_id == livre.id)
               .order_by(Exemplaire.id).with_for_update())
    statut_en_cours = db.scalar(
        select(Exemplaire.id)
        .where(
            Exemplaire.livre_id == livre.id,
            Exemplaire.statut.in_((
                StatutExemplaire.RESERVE,
                StatutExemplaire.EMPRUNTE,
            )),
        )
        .limit(1)
    )
    en_cours = db.scalar(
        select(Ticket.id)
        .join(Exemplaire, Ticket.exemplaire_id == Exemplaire.id)
        .where(
            Exemplaire.livre_id == livre.id,
            Ticket.statut.in_(emission.STATUTS_ACTIFS),
        )
        .limit(1)
    )
    if statut_en_cours or en_cours:
        raise HTTPException(409, "Un exemplaire est réservé ou emprunté")
    livre.actif = False
    file_attente.annuler_pour_livre(db, livre.id)
    db.commit()


@router.post(
    "/livres/{livre_id}/exemplaires",
    response_model=ExemplaireSortie,
    status_code=201,
)
def ajouter_exemplaire(livre_id: int, donnees: ExemplaireCreation, db: Session = Depends(base_a_jour)):
    livre = _livre_actif(db, livre_id)
    exemplaire = Exemplaire(livre_id=livre.id, code_inventaire=donnees.code_inventaire)
    db.add(exemplaire)
    try:
        db.flush()
        exemplaires.liberer(db, exemplaire)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Ce code d'inventaire existe déjà")
    db.refresh(exemplaire)
    return exemplaire


@router.patch("/exemplaires/{exemplaire_id}", response_model=ExemplaireSortie)
def modifier_exemplaire(
    exemplaire_id: int,
    donnees: ExemplaireModification,
    db: Session = Depends(base_a_jour),
):
    exemplaire = verrouiller_exemplaire(db, exemplaire_id)
    if exemplaire is None:
        raise HTTPException(404, "Exemplaire introuvable")
    if donnees.retirer:
        ticket_actif = db.scalar(
            select(Ticket.id)
            .where(
                Ticket.exemplaire_id == exemplaire.id,
                Ticket.statut.in_(emission.STATUTS_ACTIFS),
            )
            .limit(1)
        )
        if ticket_actif or exemplaire.statut in (
            StatutExemplaire.RESERVE,
            StatutExemplaire.EMPRUNTE,
        ):
            raise HTTPException(409, "Exemplaire réservé ou emprunté")
        exemplaire.statut = StatutExemplaire.INDISPONIBLE
    if donnees.code_inventaire is not None:
        exemplaire.code_inventaire = donnees.code_inventaire
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Ce code d'inventaire existe déjà")
    db.refresh(exemplaire)
    return exemplaire
