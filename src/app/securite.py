"""Hachage des mots de passe."""
import bcrypt


def hacher(mot_de_passe: str) -> str:
    return bcrypt.hashpw(mot_de_passe.encode(), bcrypt.gensalt()).decode()


def verifier(mot_de_passe: str, empreinte: str) -> bool:
    try:
        return bcrypt.checkpw(mot_de_passe.encode(), empreinte.encode())
    except ValueError:  # mot de passe de plus de 72 octets
        return False
