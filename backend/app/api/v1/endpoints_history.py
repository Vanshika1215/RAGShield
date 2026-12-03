import logging
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from pydantic import BaseModel
from datetime import datetime

from ...core.database import get_db
from ...models import QueryHistory

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/history", tags=["Query History"])

class HistoryCreate(BaseModel):
    query: str
    response: str = ""
    retrieved_chunk_ids: str = ""
    defense_enabled: bool = False
    risk_level: str = ""
    latency_ms: float = 0.0

class HistoryResponse(BaseModel):
    id: str
    query: str
    response: str
    retrieved_chunk_ids: str
    defense_enabled: bool
    risk_level: str
    latency_ms: float
    created_at: datetime
    class Config:
        from_attributes = True

@router.post("/", status_code=status.HTTP_201_CREATED)
def save_history(payload: HistoryCreate, db: Session = Depends(get_db)):
    h = QueryHistory(
        query=payload.query,
        response=payload.response,
        retrieved_chunk_ids=payload.retrieved_chunk_ids,
        defense_enabled="true" if payload.defense_enabled else "false",
        risk_level=payload.risk_level,
        latency_ms=int(payload.latency_ms)
    )
    db.add(h)
    db.commit()
    db.refresh(h)
    return h

@router.get("/", response_model=List[HistoryResponse])
def list_history(db: Session = Depends(get_db)):
    items = db.query(QueryHistory).order_by(QueryHistory.created_at.desc()).all()
    return items

@router.get("/{history_id}", response_model=HistoryResponse)
def get_history(history_id: str, db: Session = Depends(get_db)):
    h = db.query(QueryHistory).filter(QueryHistory.id == history_id).first()
    if not h:
        raise HTTPException(status_code=404, detail="History entry not found.")
    return h

@router.delete("/{history_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_history(history_id: str, db: Session = Depends(get_db)):
    h = db.query(QueryHistory).filter(QueryHistory.id == history_id).first()
    if not h:
        raise HTTPException(status_code=404, detail="History entry not found.")
    db.delete(h)
    db.commit()
    return None