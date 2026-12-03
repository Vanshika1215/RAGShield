import logging
from typing import Generator
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker, Session
from sqlalchemy.exc import OperationalError
from .config import settings

logger = logging.getLogger(__name__)

# Determine active database URL and engine configuration
connect_args = {}
db_url = settings.DATABASE_URL

if db_url.startswith("sqlite"):
    connect_args = {"check_same_thread": False}

try:
    engine = create_engine(db_url, connect_args=connect_args)
    # Quick probe to verify connection
    with engine.connect() as conn:
        pass
    logger.info(f"Connected successfully to primary database: {db_url.split('@')[-1] if '@' in db_url else db_url}")
except OperationalError as e:
    if db_url.startswith("postgresql"):
        fallback_sqlite = f"sqlite:///{settings.STORAGE_DIR}/ragshield.db"
        logger.warning(
            f"Could not connect to PostgreSQL at '{db_url}'. "
            f"Falling back to local SQLite database at '{fallback_sqlite}' for local development. "
            f"Reason: {e.orig}"
        )
        db_url = fallback_sqlite
        engine = create_engine(db_url, connect_args={"check_same_thread": False})
    else:
        raise e

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency for yielding database sessions."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
