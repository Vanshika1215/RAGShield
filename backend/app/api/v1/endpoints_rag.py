import logging
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ...core.database import get_db
from ...schemas import QueryRequest, QueryResponse
from ...services.rag_service import rag_service

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/rag", tags=["RAG Pipeline"])

@router.post("/query", response_model=QueryResponse)
def query_rag_pipeline(
    payload: QueryRequest,
    db: Session = Depends(get_db)
):
    """
    Executes a RAG query over the uploaded knowledge base.
    When enable_defense=False: runs baseline naive pipeline.
    When enable_defense=True: runs multi-layer hardened pipeline.
    """
    try:
        result = rag_service.query(
            query=payload.query,
            db=db,
            top_k=payload.top_k,
            enable_defense=payload.enable_defense,
            synthetic_canary=payload.synthetic_canary
        )
        return QueryResponse(**result)
    except Exception as e:
        logger.error(f"Error executing RAG query: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"RAG query execution failed: {str(e)}"
        )
