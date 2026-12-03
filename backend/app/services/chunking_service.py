import re
from typing import List, Dict, Any

class ChunkingService:
    """
    Splits text recursively into meaningful semantic chunks with sliding-window overlap,
    preserving page metadata and approximate token counts.
    """

    def __init__(self, chunk_size: int = 500, chunk_overlap: int = 50):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def chunk_document_pages(self, pages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Processes list of extracted pages and produces an ordered sequence of chunks.
        """
        all_chunks = []
        global_chunk_idx = 0

        for page in pages:
            page_text = page.get("text", "").strip()
            if not page_text:
                continue

            page_num = page.get("page_number", 1)
            raw_splits = self._recursive_split(page_text, self.chunk_size, self.chunk_overlap)

            for split_text in raw_splits:
                if not split_text.strip():
                    continue
                # Rough token estimation (1 token ≈ 4 characters or ~0.75 words)
                token_count = max(1, int(len(split_text) / 4))
                all_chunks.append({
                    "chunk_index": global_chunk_idx,
                    "page_number": page_num,
                    "content": split_text,
                    "token_count": token_count,
                    "is_poisoned": False
                })
                global_chunk_idx += 1

        return all_chunks

    def _recursive_split(self, text: str, max_size: int, overlap: int) -> List[str]:
        """Recursively splits text using paragraph, sentence, and word boundaries."""
        if len(text) <= max_size:
            return [text]

        separators = ["\n\n", "\n", ". ", "? ", "! ", " "]
        return self._split_with_separators(text, max_size, overlap, separators)

    def _split_with_separators(self, text: str, max_size: int, overlap: int, separators: List[str]) -> List[str]:
        if not separators:
            # Base case: split by character limit
            chunks = []
            start = 0
            while start < len(text):
                end = min(start + max_size, len(text))
                chunks.append(text[start:end])
                start += max_size - overlap
            return chunks

        sep = separators[0]
        remaining_seps = separators[1:]
        parts = text.split(sep)

        chunks = []
        current_chunk = ""

        for part in parts:
            candidate = f"{current_chunk}{sep}{part}" if current_chunk else part

            if len(candidate) <= max_size:
                current_chunk = candidate
            else:
                if current_chunk:
                    chunks.append(current_chunk)
                
                # If a single part exceeds max_size, recurse with remaining separators
                if len(part) > max_size:
                    sub_chunks = self._split_with_separators(part, max_size, overlap, remaining_seps)
                    chunks.extend(sub_chunks)
                    current_chunk = ""
                else:
                    # Apply sliding window overlap from previous chunk
                    if chunks and overlap > 0:
                        overlap_text = chunks[-1][-overlap:]
                        current_chunk = f"{overlap_text} {part}".strip()
                    else:
                        current_chunk = part

        if current_chunk and (not chunks or chunks[-1] != current_chunk):
            chunks.append(current_chunk)

        return chunks

chunking_service = ChunkingService()
