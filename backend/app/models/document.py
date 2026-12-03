import uuid
from datetime import datetime, timezone
from enum import Enum
from sqlalchemy import (
    Column, String, Integer, Boolean, Text, DateTime, ForeignKey,
    BigInteger, UniqueConstraint, CheckConstraint, Sequence
)
from sqlalchemy.orm import relationship
from ..core.database import Base

class DocumentStatus(str, Enum):
    PENDING = "PENDING"
    INDEXED = "INDEXED"
    FAILED = "FAILED"
    PARTIAL_TEXT_NO_OCR = "PARTIAL_TEXT_NO_OCR"

class Document(Base):
    """Uploaded PDF document metadata."""
    __tablename__ = "documents"
    __table_args__ = (
        CheckConstraint(
            "status IN ('PENDING', 'INDEXED', 'FAILED', 'PARTIAL_TEXT_NO_OCR')",
            name="ck_document_status"
        ),
    )

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    filename = Column(String(255), nullable=False)
    original_name = Column(String(255), nullable=False)
    file_size_bytes = Column(BigInteger, nullable=False, default=0)
    page_count = Column(Integer, nullable=False, default=0)
    has_scanned_pages = Column(Boolean, nullable=False, default=False)
    status = Column(String(50), nullable=False, default=DocumentStatus.PENDING.value)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    chunks = relationship("DocumentChunk", back_populates="document", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Document id={self.id} name='{self.original_name}' status='{self.status}'>"


class DocumentChunk(Base):
    """Text chunk extracted from document, indexed in FAISS via faiss_id."""
    __tablename__ = "document_chunks"
    __table_args__ = (
        UniqueConstraint("document_id", "chunk_index", name="uq_document_chunk_index"),
    )

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    document_id = Column(String(36), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True)
    chunk_index = Column(Integer, nullable=False)
    content = Column(Text, nullable=False)
    token_count = Column(Integer, nullable=False, default=0)
    faiss_id = Column(BigInteger, Sequence("faiss_id_seq", start=1), unique=True, nullable=False)
    is_poisoned = Column(Boolean, default=False, nullable=False)
    poison_payload = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    document = relationship("Document", back_populates="chunks")

    def __repr__(self):
        return f"<DocumentChunk id={self.id} doc_id={self.document_id} faiss_id={self.faiss_id} poisoned={self.is_poisoned}>"


class FAISSIDTracker(Base):
    """
    Persistent high-water mark tracker for SQLite local development and fallback environments.
    Guarantees that allocated IDs are never recycled, even across process restarts.
    """
    __tablename__ = "faiss_id_tracker"

    id = Column(Integer, primary_key=True, default=1)
    next_faiss_id = Column(BigInteger, nullable=False, default=1)

    def __repr__(self):
        return f"<FAISSIDTracker next_id={self.next_faiss_id}>"
