# BiblioTicket – backend

API FastAPI de BiblioTicket : réservation de livres avec ticket virtuel (examen DevOps, L3 Big Data, DIT – Groupe 2).

- Image : <https://hub.docker.com/r/marlin241/biblioticket-backend>
- Frontend : <https://github.com/Marlin241/frontend-ci>
- Déploiement : <https://github.com/Marlin241/deployment-cd>

## Travailler à plusieurs : à lire avant de coder

La branche `main` est **protégée** : personne ne peut pousser dessus directement. On travaille sur sa propre branche, puis on ouvre une **pull request** (PR). **Merger une PR dans `main` met le site en ligne à jour**, automatiquement.

### La première fois seulement

1. Accepter l'invitation GitHub reçue par e-mail (ou sur <https://github.com/Marlin241/backend-ci/invitations>).
2. Installer [Git](https://git-scm.com/downloads) et [Python 3.12 ou plus](https://www.python.org/downloads/).
3. Dire à Git qui vous êtes (avec l'e-mail de votre compte GitHub) :
   ```bash
   git config --global user.name "Votre Nom"
   git config --global user.email "vous@exemple.com"
   ```
4. Récupérer le code :
   ```bash
   git clone https://github.com/Marlin241/backend-ci.git
   cd backend-ci
   ```
   Au premier envoi, Git demande de vous connecter à GitHub dans le navigateur.

### Pour chaque carte Trello

**1. Partir de la dernière version et créer sa branche.** Un nom court avec votre prénom, sans espace ni accent, par exemple `omar-catalogue` :
```bash
git switch main
git pull
git switch -c prenom-sujet
```
Déplacer la carte Trello dans « En cours ».

**2. Coder, puis vérifier que les tests passent :**
```bash
python -m pytest
```

**3. Enregistrer et envoyer son travail :**
```bash
git status                          # liste les fichiers modifiés : tout est bien voulu ?
git add .
git commit -m "US01 : liste des livres"   # une phrase qui dit ce qui a été fait
git push -u origin prenom-sujet
```
Les fois suivantes, sur la même branche, `git add .`, `git commit -m "..."` puis `git push` suffisent.

**4. Ouvrir la pull request.** Aller sur <https://github.com/Marlin241/backend-ci/pulls>, cliquer sur **New pull request** (ou sur le bandeau jaune **Compare & pull request**), choisir `base: main` et `compare: prenom-sujet`, décrire en deux lignes, puis **Create pull request**.

**5. Attendre les tests.** Ils se lancent seuls en une à deux minutes.
- ✅ vert : passer à l'étape 6.
- ❌ rouge : cliquer sur **Details** pour lire l'erreur, corriger, puis refaire l'étape 3. La PR se met à jour toute seule. Le bouton **Merge** reste bloqué tant que c'est rouge.

**6. Demander la validation.** Prévenir Roland (`@Marlin241`) que la PR est prête, avec son lien. **Seul Roland valide et merge** : GitHub bloque le bouton **Merge** tant qu'il n'a pas approuvé. S'il demande une correction, la faire sur la même branche puis `git push` : la PR se met à jour toute seule, il ne faut pas en ouvrir une autre.

**7. Vérifier en ligne** après quelques minutes : <https://biblioticket.wemmo.app> (le numéro de version change en bas de page). Commenter la carte Trello, cocher la checklist et la passer en « En revue ».

### En cas de problème

**« GitHub dit que ma PR a des conflits »** ou « ma branche est en retard » :
```bash
git switch main
git pull
git switch prenom-sujet
git merge main
```
S'il y a un conflit, ouvrir les fichiers signalés, garder le bon texte, supprimer les lignes `<<<<<<<`, `=======` et `>>>>>>>`, puis `git add .`, `git commit` et `git push`.

**« J'ai codé sur `main` et le push est refusé »** (`protected branch`). Rien n'est perdu : créer une branche avec ce travail et l'envoyer.
```bash
git switch -c prenom-sujet
git add .
git commit -m "ce que j'ai fait"    # à sauter si c'est déjà fait
git push -u origin prenom-sujet
```

**Bloqué depuis plus de 2 heures :** le signaler en commentaire sur la carte Trello.

### À ne jamais faire
- Mettre un mot de passe, un jeton ou une adresse de serveur dans le code : les dépôts sont publics.
- Modifier les fichiers de `.github/workflows/` sans en parler à Roland.
- Forcer un envoi (`git push --force`).

## Lancer en local

Python 3.12 ou plus. Sans configuration, la base est un simple fichier (SQLite) : rien d'autre à installer.

Linux et macOS :
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
export SEED_PASSWORD_ETUDIANT=motdepasse SEED_PASSWORD_BIBLIOTHECAIRE=motdepasse SEED_PASSWORD_ADMIN=motdepasse
uvicorn app.main:app --app-dir src --reload
```

Windows (PowerShell) :
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
$env:SEED_PASSWORD_ETUDIANT="motdepasse"; $env:SEED_PASSWORD_BIBLIOTHECAIRE="motdepasse"; $env:SEED_PASSWORD_ADMIN="motdepasse"
uvicorn app.main:app --app-dir src --reload
```

Ouvrir <http://localhost:8000/docs> (Swagger). Pour se connecter : `POST /api/auth/login` avec `etudiant@biblioticket.sn`, `bibliothecaire@biblioticket.sn` ou `admin@biblioticket.sn` et le mot de passe choisi ci-dessus, copier le `access_token`, puis le coller dans le bouton **Authorize**.

Les mots de passe ne sont lus qu'à la création des comptes : pour repartir de zéro, supprimer le fichier `biblioticket.db`.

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

## File d'attente

`POST /api/livres/{id}/file-attente` (rejoindre), `GET` et `DELETE /api/livres/{id}/file-attente/moi` (voir sa position, quitter). Les deux premiers répondent `{"livre_id", "position", "total", "date_inscription"}`, où `total` est le nombre d’étudiants dans la file. Dès qu'un exemplaire se libère, le premier inscrit qui respecte le quota reçoit un ticket et une notification.

Pour la gestion du catalogue (US07) :
- après l'ajout d'un exemplaire, appeler `exemplaires.liberer(db, exemplaire)` pour servir la file ;
- au retrait d'un livre, appeler `file_attente.annuler_pour_livre(db, livre.id)` ;
- refuser le retrait d'un livre ou d'un exemplaire qui a un ticket actif (`emission.STATUTS_ACTIFS`).

## Administration et notifications

| Endpoint | Accès |
|---|---|
| `GET`, `POST /api/admin/bibliothecaires` et `PATCH .../{id}` (modifier, désactiver avec `{"actif": false}`) | administrateur |
| `GET`, `PUT /api/admin/parametres` (`duree_validite_h`, `quota_tickets`, `duree_pret_j`) | administrateur |
| `GET /api/notifications` et `PATCH /api/notifications/{id}/lue` | étudiant |

## Pipeline

GitHub Actions (`.github/workflows/ci.yml`) : tests → image Docker → push Docker Hub (SHA court et `latest`) → déclenchement du déploiement. GitHub Actions est intégré aux dépôts et ne demande aucun serveur CI à maintenir.


## Catalogue, tickets du jour et statistiques

| Méthode | Route | Accès | Rôle |
|---|---|---|---|
| GET | `/api/livres?q=&categorie=&disponible=true` | public | Liste, recherche, nombre d'exemplaires disponibles et filtre de disponibilité (US01) |
| GET | `/api/livres/{id}` | public | Détail et exemplaires (US02) |
| POST | `/api/livres` | bibliothécaire ou administrateur | Ajouter un livre (US07) |
| PUT | `/api/livres/{id}` | bibliothécaire ou administrateur | Modifier un livre (US07) |
| DELETE | `/api/livres/{id}` | bibliothécaire ou administrateur | Retirer un livre (retrait logique) |
| POST | `/api/livres/{id}/exemplaires` | bibliothécaire ou administrateur | Ajouter un exemplaire |
| PATCH | `/api/exemplaires/{id}` | bibliothécaire ou administrateur | Modifier avec `{"code_inventaire":"..."}` ou retirer avec `{"retirer":true}` |
| GET | `/api/tickets?date=AAAA-MM-JJ` | bibliothécaire ou administrateur | Tickets réservés à cette date (US10) ; sans `date`, tous les tickets |
| GET | `/api/stats` | administrateur | Statistiques, taux de retrait et cinq livres les plus demandés (US12) |

### Catalogue et gestion des exemplaires (US01, US02, US07)

`GET /api/livres` est public. Le paramètre `q` recherche sans tenir compte de
la casse dans le titre, l'auteur ou l'ISBN. `categorie` filtre sur la catégorie
exacte. `disponible=true` ne garde que les livres ayant au moins un exemplaire
disponible ; `disponible=false` garde ceux qui n'en ont aucun. Chaque livre de
la liste comprend `exemplaires_disponibles`.

Exemple : `GET /api/livres?q=lettre&categorie=Roman&disponible=true`

`GET /api/livres/{id}` renvoie les détails du livre et la liste de ses
exemplaires. Un livre inconnu ou retiré répond `404`. Les routes de gestion
du tableau ci-dessus sont réservées aux bibliothécaires et administrateurs ;
le retrait d'un livre ou d'un exemplaire actif est refusé.

### Tableau des tickets du jour (US10)

L'écran guichet envoie une requête avec la date sélectionnée au format ISO
`AAAA-MM-JJ`. La date correspond au jour UTC de réservation. La réponse est
triée de la réservation la plus récente à la plus ancienne. L'endpoint nécessite
un jeton de bibliothécaire ou d'administrateur dans l'en-tête
`Authorization: Bearer <jeton>`.

Exemple : `GET /api/tickets?date=2026-12-04`

Chaque élément de la réponse contient le ticket, le livre, l'exemplaire et
l'étudiant concernés :
```json
[
  {
    "code": "BIB-2026-AB2345",
    "statut": "EN_ATTENTE",
    "livre": {"id": 12, "titre": "Une si longue lettre", "auteur": "Mariama Bâ"},
    "code_inventaire": "INV-001",
    "etudiant": {"nom": "Diop", "prenom": "Awa", "numero_carte": "DIT-0001"},
    "date_reservation": "2026-12-04T08:30:00Z",
    "date_expiration": "2026-12-06T08:30:00Z",
    "date_retrait": null,
    "date_retour_prevue": null,
    "date_retour": null
  }
]
```

Le taux de retrait est le pourcentage des réservations qui ont été retirées
(statut `RETIRE` ou `RENDU`) parmi toutes les réservations. Les livres les plus
demandés sont classés par nombre total de réservations, toutes périodes et tous
statuts confondus.

Lancer les tests :
```bash
pip install -r requirements-dev.txt
python -m pytest -q
```

La couverture backend inclut notamment la liste/recherche/détail du catalogue,
la gestion des livres et exemplaires, les réservations, les quotas, les
expirations, les tickets du jour et les statistiques.