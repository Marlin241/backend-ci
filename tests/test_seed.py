from sqlalchemy import func, select

from app.database import moteur
from app.models import Exemplaire, Livre, Parametre, Utilisateur
from app.securite import verifier
from app.seed import initialiser


def compter(db, modele):
    return db.scalar(select(func.count()).select_from(modele))


def test_donnees_initiales(db):
    assert compter(db, Utilisateur) == 3
    assert compter(db, Parametre) == 3
    assert compter(db, Livre) >= 3
    assert compter(db, Exemplaire) >= compter(db, Livre)


def test_rechargement_sans_doublon(db):
    avant = [compter(db, m) for m in (Utilisateur, Parametre, Livre, Exemplaire)]
    initialiser(moteur)
    assert [compter(db, m) for m in (Utilisateur, Parametre, Livre, Exemplaire)] == avant


def test_mot_de_passe_hache(db):
    admin = db.scalar(select(Utilisateur).where(Utilisateur.email == "admin@biblioticket.sn"))
    assert admin.mot_de_passe_hash != "admin-test-123"
    assert verifier("admin-test-123", admin.mot_de_passe_hash)


def test_donnees_de_demonstration(db):
    """Le catalogue de démonstration compte 30 livres distincts, tous avec un exemplaire."""
    assert compter(db, Livre) == 30
    titres = db.scalars(select(Livre.titre)).all()
    assert len(set(titres)) == 30
    sans_exemplaire = db.scalar(
        select(func.count()).select_from(Livre).where(~Livre.exemplaires.any())
    )
    assert sans_exemplaire == 0
