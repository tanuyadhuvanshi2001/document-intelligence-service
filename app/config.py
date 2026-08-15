import os
from functools import lru_cache


class Settings:
    """
    Basic app config. Reading from env vars so this can be swapped
    between local / docker / prod without touching code.
    """

    PROJECT_NAME: str = "Document Intelligence Service"
    API_V1_PREFIX: str = "/api/v1"

    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./documents.db")

    # Vector store (chroma persists to disk, no separate server needed)
    CHROMA_PERSIST_DIR: str = os.getenv("CHROMA_PERSIST_DIR", "./chroma_store")
    CHROMA_COLLECTION_NAME: str = "documents"

    # Embedding model - small + fast, good enough for this use case.
    # all-MiniLM-L6-v2 -> 384 dims, runs fine on CPU
    EMBEDDING_MODEL_NAME: str = os.getenv("EMBEDDING_MODEL_NAME", "all-MiniLM-L6-v2")

    # AI provider settings - if no key is set the app falls back to
    # rule based summary/categorization instead of failing.
    # Named provider-agnostically (not OPENAI_API_KEY) since the actual
    # provider wired up is Anthropic's Claude API - see ai_service.py.
    AI_PROVIDER_API_KEY: str = os.getenv("AI_PROVIDER_API_KEY", "")
    AI_MODEL_NAME: str = os.getenv("AI_MODEL_NAME", "claude-haiku-4-5")
    AI_TIMEOUT_SECONDS: float = float(os.getenv("AI_TIMEOUT_SECONDS", "8"))
    AI_MAX_RETRIES: int = int(os.getenv("AI_MAX_RETRIES", "2"))

    SEARCH_TOP_K: int = int(os.getenv("SEARCH_TOP_K", "5"))

    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")


@lru_cache
def get_settings() -> Settings:
    return Settings()
