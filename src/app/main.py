"""Point d'entrée de l'API BiblioTicket."""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError

from app.config import VERSION
from app.erreurs import saisie_invalide
from app.initialisation import assurer_initialisation
from app.routers import (
    admin,
    auth,
    catalogue_admin,
    file_attente,
    health,
    livres,
    notifications,
    tableau_de_bord,
    tickets,
)


@asynccontextmanager
async def cycle_de_vie(app: FastAPI):
    assurer_initialisation()
    yield


app = FastAPI(
    title="BiblioTicket",
    description="Ticket virtuel pour réserver des livres à la bibliothèque.",
    version=VERSION,
    lifespan=cycle_de_vie,
)

app.add_exception_handler(RequestValidationError, saisie_invalide)
app.include_router(health.router)
app.include_router(auth.router)
app.include_router(tickets.router)
app.include_router(file_attente.router)
app.include_router(notifications.router)
app.include_router(admin.router)
app.include_router(livres.router)
app.include_router(catalogue_admin.router)
app.include_router(tableau_de_bord.router)