"""
Point d'entrée principal de l'application FastAPI.
"""

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.core.config import settings
from app.database.database import engine, Base, SessionLocal
from app.routers import auth, users
from app.models import user as user_model
from app.models import document as document_model
from app.models import document_chunk as document_chunk_model  # ensure table is registered
from app.models import source as source_model  # ensure table is registered
from app.models import chat as chat_model  # ensure table is registered
from app.models import chat_message as chat_message_model  # ensure table is registered
from app.models import habilitation as habilitation_model  # ensure tables are registered
from app.models.user import User
from app.core.security import get_password_hash

# Activer l'extension pgvector AVANT de créer les tables
try:
    if engine.dialect.name == "postgresql":
        with engine.connect() as conn:
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            conn.commit()
            print("[startup] Extension pgvector activée")
except Exception as e:
    print(f"[startup] Impossible d'activer l'extension pgvector: {e}")

# Création des tables de la base de données
Base.metadata.create_all(bind=engine)

# Création de l'application FastAPI
app = FastAPI(
    title=settings.PROJECT_NAME,
    description=settings.PROJECT_DESCRIPTION,
    version=settings.VERSION,
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
)

# Configuration CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.BACKEND_CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Inclusion des routeurs
app.include_router(
    auth.router,
    prefix=f"{settings.API_V1_STR}/auth",
    tags=["authentication"]
)
app.include_router(
    users.router,
    prefix=f"{settings.API_V1_STR}/users",
    tags=["users"]
)

# Routeurs documents et doc (extraction)
from app.routers import sources as sources_router  # noqa: E402
from app.routers import documents as documents_router  # noqa: E402
from app.routers import doc as doc_router  # noqa: E402
from app.routers import rag as rag_router  # noqa: E402
from app.routers import chat as chat_router  # noqa: E402
from app.routers import stats as stats_router  # noqa: E402

# Inclure le routeur des statistiques
app.include_router(
    stats_router.router,
    prefix=f"{settings.API_V1_STR}/stats",
    tags=["statistiques"],
)

app.include_router(
    sources_router.router,
    prefix=f"{settings.API_V1_STR}/sources",
    tags=["sources"],
)
app.include_router(
    documents_router.router,
    prefix=f"{settings.API_V1_STR}/documents",
    tags=["documents"],
)

# Expose les endpoints d'extraction de références
app.include_router(
    doc_router.router,
    prefix=f"{settings.API_V1_STR}",
    tags=["doc"],
)

# RAG endpoints
app.include_router(
    rag_router.router,
    prefix=f"{settings.API_V1_STR}/rag",
    tags=["rag"],
)

# Chat endpoints
app.include_router(
    chat_router.router,
    prefix=f"{settings.API_V1_STR}/chats",
    tags=["chats"],
)

# Habilitations endpoints
from app.routers import habilitations as habilitations_router  # noqa: E402
app.include_router(
    habilitations_router.router,
    prefix=f"{settings.API_V1_STR}",
)


@app.on_event("startup")
def bootstrap_admin() -> None:
    """
    Création automatique d'un admin au démarrage si activé via .env
    Variables requises:
      - AUTO_CREATE_ADMIN=true
      - ADMIN_EMAIL, ADMIN_PASSWORD
    """
    if not settings.AUTO_CREATE_ADMIN:
        return
    if not settings.ADMIN_EMAIL or not settings.ADMIN_PASSWORD:
        # Configuration incomplète: on ignore silencieusement
        return
    db = SessionLocal()
    try:
        # Migration légère uniquement pour SQLite
        try:
            if engine.dialect.name == "sqlite":
                result = db.execute(text("PRAGMA table_info(users)"))
                columns = [row[1] for row in result]  # row[1] = name
                if "role" not in columns:
                    db.execute(text("ALTER TABLE users ADD COLUMN role VARCHAR(50) NOT NULL DEFAULT 'user'"))
                    db.commit()
                    print("[bootstrap] Colonne 'role' ajoutée à la table users (SQLite)")
        except Exception as e:
            # Nettoie la transaction et poursuit sans bloquer (sur Postgres/MySQL, utiliser Alembic)
            db.rollback()
            print(f"[bootstrap] Vérification/ajout colonne 'role' ignoré: {e}")

        existing = db.query(User).filter(User.email == settings.ADMIN_EMAIL).first()
        if existing is None:
            admin = User(
                email=settings.ADMIN_EMAIL,
                hashed_password=get_password_hash(settings.ADMIN_PASSWORD),
                is_active=True,
                role="admin",
            )
            db.add(admin)
            db.commit()
            # Optionnel: db.refresh(admin)
            print(f"[bootstrap] Admin créé: {settings.ADMIN_EMAIL}")
        else:
            # Met éventuellement à jour son rôle en admin s'il ne l'est pas
            if getattr(existing, "role", "user") != "admin":
                existing.role = "admin"
                db.add(existing)
                db.commit()
                print(f"[bootstrap] Rôle mis à jour en admin: {settings.ADMIN_EMAIL}")
    except Exception as e:
        # Évite de bloquer le démarrage si erreur
        db.rollback()
        print(f"[bootstrap] Erreur création admin: {e}")
    finally:
        db.close()


@app.get("/")
async def root():
    """
    Point d'entrée racine de l'API.
    """
    return {
        "message": "Bienvenue sur l'API FastAPI",
        "version": settings.VERSION,
        "docs": "/docs"
    }


@app.get("/health")
async def health_check():
    """
    Endpoint de vérification de santé.
    """
    return {"status": "healthy", "service": "FastAPI"}


if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
        log_level="info"
    )
