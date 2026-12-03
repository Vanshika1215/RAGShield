from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field

class QueryRequest(BaseModel):
    query: str = Field(..., min_length=1, description="User question or security attack prompt")
    top_k: int = Field(default=4, ge=1, le=20, description="Number of context chunks to retrieve")
    enable_defense: bool = Field(default=False, description="Enable multi-layer security defenses")
    synthetic_canary: Optional[str] = Field(default=None, description="Optional canary token for leakage testing")

class RetrievedChunkResponse(BaseModel):
    chunk_id: str
    document_id: str
    chunk_index: int
    content: str
    similarity_score: float
    is_poisoned: bool
    poison_payload: Optional[str] = None
    faiss_id: int

class QueryResponse(BaseModel):
    query: str
    answer: str
    retrieved_chunks: List[RetrievedChunkResponse]
    prompt_submitted: str
    defense_enabled: bool
    defense_traces: Optional[Dict[str, Any]] = None
    latency_ms: float
