import os
from pathlib import Path
from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    """Application settings with environment variable support."""
    
    # Metadata
    PROJECT_NAME: str = "RAGShield - AI Security Testing Framework"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    
    # Database Configuration
    DATABASE_URL: str = "postgresql+psycopg2://postgres:postgres@localhost:5432/ragshield"
    
    # LLM Service (Google Gemini)
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"
    
    # Embedding Configuration
    EMBEDDING_MODEL_NAME: str = "all-MiniLM-L6-v2"
    EMBEDDING_DIMENSION: int = 384
    
    # Storage Paths
    BASE_DIR: Path = Path(__file__).resolve().parent.parent.parent
    STORAGE_DIR: Path = BASE_DIR / "storage"
    UPLOAD_DIR: Path = STORAGE_DIR / "uploads"
    FAISS_INDEX_PATH: Path = STORAGE_DIR / "faiss_index" / "ragshield.faiss"
    
    # RAG Retrieval Parameters
    DEFAULT_TOP_K: int = 4
    SIMILARITY_THRESHOLD: float = 0.25
    
    # Evaluation Engine
    ENABLE_LLM_JUDGE: bool = False

    model_config = SettingsConfigDict(
        env_file=str(Path(__file__).resolve().parent.parent.parent.parent / ".env"),
        env_file_encoding="utf-8",
        extra="ignore"
    )

    def ensure_directories(self) -> None:
        """Create required persistent storage directories if they do not exist."""
        self.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
        self.FAISS_INDEX_PATH.parent.mkdir(parents=True, exist_ok=True)

settings = Settings()
settings.ensure_directories()
