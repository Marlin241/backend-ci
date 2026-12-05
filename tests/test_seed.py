from sqlalchemy import func, select

from app.database import moteur
from app.models import Exemplaire, Livre, Parametre, Utilisateur
from app.securite import verifier
from app.seed import charger_livres, initialiser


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


def cle_isbn13(isbn: str) -> bool:
    return len(isbn) == 13 and isbn.isdigit() and sum(
        int(chiffre) * (1 if rang % 2 == 0 else 3) for rang, chiffre in enumerate(isbn)
    ) % 10 == 0


def test_chaque_livre_de_demonstration_a_un_isbn(db):
    isbns = db.scalars(select(Livre.isbn)).all()
    assert all(isbn and cle_isbn13(isbn) for isbn in isbns)
    assert len(set(isbns)) == 30


FICHE = {"titre": "Titre déjà chargé", "auteur": "Auteur", "categorie": "Roman", "exemplaires": 2}


def test_isbn_ajoute_a_un_livre_deja_charge_sans_doublon(db):
    charger_livres(db, [FICHE])
    avant = [compter(db, Livre), compter(db, Exemplaire)]
    charger_livres(db, [{**FICHE, "isbn": "9780000000019"}])
    assert [compter(db, Livre), compter(db, Exemplaire)] == avant
    assert db.scalar(select(Livre.isbn).where(Livre.titre == FICHE["titre"])) == "9780000000019"


def test_isbn_saisi_a_la_bibliotheque_conserve(db):
    charger_livres(db, [{**FICHE, "isbn": "9780000000026"}])
    avant = [compter(db, Livre), compter(db, Exemplaire)]
    charger_livres(db, [{**FICHE, "isbn": "9780000000019"}])
    assert [compter(db, Livre), compter(db, Exemplaire)] == avant
    assert db.scalar(select(Livre.isbn).where(Livre.titre == FICHE["titre"])) == "9780000000026"
