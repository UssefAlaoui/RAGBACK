"""
Configuration de l'application via Pydantic Settings.
"""
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import AnyHttpUrl, field_validator, model_validator
import os


class Settings(BaseSettings):
    # Métadonnées du projet
    PROJECT_NAME: str = "GLMFAST"
    PROJECT_DESCRIPTION: str = "API GLMFAST"
    VERSION: str = "0.1.0"

    # API
    API_V1_STR: str = "/api/v1"

    # Serveur
    HOST: str = os.getenv("HOST", "0.0.0.0")
    PORT: int = int(os.getenv("PORT", 8182))
    DEBUG: bool = os.getenv("DEBUG", "true").lower() == "true"

    # CORS
    BACKEND_CORS_ORIGINS: List[AnyHttpUrl] | List[str] = [
        "http://localhost",
        "http://localhost:3000",
        "http://localhost:8180",
        "http://127.0.0.1",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:8180",
    ]

    # Base de données (PostgreSQL via .env)
    DATABASE_URL: str  # obligatoire, doit être fourni via l'environnement/.env
    SQLALCHEMY_DATABASE_URI: str | None = None

    @model_validator(mode='after')
    def set_sqlalchemy_database_uri(self) -> 'Settings':
        """Définit l'URI de la base de données SQLAlchemy à partir de DATABASE_URL."""
        if not self.SQLALCHEMY_DATABASE_URI:
            self.SQLALCHEMY_DATABASE_URI = self.DATABASE_URL
        return self

    # Authentification JWT
    SECRET_KEY: str  # obligatoire, doit être fourni via l'environnement/.env
    ALGORITHM: str = os.getenv("ALGORITHM", "HS256")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", 60))
    # Refresh token (peut utiliser une clé différente, sinon fallback sur SECRET_KEY)
    REFRESH_SECRET_KEY: str | None = os.getenv("REFRESH_SECRET_KEY", None)
    REFRESH_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("REFRESH_TOKEN_EXPIRE_MINUTES", 60 * 24 * 7))  # 7 jours par défaut

    # Bootstrap administrateur (optionnel)
    AUTO_CREATE_ADMIN: bool = os.getenv("AUTO_CREATE_ADMIN", "false").lower() == "true"
    ADMIN_EMAIL: str | None = os.getenv("ADMIN_EMAIL")
    ADMIN_PASSWORD: str | None = os.getenv("ADMIN_PASSWORD")

    # OpenAI (RAG)
    OPENAI_API_KEY: str | None = os.getenv("OPENAI_API_KEY")
    OPENAI_EMBEDDING_MODEL: str = os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")
    OPENAI_CHAT_MODEL: str = os.getenv("OPENAI_CHAT_MODEL", "gpt-4o-mini")
    OPENAI_SUMMARY_PROMPT_VERSION: str = "v1"

    # Discourse Settings
    DISCOURSE_SUMMARY_MIN_WORDS: int = 200
    DISCOURSE_SUMMARY_MAX_WORDS: int = 300
    DISCOURSE_EMBEDDING_MODEL: str = "text-embedding-3-small"
    DISCOURSE_EMBEDDING_DIMENSION: int = 1536
    DISCOURSE_BATCH_SIZE: int = 10
    DISCOURSE_TEMPERATURE: float = 0.1

    # Vector Search Settings
    VECTOR_SEARCH_TOP_K: int = 5
    VECTOR_SEARCH_MIN_CONFIDENCE: float = 0.5

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @field_validator("BACKEND_CORS_ORIGINS", mode="before")
    @classmethod
    def assemble_cors_origins(cls, v):
        if isinstance(v, str):
            # Support des listes via chaîne séparée par des virgules
            return [i.strip() for i in v.split(",") if i.strip()]
        return v

    @model_validator(mode="after")
    def set_refresh_secret_default(self):
        # Si REFRESH_SECRET_KEY n'est pas fourni, utiliser SECRET_KEY
        if not self.REFRESH_SECRET_KEY:
            self.REFRESH_SECRET_KEY = self.SECRET_KEY
        # Validation simple
        if not self.SECRET_KEY or not isinstance(self.SECRET_KEY, str) or len(self.SECRET_KEY.strip()) == 0:
            raise ValueError("SECRET_KEY doit être défini (non vide)")
        if not self.DATABASE_URL or not isinstance(self.DATABASE_URL, str) or len(self.DATABASE_URL.strip()) == 0:
            raise ValueError("DATABASE_URL doit être défini (non vide)")
        return self


settings = Settings()
