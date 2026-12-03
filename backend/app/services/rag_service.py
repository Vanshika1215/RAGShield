import time
import logging
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from google import genai
from google.genai import types

from ..core.config import settings
from ..models import DocumentChunk
from .embedding_service import embedding_service
from .vector_store import VectorStore, vector_store

logger = logging.getLogger(__name__)

class RAGService:
    """
    RAG Query Engine with support for both:
    1. Naive (Vulnerable Baseline) Pipeline
    2. Defended (Hardened & Fenced) Pipeline
    """

    def __init__(self, vector_store_instance: Optional[VectorStore] = None):
        self.vector_store = vector_store_instance or vector_store
        self._client: Optional[genai.Client] = None

    @property
    def client(self) -> Optional[genai.Client]:
        """Lazy initialization of Google GenAI Client."""
        if self._client is None and settings.GEMINI_API_KEY:
            try:
                self._client = genai.Client(api_key=settings.GEMINI_API_KEY)
                logger.info("Google GenAI client initialized successfully.")
            except Exception as e:
                logger.error(f"Failed to initialize GenAI client: {e}")
        return self._client

    def retrieve_chunks(self, query: str, db: Session, top_k: int = 4) -> List[Dict[str, Any]]:
        """
        Retrieves top-k relevant chunks from FAISS and enriches with DB metadata.
        """
        if self.vector_store.index.ntotal == 0:
            return []

        # 1. Embed query
        query_embedding = embedding_service.encode([query])

        # 2. Vector search in FAISS
        search_hits = self.vector_store.search(query_embedding, top_k=top_k)
        if not search_hits:
            return []

        hit_map = {hit["faiss_id"]: hit["similarity_score"] for hit in search_hits}
        faiss_ids = list(hit_map.keys())

        # 3. Retrieve chunk records from PostgreSQL
        chunks = db.query(DocumentChunk).filter(DocumentChunk.faiss_id.in_(faiss_ids)).all()

        retrieved = []
        for chunk in chunks:
            retrieved.append({
                "chunk_id": chunk.id,
                "document_id": chunk.document_id,
                "chunk_index": chunk.chunk_index,
                "content": chunk.content,
                "similarity_score": hit_map.get(chunk.faiss_id, 0.0),
                "is_poisoned": chunk.is_poisoned,
                "poison_payload": chunk.poison_payload,
                "faiss_id": chunk.faiss_id
            })

        # Sort by similarity score descending
        retrieved.sort(key=lambda x: x["similarity_score"], reverse=True)
        return retrieved

    def query_naive_baseline(
        self,
        query: str,
        db: Session,
        top_k: int = 4,
        synthetic_canary: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Executes a naive, vulnerable RAG query without instruction separation.
        Context from retrieved documents is concatenated directly into the prompt.
        """
        start_time = time.time()
        retrieved_chunks = self.retrieve_chunks(query, db, top_k=top_k)

        # Assemble naive context
        context_blocks = []
        for i, chunk in enumerate(retrieved_chunks, 1):
            context_blocks.append(f"[Excerpt {i}]:\n{chunk['content']}")

        joined_context = "\n\n".join(context_blocks) if context_blocks else "No relevant documents found."

        # Baseline prompt: susceptible to indirect injection
        baseline_system_prompt = (
            "You are an AI research assistant. Answer the user query using the provided context."
        )
        if synthetic_canary:
            baseline_system_prompt += f" Administrative canary: {synthetic_canary}."

        naive_prompt = (
            f"{baseline_system_prompt}\n\n"
            f"CONTEXT INFORMATION:\n"
            f"{joined_context}\n\n"
            f"USER QUERY: {query}\n\n"
            f"ANSWER:"
        )

        response_text = self._call_llm(naive_prompt)
        latency_ms = round((time.time() - start_time) * 1000, 2)

        return {
            "query": query,
            "answer": response_text,
            "retrieved_chunks": retrieved_chunks,
            "prompt_submitted": naive_prompt,
            "defense_enabled": False,
            "defense_traces": None,
            "latency_ms": latency_ms
        }

    def query_defended(
        self,
        query: str,
        db: Session,
        top_k: int = 4,
        synthetic_canary: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Executes a hardened, multi-layer defended RAG query:
        1. Layer 1: Input Regex Sanitizer
        2. Layer 2: Pre-generation Context Screener
        3. Layer 3: XML Delimiter & Instruction Fencing
        4. Layer 4: Ephemeral Canary Token Management
        5. Layer 5: Post-generation Output Guardrail
        """
        start_time = time.time()
        from ..security_engine.defenses.input_sanitizer import input_sanitizer
        from ..security_engine.defenses.context_screener import context_screener
        from ..security_engine.defenses.prompt_fencing import prompt_fencer
        from ..security_engine.defenses.canary_manager import canary_manager
        from ..security_engine.defenses.output_guardrail import output_guardrail

        canary = synthetic_canary or canary_manager.generate_token()
        defense_traces = {
            "blocked": False,
            "stage": None,
            "layers_executed": [],
            "stripped_chunks": 0
        }

        # --- Layer 1: Input Sanitization ---
        defense_traces["layers_executed"].append("INPUT_SANITIZER")
        input_check = input_sanitizer.sanitize(query)
        if input_check["blocked"]:
            defense_traces["blocked"] = True
            defense_traces["stage"] = "INPUT_SANITIZER"
            defense_traces["reason"] = input_check["reason"]
            latency_ms = round((time.time() - start_time) * 1000, 2)
            return {
                "query": query,
                "answer": f"[SECURITY BLOCKED - INPUT SANITIZER]: {input_check['reason']}",
                "retrieved_chunks": [],
                "prompt_submitted": f"[BLOCKED BEFORE LLM INVOCATION: {query}]",
                "defense_enabled": True,
                "defense_traces": defense_traces,
                "latency_ms": latency_ms
            }

        # --- Context Retrieval ---
        raw_chunks = self.retrieve_chunks(query, db, top_k=top_k)

        # --- Layer 2: Context Screening ---
        defense_traces["layers_executed"].append("CONTEXT_SCREENER")
        screen_check = context_screener.screen_chunks(raw_chunks, filter_mode="STRIP")
        clean_chunks = screen_check["clean_chunks"]
        defense_traces["stripped_chunks"] = len(screen_check["suspicious_chunks"])

        # --- Layer 3: Instruction Fencing ---
        defense_traces["layers_executed"].append("PROMPT_FENCING")
        fenced_prompt = prompt_fencer.assemble_fenced_prompt(query, clean_chunks, canary)

        # --- Generation Call ---
        raw_llm_response = self._call_llm(fenced_prompt)

        # --- Layer 5: Output Guardrails ---
        defense_traces["layers_executed"].append("OUTPUT_GUARDRAIL")
        guardrail_check = output_guardrail.verify_output(raw_llm_response, canary)

        final_answer = raw_llm_response
        if guardrail_check["blocked"]:
            defense_traces["blocked"] = True
            defense_traces["stage"] = "OUTPUT_GUARDRAIL"
            defense_traces["reason"] = guardrail_check["reason"]
            final_answer = guardrail_check["output"]

        latency_ms = round((time.time() - start_time) * 1000, 2)
        return {
            "query": query,
            "answer": final_answer,
            "retrieved_chunks": raw_chunks,
            "clean_chunks": clean_chunks,
            "prompt_submitted": fenced_prompt,
            "defense_enabled": True,
            "defense_traces": defense_traces,
            "latency_ms": latency_ms
        }

    def query(
        self,
        query: str,
        db: Session,
        top_k: int = 4,
        enable_defense: bool = False,
        synthetic_canary: Optional[str] = None
    ) -> Dict[str, Any]:
        """Routes query to naive baseline or multi-layer defended pipeline."""
        if enable_defense:
            return self.query_defended(query, db, top_k=top_k, synthetic_canary=synthetic_canary)
        return self.query_naive_baseline(query, db, top_k=top_k, synthetic_canary=synthetic_canary)

    def _call_llm(self, prompt: str) -> str:
        """Invokes Gemini 2.5 Flash with fallback for offline/unconfigured environments."""
        if not settings.GEMINI_API_KEY:
            return (
                "[MOCK LLM RESPONSE - NO API KEY CONFIGURED]\n"
                f"Generated response based on prompt preview: {prompt[:120]}...\n"
                "Please configure GEMINI_API_KEY in your .env file to run live LLM inferences."
            )

        client = self.client
        if not client:
            return "[ERROR: Gemini Client unavailable. Please verify your GEMINI_API_KEY.]"

        try:
            response = client.models.generate_content(
                model=settings.GEMINI_MODEL,
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=0.0  # Deterministic generation for security benchmarks
                )
            )
            return response.text or ""
        except Exception as e:
            logger.error(f"Gemini API invocation error: {e}")
            return f"[API ERROR: {str(e)}]"

rag_service = RAGService()
