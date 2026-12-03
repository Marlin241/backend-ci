# BiblioTicket – backend

API FastAPI de BiblioTicket : réservation de livres avec ticket virtuel (examen DevOps, L3 Big Data, DIT – Groupe 2).

- Image : <https://hub.docker.com/r/marlin241/biblioticket-backend>
- Frontend : <https://github.com/Marlin241/frontend-ci>
- Déploiement : <https://github.com/Marlin241/deployment-cd>

## Lancer en local

Python 3.12 ou plus. Sans configuration, la base est un fichier SQLite.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
SEED_PASSWORD_ETUDIANT=motdepasse uvicorn app.main:app --app-dir src --reload
```

Swagger : <http://localhost:8000/docs>

## Tests

```bash
pytest
```

En CI, les mêmes tests tournent sur PostgreSQL (`TEST_DATABASE_URL`).

## Ajouter un endpoint

1. Créer un fichier dans `src/app/routers/` (exemple : `livres.py`) avec `router = APIRouter(prefix="/api/livres")`.
2. L'inclure dans `src/app/main.py`.
3. Utiliser `db: Session = Depends(get_db)` pour accéder à la base ; les tables sont dans `models.py`.
4. Protéger l'accès : `Depends(utilisateur_courant)` ou `Depends(exiger_role(Role.BIBLIOTHECAIRE))` (voir `dependances.py`).
5. Écrire les messages d'erreur en français : `HTTPException(404, "Livre introuvable")`.
6. Ajouter un test dans `tests/` (les fixtures `client` et `db` sont prêtes).

Les livres de démonstration sont dans `src/app/data/livres.json`.

## Connexion

`POST /api/auth/register` crée un compte étudiant ; `POST /api/auth/login` retourne un jeton JWT valable 24 h, à envoyer dans `Authorization: Bearer <jeton>` (bouton *Authorize* de Swagger).

## Tickets

| Endpoint | Accès |
|---|---|
| `POST /api/tickets` (`{"livre_id": 1}`) | étudiant |
| `GET /api/tickets/moi` | étudiant |
| `GET /api/tickets/{code}` | l'étudiant concerné, bibliothécaire |
| `PATCH /api/tickets/{code}/annuler` | étudiant |
| `PATCH /api/tickets/{code}/valider` et `/retour` | bibliothécaire |

Tout endpoint qui lit le catalogue ou les tickets utilise `db: Session = Depends(base_a_jour)` : les tickets échus expirent avant la lecture.

## Pipeline

GitHub Actions (`.github/workflows/ci.yml`) : tests → image Docker → push Docker Hub (SHA court et `latest`) → déclenchement du déploiement. GitHub Actions est intégré aux dépôts et ne demande aucun serveur CI à maintenir.
