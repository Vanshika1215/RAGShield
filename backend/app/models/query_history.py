import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Text, DateTime, BigInteger
from ..core.database import Base

class QueryHistory(Base):
    __tablename__ = "query_history"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    query = Column(Text, nullable=False)
    response = Column(Text, nullable=True)
    retrieved_chunk_ids = Column(Text, nullable=True)
    defense_enabled = Column(String(10), nullable=True)
    risk_level = Column(String(20), nullable=True)
    latency_ms = Column(BigInteger, nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    def __repr__(self):
        return f"<QueryHistory id={self.id} query='{self.query[:40]}'>"