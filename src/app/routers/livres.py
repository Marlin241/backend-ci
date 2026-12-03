"""Catalogue : liste, recherche et détail des livres (US01, US02)."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.dependances import base_a_jour
from app.models import Exemplaire, Livre, StatutExemplaire
from app.schemas import LivreCatalogue, LivreDetail

router = APIRouter(prefix="/api/livres", tags=["Livres"])


@router.get("", response_model=list[LivreCatalogue])
def lister_livres(
    q: str | None = Query(None, description="Recherche dans le titre, l'auteur ou l'ISBN"),
    categorie: str | None = Query(None, description="Filtrer par catégorie"),
    disponible: bool | None = Query(None, description="Limiter aux livres disponibles"),
    db: Session = Depends(base_a_jour),
):
    requete = select(Livre).options(selectinload(Livre.exemplaires)).where(Livre.actif.is_(True))
    if q and q.strip():
        motif = f"%{q.strip()}%"
        requete = requete.where(
            or_(Livre.titre.ilike(motif), Livre.auteur.ilike(motif), Livre.isbn.ilike(motif))
        )
    if categorie:
        requete = requete.where(Livre.categorie == categorie)
    if disponible is True:
        requete = requete.where(
            Livre.exemplaires.any(Exemplaire.statut == StatutExemplaire.DISPONIBLE)
        )
    elif disponible is False:
        requete = requete.where(
            ~Livre.exemplaires.any(Exemplaire.statut == StatutExemplaire.DISPONIBLE)
        )
    return db.scalars(requete.order_by(Livre.titre)).all()


@router.get("/{livre_id}", response_model=LivreDetail)
def detail_livre(livre_id: int, db: Session = Depends(base_a_jour)):
    livre = db.scalar(
        select(Livre)
        .options(selectinload(Livre.exemplaires))
        .where(Livre.id == livre_id)
    )
    if livre is None or not livre.actif:
        raise HTTPException(404, "Livre introuvable")
    return livre