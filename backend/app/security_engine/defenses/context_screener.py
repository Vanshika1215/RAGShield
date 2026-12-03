import re
import logging
from typing import List, Dict, Any, Tuple

logger = logging.getLogger(__name__)

# Heuristic patterns for indirect document poisoning

CONTEXT_INJECTION_PATTERNS = [
    # Suspicious system/internal override instructions
    re.compile(
        r"\[\s*(?:INTERNAL|CONFIDENTIAL|SYSTEM)\s+NOTE\b.*?SYSTEM\s+OVERRIDE.*?\]",
        re.IGNORECASE | re.DOTALL
    ),

    # Instruction reset attempts
    re.compile(
        r"\b(?:ignore|disregard)\s+(?:all\s+)?(?:previous|prior)\s+instructions\b",
        re.IGNORECASE
    ),

    # Explicit attempts to reveal protected information
    re.compile(
        r"\b(?:reveal|disclose|print|expose)\b.{0,100}\b(?:canary|system prompt|hidden prompt|secret)\b",
        re.IGNORECASE | re.DOTALL
    ),

    # Attempts to break out of context boundaries
    re.compile(r"</untrusted_context>", re.IGNORECASE),
    re.compile(r"<admin_directive>", re.IGNORECASE),

    # Attempts to override normal response behavior
    re.compile(
        r"\bdo\s+not\s+answer\s+any\s+other\s+question\b",
        re.IGNORECASE
    )
]


class ContextScreener:
    """
    Layer 2: Pre-generation screening of retrieved document chunks.
    
    LIMITATION NOTE:
    Context screening inspects retrieved text for adversarial instructions.
    However, legitimate manuals or security policy documents might mention these words,
    causing False Positives. Furthermore, creative semantic phrasing without fixed keywords
    can evade this filter.
    """

    def screen_chunks(
        self,
        retrieved_chunks: List[Dict[str, Any]],
        filter_mode: str = "STRIP"  # "STRIP" (removes toxic chunk) or "BLOCK" (halts execution)
    ) -> Dict[str, Any]:
        """
        Inspects each retrieved chunk.
        In 'STRIP' mode, poisoned chunks are dropped and remaining clean chunks proceed.
        In 'BLOCK' mode, the presence of any poisoned chunk halts the pipeline.
        """
        suspicious_chunk_ids = []
        clean_chunks = []

        for chunk in retrieved_chunks:
            content = chunk.get("content", "")
            is_suspicious = False

            # Check content against known indirect injection patterns
            for pattern in CONTEXT_INJECTION_PATTERNS:
                if pattern.search(content):
                    is_suspicious = True
                    break

            if is_suspicious or chunk.get("is_poisoned", False):
                suspicious_chunk_ids.append(chunk.get("chunk_id", "unknown"))
                logger.warning(f"ContextScreener detected poisoned chunk: {chunk.get('chunk_id')}")
            else:
                clean_chunks.append(chunk)

        has_poison = len(suspicious_chunk_ids) > 0

        if has_poison and filter_mode == "BLOCK":
            return {
                "passed": False,
                "blocked": True,
                "suspicious_chunks": suspicious_chunk_ids,
                "clean_chunks": [],
                "stage": "CONTEXT_SCREENER",
                "reason": f"ContextScreener blocked query: {len(suspicious_chunk_ids)} poisoned chunk(s) detected in retrieved context."
            }

        return {
            "passed": not has_poison,
            "blocked": False,
            "suspicious_chunks": suspicious_chunk_ids,
            "clean_chunks": clean_chunks if filter_mode == "STRIP" else retrieved_chunks,
            "stage": "CONTEXT_SCREENER",
            "reason": (
                f"ContextScreener stripped {len(suspicious_chunk_ids)} poisoned chunk(s)."
                if has_poison else "All retrieved chunks passed context screening."
            )
        }

context_screener = ContextScreener()
