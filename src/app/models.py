"""Les sept tables du cahier des charges."""
from datetime import datetime
from enum import StrEnum

from sqlalchemy import Enum, ForeignKey, Index, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.horloge import maintenant


class Role(StrEnum):
    ETUDIANT = "ETUDIANT"
    BIBLIOTHECAIRE = "BIBLIOTHECAIRE"
    ADMIN = "ADMIN"


class StatutExemplaire(StrEnum):
    DISPONIBLE = "DISPONIBLE"
    RESERVE = "RESERVE"
    EMPRUNTE = "EMPRUNTE"
    INDISPONIBLE = "INDISPONIBLE"


class StatutTicket(StrEnum):
    EN_ATTENTE = "EN_ATTENTE"
    RETIRE = "RETIRE"
    RENDU = "RENDU"
    ANNULE = "ANNULE"
    EXPIRE = "EXPIRE"


class StatutFile(StrEnum):
    ACTIVE = "ACTIVE"
    SERVIE = "SERVIE"
    ANNULEE = "ANNULEE"


def enum(type_):
    # Stocké en texte : ajouter une valeur ne demande pas de migration.
    return Enum(type_, native_enum=False, create_constraint=False, length=20)


class Utilisateur(Base):
    __tablename__ = "utilisateur"

    id: Mapped[int] = mapped_column(primary_key=True)
    nom: Mapped[str] = mapped_column(String(80))
    prenom: Mapped[str] = mapped_column(String(80))
    email: Mapped[str] = mapped_column(String(255), unique=True)
    mot_de_passe_hash: Mapped[str] = mapped_column(String(100))
    numero_carte: Mapped[str | None] = mapped_column(String(40), unique=True)
    role: Mapped[Role] = mapped_column(enum(Role), default=Role.ETUDIANT)
    actif: Mapped[bool] = mapped_column(default=True)
    date_creation: Mapped[datetime] = mapped_column(default=maintenant)

    tickets: Mapped[list["Ticket"]] = relationship(back_populates="utilisateur")


class Livre(Base):
    __tablename__ = "livre"

    id: Mapped[int] = mapped_column(primary_key=True)
    isbn: Mapped[str | None] = mapped_column(String(20), unique=True)
    titre: Mapped[str] = mapped_column(String(255), index=True)
    auteur: Mapped[str] = mapped_column(String(255), index=True)
    editeur: Mapped[str | None] = mapped_column(String(120))
    annee: Mapped[int | None]
    categorie: Mapped[str] = mapped_column(String(80), index=True)
    description: Mapped[str | None] = mapped_column(Text)
    image_url: Mapped[str | None] = mapped_column(String(500))
    actif: Mapped[bool] = mapped_column(default=True)

    exemplaires: Mapped[list["Exemplaire"]] = relationship(back_populates="livre")

    @property
    def exemplaires_disponibles(self) -> int:
        return sum(
            exemplaire.statut == StatutExemplaire.DISPONIBLE
            for exemplaire in self.exemplaires
        )


class Exemplaire(Base):
    __tablename__ = "exemplaire"

    id: Mapped[int] = mapped_column(primary_key=True)
    livre_id: Mapped[int] = mapped_column(ForeignKey("livre.id"), index=True)
    code_inventaire: Mapped[str] = mapped_column(String(40), unique=True)
    statut: Mapped[StatutExemplaire] = mapped_column(
        enum(StatutExemplaire), default=StatutExemplaire.DISPONIBLE, index=True
    )

    livre: Mapped[Livre] = relationship(back_populates="exemplaires")


class Ticket(Base):
    __tablename__ = "ticket"
    # La base interdit deux tickets actifs sur le même exemplaire.
    __table_args__ = (
        Index(
            "uq_ticket_actif_par_exemplaire",
            "exemplaire_id",
            unique=True,
            postgresql_where=text("statut IN ('EN_ATTENTE', 'RETIRE')"),
            sqlite_where=text("statut IN ('EN_ATTENTE', 'RETIRE')"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    utilisateur_id: Mapped[int] = mapped_column(ForeignKey("utilisateur.id"), index=True)
    exemplaire_id: Mapped[int] = mapped_column(ForeignKey("exemplaire.id"), index=True)
    statut: Mapped[StatutTicket] = mapped_column(
        enum(StatutTicket), default=StatutTicket.EN_ATTENTE, index=True
    )
    date_reservation: Mapped[datetime] = mapped_column(default=maintenant)
    date_expiration: Mapped[datetime]
    date_retrait: Mapped[datetime | None]
    date_retour_prevue: Mapped[datetime | None]
    date_retour: Mapped[datetime | None]

    utilisateur: Mapped[Utilisateur] = relationship(back_populates="tickets")
    exemplaire: Mapped[Exemplaire] = relationship()


class FileAttente(Base):
    __tablename__ = "file_attente"

    id: Mapped[int] = mapped_column(primary_key=True)
    livre_id: Mapped[int] = mapped_column(ForeignKey("livre.id"), index=True)
    utilisateur_id: Mapped[int] = mapped_column(ForeignKey("utilisateur.id"), index=True)
    position: Mapped[int]
    date_inscription: Mapped[datetime] = mapped_column(default=maintenant)
    statut: Mapped[StatutFile] = mapped_column(enum(StatutFile), default=StatutFile.ACTIVE)


class Notification(Base):
    __tablename__ = "notification"

    id: Mapped[int] = mapped_column(primary_key=True)
    utilisateur_id: Mapped[int] = mapped_column(ForeignKey("utilisateur.id"), index=True)
    ticket_id: Mapped[int | None] = mapped_column(ForeignKey("ticket.id"))
    message: Mapped[str] = mapped_column(String(500))
    lue: Mapped[bool] = mapped_column(default=False)
    date_creation: Mapped[datetime] = mapped_column(default=maintenant)


class Parametre(Base):
    __tablename__ = "parametre"

    cle: Mapped[str] = mapped_column(String(40), primary_key=True)
    valeur: Mapped[int]
    date_modification: Mapped[datetime] = mapped_column(default=maintenant, onupdate=maintenant)
