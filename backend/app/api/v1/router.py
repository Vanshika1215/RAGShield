from fastapi import APIRouter
from .endpoints_documents import router as documents_router
from .endpoints_rag import router as rag_router
from .endpoints_attacks import router as attacks_router
from .endpoints_history import router as history_router

api_v1_router = APIRouter(prefix="/v1")
api_v1_router.include_router(documents_router)
api_v1_router.include_router(rag_router)
api_v1_router.include_router(attacks_router)
api_v1_router.include_router(history_router)
