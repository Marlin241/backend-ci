"""Inscription des étudiants et connexion (US11)."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import schemas
from app.database import get_db
from app.models import Role, Utilisateur
from app.securite import creer_jeton, hacher, verifier

router = APIRouter(prefix="/api/auth", tags=["authentification"])

# Comparé quand l'e-mail est inconnu, pour que la réponse prenne le même temps.
EMPREINTE_FACTICE = hacher("compte-inexistant")


@router.post("/register", status_code=201, response_model=schemas.Profil)
def inscrire(demande: schemas.Inscription, db: Session = Depends(get_db)):
    """Crée un compte étudiant."""
    if db.scalar(select(Utilisateur.id).where(Utilisateur.email == demande.email)):
        raise HTTPException(409, "Un compte existe déjà avec cet e-mail")
    if db.scalar(select(Utilisateur.id).where(Utilisateur.numero_carte == demande.numero_carte)):
        raise HTTPException(409, "Un compte existe déjà avec ce numéro de carte")
    utilisateur = Utilisateur(
        **demande.model_dump(exclude={"mot_de_passe"}),
        mot_de_passe_hash=hacher(demande.mot_de_passe),
        role=Role.ETUDIANT,
    )
    db.add(utilisateur)
    try:
        db.commit()
    except IntegrityError:  # deux inscriptions identiques au même instant
        raise HTTPException(409, "Un compte existe déjà avec cet e-mail ou ce numéro de carte")
    return utilisateur


@router.post("/login", response_model=schemas.Session)
def connecter(demande: schemas.Connexion, db: Session = Depends(get_db)):
    """Retourne un jeton à envoyer ensuite dans `Authorization: Bearer <jeton>`."""
    utilisateur = db.scalar(select(Utilisateur).where(Utilisateur.email == demande.email))
    empreinte = utilisateur.mot_de_passe_hash if utilisateur else EMPREINTE_FACTICE
    if not verifier(demande.mot_de_passe, empreinte) or not utilisateur or not utilisateur.actif:
        raise HTTPException(401, "E-mail ou mot de passe incorrect")
    return schemas.Session(
        access_token=creer_jeton(utilisateur.id),
        utilisateur=schemas.Profil.model_validate(utilisateur),
    )
