"""Formats des données échangées avec l'API."""
from datetime import UTC, datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field, StringConstraints

from app.models import Role, StatutTicket, Ticket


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


# En base les dates sont en UTC sans fuseau ; l'API le précise au navigateur.
DateUTC = Annotated[datetime, AfterValidator(lambda d: d.replace(tzinfo=UTC))]


class DemandeReservation(BaseModel):
    livre_id: int


class LivreResume(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    titre: str
    auteur: str


class EtudiantResume(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    nom: str
    prenom: str
    numero_carte: str | None


class TicketSortie(BaseModel):
    code: str
    statut: StatutTicket
    livre: LivreResume
    code_inventaire: str
    etudiant: EtudiantResume
    date_reservation: DateUTC
    date_expiration: DateUTC
    date_retrait: DateUTC | None
    date_retour_prevue: DateUTC | None
    date_retour: DateUTC | None

    @classmethod
    def depuis(cls, ticket: Ticket) -> "TicketSortie":
        champs = ("code", "statut", "date_reservation", "date_expiration",
                  "date_retrait", "date_retour_prevue", "date_retour")
        return cls(
            **{champ: getattr(ticket, champ) for champ in champs},
            livre=LivreResume.model_validate(ticket.exemplaire.livre),
            code_inventaire=ticket.exemplaire.code_inventaire,
            etudiant=EtudiantResume.model_validate(ticket.utilisateur),
        )


class PlaceFile(BaseModel):
    livre_id: int
    position: int
    date_inscription: DateUTC
