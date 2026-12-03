"""Formats des données échangées avec l'API."""
from datetime import UTC, datetime
from typing import Annotated

from pydantic import (AfterValidator, BaseModel, ConfigDict, EmailStr, Field, StringConstraints,
                      field_validator)

from app.models import Role, StatutExemplaire, StatutTicket, Ticket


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
    total: int
    date_inscription: DateUTC


class NouveauBibliothecaire(BaseModel):
    nom: texte(80)
    prenom: texte(80)
    email: Email
    mot_de_passe: MotDePasse


class ModificationBibliothecaire(BaseModel):
    """Seuls les champs envoyés sont modifiés."""

    nom: texte(80) | None = None
    prenom: texte(80) | None = None
    email: Email | None = None
    mot_de_passe: MotDePasse | None = None
    actif: bool | None = None

    @field_validator("*", mode="before")
    @classmethod
    def pas_de_valeur_vide(cls, valeur):
        if valeur is None:
            raise ValueError("valeur vide")
        return valeur


class Bibliothecaire(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nom: str
    prenom: str
    email: str
    actif: bool
    date_creation: DateUTC


class Parametres(BaseModel):
    duree_validite_h: int = Field(ge=1, le=720)
    quota_tickets: int = Field(ge=1, le=20)
    duree_pret_j: int = Field(ge=1, le=365)


class NotificationSortie(BaseModel):
    id: int
    message: str
    lue: bool
    date_creation: DateUTC
    ticket_code: str | None


class ExemplaireSortie(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code_inventaire: str
    statut: StatutExemplaire


class LivreCatalogue(BaseModel):
    """Un livre dans la liste du catalogue."""
    model_config = ConfigDict(from_attributes=True)

    id: int
    titre: str
    auteur: str
    editeur: str | None
    annee: int | None
    categorie: str
    image_url: str | None
    exemplaires_disponibles: int


class LivreDetail(LivreCatalogue):
    """Un livre avec ses détails et ses exemplaires."""
    isbn: str | None
    description: str | None
    exemplaires: list[ExemplaireSortie]


class LivreCreation(BaseModel):
    titre: texte(255)
    auteur: texte(255)
    categorie: texte(80)
    isbn: texte(20) | None = None
    editeur: texte(120) | None = None
    annee: int | None = Field(default=None, ge=1000, le=2100)
    description: str | None = None
    image_url: texte(500) | None = None


class LivreModification(BaseModel):
    """Seuls les champs envoyés sont modifiés."""

    titre: texte(255) | None = None
    auteur: texte(255) | None = None
    categorie: texte(80) | None = None
    isbn: texte(20) | None = None
    editeur: texte(120) | None = None
    annee: int | None = Field(default=None, ge=1000, le=2100)
    description: str | None = None
    image_url: texte(500) | None = None

    @field_validator("titre", "auteur", "categorie")
    @classmethod
    def obligatoire(cls, valeur: str | None) -> str:
        if valeur is None:
            raise ValueError("Ce champ ne peut pas être vide")
        return valeur


class ExemplaireCreation(BaseModel):
    code_inventaire: texte(40)


class ExemplaireModification(BaseModel):
    code_inventaire: texte(40) | None = None
    retirer: bool = False


class LivreDemandeSortie(BaseModel):
    livre_id: int
    titre: str
    auteur: str
    reservations: int


class StatsSortie(BaseModel):
    livres: int
    exemplaires: int
    exemplaires_disponibles: int
    exemplaires_reserves: int
    exemplaires_empruntes: int
    tickets_du_jour: int
    tickets_en_attente: int
    reservations: int
    taux_retrait: float
    livres_plus_demandes: list[LivreDemandeSortie]
