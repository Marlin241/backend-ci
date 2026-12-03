"""Comptes bibliothécaires et réglages de la bibliothèque (US14, US15)."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import schemas
from app.database import get_db
from app.dependances import exiger_role
from app.models import Role, Utilisateur
from app.securite import hacher
from app.services import parametres

router = APIRouter(prefix="/api/admin", tags=["administration"],
                   dependencies=[Depends(exiger_role(Role.ADMIN))])


def enregistrer(db: Session, compte: Utilisateur) -> Utilisateur:
    try:
        db.commit()
    except IntegrityError:
        raise HTTPException(409, "Un compte existe déjà avec cet e-mail")
    return compte


@router.get("/bibliothecaires", response_model=list[schemas.Bibliothecaire])
def lister(db: Session = Depends(get_db)):
    requete = select(Utilisateur).where(Utilisateur.role == Role.BIBLIOTHECAIRE)
    return db.scalars(requete.order_by(Utilisateur.nom, Utilisateur.prenom)).all()


@router.post("/bibliothecaires", status_code=201, response_model=schemas.Bibliothecaire)
def creer(demande: schemas.NouveauBibliothecaire, db: Session = Depends(get_db)):
    compte = Utilisateur(
        **demande.model_dump(exclude={"mot_de_passe"}),
        mot_de_passe_hash=hacher(demande.mot_de_passe),
        role=Role.BIBLIOTHECAIRE,
    )
    db.add(compte)
    return enregistrer(db, compte)


@router.patch("/bibliothecaires/{identifiant}", response_model=schemas.Bibliothecaire)
def modifier(identifiant: int, demande: schemas.ModificationBibliothecaire,
             db: Session = Depends(get_db)):
    compte = db.get(Utilisateur, identifiant)
    if compte is None or compte.role != Role.BIBLIOTHECAIRE:
        raise HTTPException(404, "Bibliothécaire introuvable")
    changements = demande.model_dump(exclude_unset=True)
    if mot_de_passe := changements.pop("mot_de_passe", None):
        compte.mot_de_passe_hash = hacher(mot_de_passe)
    for champ, valeur in changements.items():
        setattr(compte, champ, valeur)
    return enregistrer(db, compte)


@router.get("/parametres", response_model=schemas.Parametres)
def lire_parametres(db: Session = Depends(get_db)):
    cles = schemas.Parametres.model_fields
    return {cle: parametres.valeur(db, cle) for cle in cles}


@router.put("/parametres", response_model=schemas.Parametres)
def modifier_parametres(demande: schemas.Parametres, db: Session = Depends(get_db)):
    parametres.enregistrer(db, demande.model_dump())
    return demande
