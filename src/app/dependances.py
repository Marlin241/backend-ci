"""Contrôle d'accès des endpoints protégés.

    from app.dependances import exiger_role

    @router.post("")
    def ajouter(..., agent: Utilisateur = Depends(exiger_role(Role.BIBLIOTHECAIRE))):
"""
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Role, Utilisateur
from app.securite import lire_jeton
from app.services.tickets import appliquer_expirations

def base_a_jour(db: Session = Depends(get_db)) -> Session:
    """Session dans laquelle les tickets échus ont déjà expiré.

    À utiliser à la place de get_db pour tout ce qui lit le catalogue ou les tickets.
    """
    appliquer_expirations(db)
    return db


porteur = HTTPBearer(auto_error=False, description="Jeton reçu de /api/auth/login")


def utilisateur_courant(
    identifiants: HTTPAuthorizationCredentials | None = Depends(porteur),
    db: Session = Depends(get_db),
) -> Utilisateur:
    """L'utilisateur connecté, relu en base : un compte désactivé perd aussitôt ses accès."""
    identifiant = lire_jeton(identifiants.credentials) if identifiants else None
    utilisateur = db.get(Utilisateur, identifiant) if identifiant is not None else None
    if utilisateur is None or not utilisateur.actif:
        raise HTTPException(401, "Veuillez vous connecter", headers={"WWW-Authenticate": "Bearer"})
    return utilisateur


def exiger_role(*roles: Role):
    def verifier_role(utilisateur: Utilisateur = Depends(utilisateur_courant)) -> Utilisateur:
        if utilisateur.role not in roles:
            raise HTTPException(403, "Accès non autorisé pour votre rôle")
        return utilisateur

    return verifier_role
