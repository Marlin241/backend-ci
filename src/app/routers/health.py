"""Sondes de santé utilisées par Kubernetes."""
from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import VERSION
from app.database import get_db
from app.initialisation import assurer_initialisation

router = APIRouter(tags=["santé"])


@router.get("/health/live")
def vivacite():
    """Le processus répond. Ne consulte pas la base."""
    return {"statut": "ok", "version": VERSION}


@router.get("/health")
def sante(db: Session = Depends(get_db)):
    """Le service et sa base sont prêts à recevoir des requêtes."""
    try:
        if not assurer_initialisation():
            raise RuntimeError("base non initialisée")
        db.execute(text("SELECT 1"))
    except Exception:
        return JSONResponse(
            status_code=503, content={"detail": "Base de données indisponible", "version": VERSION}
        )
    return {"statut": "ok", "base": "ok", "version": VERSION}
