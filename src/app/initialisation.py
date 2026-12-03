"""Initialisation de la base, retentée tant que PostgreSQL ne répond pas."""
import logging
import threading

from app.database import moteur
from app.seed import initialiser

journal = logging.getLogger("uvicorn.error")
_verrou = threading.Lock()
_faite = False


def assurer_initialisation() -> bool:
    global _faite
    with _verrou:
        if not _faite:
            try:
                initialiser(moteur)
                _faite = True
            except Exception:
                journal.exception("Base de données pas encore prête")
        return _faite
