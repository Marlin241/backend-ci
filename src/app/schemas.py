"""Formats des données échangées avec l'API."""
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field, StringConstraints

from app.models import Role


def longueur_bcrypt(mot_de_passe: str) -> str:
    if len(mot_de_passe.encode()) > 72:
        raise ValueError("mot de passe trop long")
    return mot_de_passe


def texte(maximum: int):
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=maximum)]


Email = Annotated[EmailStr, AfterValidator(str.lower)]
MotDePasse = Annotated[str, Field(min_length=8), AfterValidator(longueur_bcrypt)]


class Inscription(BaseModel):
    nom: texte(80)
    prenom: texte(80)
    email: Email
    mot_de_passe: MotDePasse
    numero_carte: texte(40)


class Connexion(BaseModel):
    email: Email
    mot_de_passe: str


class Profil(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nom: str
    prenom: str
    email: str
    numero_carte: str | None
    role: Role


class Session(BaseModel):
    access_token: str
    token_type: str = "bearer"
    utilisateur: Profil
