"""Hachage des mots de passe et jetons de connexion."""
from datetime import UTC, datetime, timedelta

import bcrypt
import jwt

from app.config import DUREE_JETON_H, JWT_SECRET


def hacher(mot_de_passe: str) -> str:
    return bcrypt.hashpw(mot_de_passe.encode(), bcrypt.gensalt()).decode()


def verifier(mot_de_passe: str, empreinte: str) -> bool:
    try:
        return bcrypt.checkpw(mot_de_passe.encode(), empreinte.encode())
    except ValueError:  # mot de passe de plus de 72 octets
        return False


def creer_jeton(utilisateur_id: int) -> str:
    expiration = datetime.now(UTC) + timedelta(hours=DUREE_JETON_H)
    return jwt.encode({"sub": str(utilisateur_id), "exp": expiration}, JWT_SECRET, algorithm="HS256")


def lire_jeton(jeton: str) -> int | None:
    """Identifiant de l'utilisateur, ou None si le jeton est faux ou expiré."""
    try:
        contenu = jwt.decode(
            jeton, JWT_SECRET, algorithms=["HS256"], options={"require": ["exp", "sub"]}
        )
        return int(contenu["sub"])
    except (jwt.InvalidTokenError, ValueError):
        return None
