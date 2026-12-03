"""Catalogue : liste, recherche et détail des livres (US01, US02)."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.dependances import base_a_jour
from app.models import Livre
from app.schemas import LivreCatalogue, LivreDetail

router = APIRouter(prefix="/api/livres", tags=["Livres"])


@router.get("", response_model=list[LivreCatalogue])
def lister_livres(
    q: str | None = Query(None, description="Recherche dans le titre, l'auteur ou l'ISBN"),
    categorie: str | None = Query(None, description="Filtrer par catégorie"),
    db: Session = Depends(base_a_jour),
):
    requete = select(Livre).where(Livre.actif.is_(True))
    if q and q.strip():
        motif = f"%{q.strip()}%"
        requete = requete.where(
            or_(Livre.titre.ilike(motif), Livre.auteur.ilike(motif), Livre.isbn.ilike(motif))
        )
    if categorie:
        requete = requete.where(Livre.categorie == categorie)
    return db.scalars(requete.order_by(Livre.titre)).all()


@router.get("/{livre_id}", response_model=LivreDetail)
def detail_livre(livre_id: int, db: Session = Depends(base_a_jour)):
    livre = db.get(Livre, livre_id)
    if livre is None or not livre.actif:
        raise HTTPException(404, "Livre introuvable")
    return livre