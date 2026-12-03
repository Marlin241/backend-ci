"""Les erreurs de saisie répondent 400 avec un message en français."""
from fastapi import Request
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError


async def saisie_invalide(requete: Request, erreur: RequestValidationError):
    champs = {str(e["loc"][-1]) for e in erreur.errors()}
    return JSONResponse(
        status_code=400, content={"detail": f"Champ invalide : {', '.join(sorted(champs))}"}
    )
