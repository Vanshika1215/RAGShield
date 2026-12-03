from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict

class DocumentChunkResponse(BaseModel):
    id: str
    chunk_index: int
    content: str
    token_count: int
    faiss_id: int
    is_poisoned: bool
    poison_payload: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DocumentResponse(BaseModel):
    id: str
    filename: str
    original_name: str
    file_size_bytes: int
    page_count: int
    has_scanned_pages: bool
    status: str
    created_at: datetime
    chunk_count: Optional[int] = 0

    model_config = ConfigDict(from_attributes=True)


class DocumentListResponse(BaseModel):
    documents: List[DocumentResponse]
    total: int
