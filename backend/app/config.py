import os
import secrets
from typing import List

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    ENVIRONMENT: str = "development"
    DATABASE_URL: str = "sqlite:///./intellex.db"
    REDIS_URL: str = "redis://localhost:6379/0"
    QDRANT_URL: str = "http://localhost:6333"
    QDRANT_COLLECTION: str = "intellex_passages"
    PINECONE_API_KEY: str = ""
    PINECONE_INDEX_NAME: str = "intellex"
    VECTOR_BACKEND: str = "auto"

    SECRET_KEY: str = ""
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440
    COOKIE_NAME: str = "intellex_access_token"
    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: str = "lax"
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    GOOGLE_REDIRECT_URI: str = "http://localhost:8000/api/auth/google/callback"
    FRONTEND_URL: str = "http://localhost:3000"

    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"

    LLM_PROVIDER: str = "groq"
    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "llama-3.3-70b-versatile"
    GROQ_FALLBACK_MODEL: str = "llama-3.1-8b-instant"
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"
    GEMINI_FALLBACK_MODEL: str = "gemini-2.0-flash"
    OPENAI_API_KEY: str = ""
    OLLAMA_HOST: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "llama3"

    EMBEDDING_MODEL: str = "BAAI/bge-small-en-v1.5"
    RERANK_MODEL: str = "Xenova/ms-marco-MiniLM-L-6-v2"

    TAVILY_API_KEY: str = ""
    SEMANTIC_SCHOLAR_API_KEY: str = ""
    OPENALEX_API_KEY: str = ""
    NCBI_API_KEY: str = ""
    POLITE_EMAIL: str = "research@intellex.app"

    RATE_LIMIT_PER_MINUTE: int = 60
    MAX_UPLOAD_SIZE_BYTES: int = 25 * 1024 * 1024
    ENABLE_PROMETHEUS: bool = True

    model_config = SettingsConfigDict(
        env_file=[
            ".env",
            os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"),
        ],
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @model_validator(mode="after")
    def validate_secret_key(self) -> "Settings":
        insecure_markers = ("CHANGE_IN_PRODUCTION", "replace-with-", "supersecretkey")
        is_insecure = (
            not self.SECRET_KEY
            or len(self.SECRET_KEY) < 32
            or any(marker in self.SECRET_KEY for marker in insecure_markers)
        )
        if is_insecure:
            if self.ENVIRONMENT.lower() == "production":
                raise ValueError("SECRET_KEY must be set to a strong 32+ character secret in production.")
            self.SECRET_KEY = secrets.token_urlsafe(48)
        return self

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip().rstrip("/") for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT.lower() == "production"


settings = Settings()
