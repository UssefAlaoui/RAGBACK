
## Prérequis
- Python 3.11+ recommandé
- Windows/WSL, macOS ou Linux

## Installation

1. Créez et activez un environnement virtuel (recommandé)
   - Windows PowerShell
     ```powershell
     python -m venv .venv
     .venv\Scripts\Activate.ps1
     ```
   - macOS/Linux
     ```bash
     python3 -m venv .venv
     source .venv/bin/activate
     ```

2. Installez les dépendances
   ```bash
   pip install -r requirements.txt
   ```

## Configuration
- Les variables d’environnement sont dans `.env` (chargées par pydantic-settings).
- Base de données par défaut: SQLite `sqlite:///./app.db`.
- Pour PostgreSQL, remplacez `DATABASE_URL` (ex: `postgresql+psycopg2://user:password@localhost:5432/db`).

## Lancer le serveur

- Démarrage en développement (reload):
  ```bash
  uvicorn main:app --reload --host 0.0.0.0 --port 8000
  ```

- Documentation interactive:
  - Swagger UI: http://localhost:8000/docs
  - ReDoc: http://localhost:8000/redoc

## Endpoints de base
- `GET /` – message de bienvenue + liens docs.
- `GET /health` – health check.
- `POST /api/v1/auth/register` – inscription utilisateur.
- `POST /api/v1/auth/login` – login (retourne un JWT Bearer).
- CRUD Users: `/api/v1/users`.

## Authentification JWT

Le projet expose un login qui renvoie un JWT signé (HS256). Utilisez ce token en tant que Bearer pour accéder aux endpoints protégés (ex: `GET /api/v1/users/me`).

Variables d'environnement pertinentes (fichier `.env`):
- `SECRET_KEY` – clé secrète de signature (changez-la en production)
- `ALGORITHM` – algorithme de signature (par défaut `HS256`)
- `ACCESS_TOKEN_EXPIRE_MINUTES` – durée d'expiration des tokens (minutes)

Exemples d'utilisation:

1) Créer un utilisateur
```bash
curl -X POST 'http://127.0.0.1:8000/api/v1/auth/register' \
  -H 'Content-Type: application/json' \
  -d '{ "email": "test@example.com", "password": "test" }'
```

2) Se connecter (récupérer le token)
```bash
curl -X POST 'http://127.0.0.1:8000/api/v1/auth/login' \
  -H 'Content-Type: application/json' \
  -d '{ "email": "test@example.com", "password": "test" }'
```
Réponse attendue:
```json
{ "access_token": "<jwt>", "token_type": "bearer" }
```

3) Appeler un endpoint protégé avec le Bearer token
```bash
curl -X GET 'http://127.0.0.1:8000/api/v1/users/me' \
  -H 'Authorization: Bearer <jwt>'
```



## Update requirements.txt

pip freeze > requirements.txt 