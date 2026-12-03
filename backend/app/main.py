import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .core.config import settings
from .core.database import engine, Base, SessionLocal
from .models import DocumentChunk
from .services.vector_store import VectorStore
from .api.v1.router import api_v1_router

# Configure logging format
logging.basicConfig(
    level=logging.INFO if settings.DEBUG else logging.WARNING,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown lifecycle management."""
    logger.info("Initializing RAGShield Database Tables...")
    Base.metadata.create_all(bind=engine)

    # Perform cold-start sequence synchronization and FAISS reconciliation
    logger.info("Checking FAISS ID sequence and Vector Store synchronization...")
    db = SessionLocal()
    try:
        from .core.faiss_id_allocator import sync_faiss_id_sequence
        sync_faiss_id_sequence(db)
        active_db_faiss_ids = {c.faiss_id for c in db.query(DocumentChunk.faiss_id).all()}
        vector_store = VectorStore()
        recon = vector_store.reconcile_with_db(active_db_faiss_ids)
        if recon["synced"]:
            logger.info(f"FAISS index verified in sync with DB ({recon['total_active_in_faiss']} vectors).")
        else:
            logger.warning(f"Reconciliation completed with adjustments: {recon}")
    except Exception as e:
        logger.critical(f"FATAL: Application startup initialization failed: {e}", exc_info=True)
        raise RuntimeError(f"Application startup aborted due to initialization failure: {e}") from e
    finally:
        db.close()

    yield
    logger.info("RAGShield Application shutting down.")

app = FastAPI(
    title=settings.PROJECT_NAME,
    version="1.0.0",
    description="AI Security Testing Framework for evaluating vulnerabilities in RAG applications.",
    lifespan=lifespan
)

# Enable CORS for frontend UI
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Adjust for production origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount API Routers
app.include_router(api_v1_router, prefix="/api")

@app.get("/health", tags=["Health"])
def health_check():
    """Health check endpoint returning system status and configuration."""
    vector_store = VectorStore()
    return {
        "status": "healthy",
        "project": settings.PROJECT_NAME,
        "environment": settings.ENVIRONMENT,
        "database": settings.DATABASE_URL.split("@")[-1] if "@" in settings.DATABASE_URL else settings.DATABASE_URL,
        "embedding_model": settings.EMBEDDING_MODEL_NAME,
        "indexed_vectors": vector_store.index.ntotal,
        "gemini_configured": bool(settings.GEMINI_API_KEY)
    }

@app.get("/", tags=["Root"])
def root():
    return {
        "message": "Welcome to RAGShield API",
        "documentation": "/docs",
        "health": "/health"
    }
