# RAGBACK - API RAG avec FastAPI

API backend pour un système de RAG (Retrieval-Augmented Generation) basé sur FastAPI, PostgreSQL avec pgvector, et OpenAI.

## 📋 Table des matières

- [Fonctionnalités](#fonctionnalités)
- [Technologies](#technologies)
- [Prérequis](#prérequis)
- [Installation](#installation)
- [Configuration](#configuration)
- [Utilisation](#utilisation)
- [Structure du projet](#structure-du-projet)
- [API Endpoints](#api-endpoints)
- [Migrations de base de données](#migrations-de-base-de-données)
- [Développement](#développement)

## ✨ Fonctionnalités

- 🔐 **Authentification JWT** : Système d'authentification avec tokens d'accès et de rafraîchissement
- 👥 **Gestion des utilisateurs** : CRUD utilisateurs avec rôles (admin/user) et permissions
- 📄 **Gestion de documents** : Upload, extraction et traitement de documents (PDF)
- 🔍 **Recherche vectorielle** : Recherche sémantique avec pgvector et embeddings OpenAI
- 💬 **Chat RAG** : Interface de chat avec récupération contextuelle depuis la base de connaissances
- 📊 **Statistiques** : Tableaux de bord et métriques
- 🗣️ **Discourse** : Système de gestion de discours et de sujets
- 🔑 **Habilitations** : Gestion des habilitations et permissions utilisateurs
- 📚 **Sources** : Gestion des sources de documents

## 🛠️ Technologies

- **FastAPI** : Framework web moderne et rapide
- **PostgreSQL** : Base de données relationnelle
- **pgvector** : Extension PostgreSQL pour la recherche vectorielle
- **SQLAlchemy** : ORM Python
- **Alembic** : Migrations de base de données
- **OpenAI** : API pour embeddings et chat (GPT)
- **JWT** : Authentification par tokens
- **Pydantic** : Validation de données
- **Uvicorn** : Serveur ASGI

## 📦 Prérequis

- Python 3.12+
- PostgreSQL 12+ avec l'extension pgvector
- Clé API OpenAI (pour les fonctionnalités RAG)
- Git

## 🚀 Installation

### 1. Cloner le dépôt

```bash
git clone <url-du-repo>
cd RAGBACK
```

### 2. Créer un environnement virtuel

```bash
python -m venv .venv
```

### 3. Activer l'environnement virtuel

**Windows:**
```bash
.venv\Scripts\activate
```

**Linux/Mac:**
```bash
source .venv/bin/activate
```

### 4. Installer les dépendances

```bash
pip install -r requirements.txt
```

### 5. Installer pgvector dans PostgreSQL

Assurez-vous que l'extension pgvector est installée dans votre base de données PostgreSQL :

```sql
CREATE EXTENSION IF NOT EXISTS vector;
```

## ⚙️ Configuration

### Variables d'environnement

Créez un fichier `.env` à la racine du projet avec les variables suivantes :

```env
# Base de données
DATABASE_URL=postgresql://user:password@localhost:5432/ragback_db

# Sécurité
SECRET_KEY=votre-clé-secrète-très-longue-et-aléatoire
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=60
REFRESH_TOKEN_EXPIRE_MINUTES=10080

# Serveur
HOST=0.0.0.0
PORT=8182
DEBUG=true

# CORS (optionnel, séparé par des virgules)
BACKEND_CORS_ORIGINS=http://localhost:3000,http://localhost:8180

# OpenAI
OPENAI_API_KEY=votre-clé-api-openai
OPENAI_EMBEDDING_MODEL=text-embedding-3-small
OPENAI_CHAT_MODEL=gpt-4o-mini

# Bootstrap Admin (optionnel)
AUTO_CREATE_ADMIN=true
ADMIN_EMAIL=admin@example.com
ADMIN_PASSWORD=MotDePasseSecurise123!
```

### Variables obligatoires

- `DATABASE_URL` : URL de connexion PostgreSQL
- `SECRET_KEY` : Clé secrète pour JWT (générez une clé aléatoire)

### Variables optionnelles

- `AUTO_CREATE_ADMIN` : Crée automatiquement un compte admin au démarrage
- `OPENAI_API_KEY` : Requis pour les fonctionnalités RAG

## 🎯 Utilisation

### Démarrer le serveur

```bash
python main.py
```

Ou avec uvicorn directement :

```bash
uvicorn main:app --host 0.0.0.0 --port 8182 --reload
```

### Accéder à la documentation API

Une fois le serveur démarré, accédez à :

- **Swagger UI** : http://localhost:8182/docs
- **ReDoc** : http://localhost:8182/redoc
- **OpenAPI JSON** : http://localhost:8182/api/v1/openapi.json

### Endpoints principaux

- `GET /` : Point d'entrée de l'API
- `GET /health` : Vérification de santé
- `POST /api/v1/auth/login` : Connexion
- `POST /api/v1/auth/register` : Inscription
- `GET /api/v1/users/me` : Profil utilisateur actuel

## 📁 Structure du projet

```
RAGBACK/
├── alembic/              # Migrations de base de données
│   ├── versions/         # Scripts de migration
│   └── env.py           # Configuration Alembic
├── app/
│   ├── core/            # Configuration et utilitaires de base
│   │   ├── config.py    # Paramètres de l'application
│   │   ├── security.py  # Authentification JWT
│   │   └── llm.py       # Client OpenAI
│   ├── crud/            # Opérations CRUD
│   ├── database/        # Configuration de la base de données
│   ├── models/          # Modèles SQLAlchemy
│   │   ├── user.py
│   │   ├── document.py
│   │   ├── chat.py
│   │   └── ...
│   ├── routers/         # Routeurs FastAPI
│   │   ├── auth.py
│   │   ├── users.py
│   │   ├── documents.py
│   │   ├── rag.py
│   │   └── ...
│   ├── schemas/         # Schémas Pydantic
│   ├── services/        # Logique métier
│   └── utils/           # Utilitaires
├── main.py              # Point d'entrée de l'application
├── requirements.txt     # Dépendances Python
├── .env                 # Variables d'environnement (à créer)
└── README.md            # Ce fichier
```

## 🔌 API Endpoints

### Authentification
- `POST /api/v1/auth/login` - Connexion
- `POST /api/v1/auth/register` - Inscription
- `POST /api/v1/auth/refresh` - Rafraîchir le token

### Utilisateurs
- `GET /api/v1/users/me` - Profil actuel
- `GET /api/v1/users/` - Liste des utilisateurs (admin)
- `POST /api/v1/users/` - Créer un utilisateur (admin)
- `GET /api/v1/users/{id}` - Détails d'un utilisateur
- `PUT /api/v1/users/{id}` - Modifier un utilisateur
- `DELETE /api/v1/users/{id}` - Supprimer un utilisateur

### Documents
- `GET /api/v1/documents/` - Liste des documents
- `POST /api/v1/documents/` - Upload un document
- `GET /api/v1/documents/{id}` - Détails d'un document
- `DELETE /api/v1/documents/{id}` - Supprimer un document

### Sources
- `GET /api/v1/sources/` - Liste des sources
- `POST /api/v1/sources/` - Créer une source
- `GET /api/v1/sources/{id}` - Détails d'une source

### RAG
- `POST /api/v1/rag/search` - Recherche vectorielle
- `POST /api/v1/rag/query` - Requête RAG avec contexte

### Chat
- `GET /api/v1/chats/` - Liste des conversations
- `POST /api/v1/chats/` - Créer une conversation
- `GET /api/v1/chats/{id}` - Détails d'une conversation
- `POST /api/v1/chats/{id}/messages` - Envoyer un message

### Statistiques
- `GET /api/v1/stats/` - Statistiques générales

### Discourse
- `GET /api/v1/discourse/` - Liste des discours
- `POST /api/v1/discourse/` - Créer un discours

## 🗄️ Migrations de base de données

Le projet utilise Alembic pour gérer les migrations de base de données.

### Créer une nouvelle migration

```bash
alembic revision --autogenerate -m "Description de la migration"
```

### Appliquer les migrations

```bash
alembic upgrade head
```

### Revenir en arrière

```bash
alembic downgrade -1
```

### Voir l'historique

```bash
alembic history
```

## 💻 Développement

### Formatage du code

Le projet utilise `black` pour le formatage :

```bash
black .
```

### Linting

Utilisez `flake8` pour le linting :

```bash
flake8 .
```

### Tests

Les tests peuvent être exécutés avec `pytest` :

```bash
pytest
```

### Mode développement

Le serveur démarre en mode développement avec rechargement automatique si `DEBUG=true` dans le `.env`.

## 🔒 Sécurité

- Les mots de passe sont hashés avec bcrypt
- Les tokens JWT sont signés avec une clé secrète
- CORS est configuré pour limiter les origines autorisées
- Les endpoints sensibles nécessitent une authentification

## 📝 Notes

- L'extension pgvector est automatiquement activée au démarrage si PostgreSQL est utilisé
- Un compte admin peut être créé automatiquement au démarrage si configuré
- Les permissions par défaut sont créées pour tous les utilisateurs existants

## 🤝 Contribution

Les contributions sont les bienvenues ! N'hésitez pas à ouvrir une issue ou une pull request.

## 📄 Licence

[À compléter selon votre licence]
