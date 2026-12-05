"""Création des tables et chargement des données initiales, sans doublon."""
import json
import os
from pathlib import Path

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.database import Base
from app.models import Exemplaire, Livre, Parametre, Role, Utilisateur
from app.securite import hacher

FICHIER_LIVRES = Path(__file__).parent / "data" / "livres.json"

PARAMETRES_PAR_DEFAUT = {"duree_validite_h": 48, "quota_tickets": 3, "duree_pret_j": 14}

COMPTES_DE_TEST = [
    ("admin@biblioticket.sn", "Diop", "Awa", Role.ADMIN, None, "SEED_PASSWORD_ADMIN"),
    ("bibliothecaire@biblioticket.sn", "Ndiaye", "Moussa", Role.BIBLIOTHECAIRE, None,
     "SEED_PASSWORD_BIBLIOTHECAIRE"),
    ("etudiant@biblioticket.sn", "Fall", "Fatou", Role.ETUDIANT, "DIT-0001",
     "SEED_PASSWORD_ETUDIANT"),
]

# Verrou PostgreSQL : deux réplicas qui démarrent ensemble passent l'un après l'autre.
CLE_VERROU = 20261208


def initialiser(moteur) -> None:
    with moteur.begin() as connexion:
        if moteur.dialect.name == "postgresql":
            connexion.execute(text(f"SELECT pg_advisory_xact_lock({CLE_VERROU})"))
        Base.metadata.create_all(connexion)
        with Session(bind=connexion) as db:
            charger_parametres(db)
            charger_comptes(db)
            charger_livres(db, json.loads(FICHIER_LIVRES.read_text(encoding="utf-8")))
            db.flush()


def charger_parametres(db: Session) -> None:
    for cle, valeur in PARAMETRES_PAR_DEFAUT.items():
        if db.get(Parametre, cle) is None:
            db.add(Parametre(cle=cle, valeur=valeur))


def charger_comptes(db: Session) -> None:
    for email, nom, prenom, role, carte, variable in COMPTES_DE_TEST:
        mot_de_passe = os.getenv(variable)
        if not mot_de_passe:
            continue
        if db.scalar(select(Utilisateur.id).where(Utilisateur.email == email)) is None:
            db.add(Utilisateur(
                email=email, nom=nom, prenom=prenom, role=role, numero_carte=carte,
                mot_de_passe_hash=hacher(mot_de_passe),
            ))


def charger_livres(db: Session, livres: list[dict]) -> None:
    """Un livre est reconnu par son ISBN, sinon par titre et auteur.

    Un livre déjà chargé sans ISBN reçoit celui de sa fiche ; un ISBN déjà saisi est conservé.
    """
    for fiche in livres:
        fiche = dict(fiche)
        nombre = fiche.pop("exemplaires", 1)
        fiche["isbn"] = fiche.get("isbn") or None
        if fiche["isbn"] and db.scalar(select(Livre.id).where(Livre.isbn == fiche["isbn"])):
            continue
        existant = db.scalar(
            select(Livre)
            .where(Livre.titre == fiche["titre"], Livre.auteur == fiche["auteur"])
            .limit(1)
        )
        if existant is not None:
            existant.isbn = existant.isbn or fiche["isbn"]
            continue
        livre = Livre(**fiche)
        db.add(livre)
        db.flush()
        for numero in range(1, nombre + 1):
            db.add(Exemplaire(livre_id=livre.id, code_inventaire=f"INV-{livre.id:04d}-{numero:02d}"))
