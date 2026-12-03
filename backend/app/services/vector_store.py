import os
import logging
from pathlib import Path
from typing import Optional, List, Dict, Set, Tuple
import numpy as np
import faiss

from ..core.config import settings

logger = logging.getLogger(__name__)

class VectorStore:
    """
    FAISS Vector Store Manager using L2-Normalized Inner Product (Cosine Similarity)
    wrapped in IndexIDMap2 for explicit int64 ID mapping and deletion consistency.
    """

    def __init__(self, index_path: Optional[Path] = None, dimension: Optional[int] = None):
        self.index_path = Path(index_path or settings.FAISS_INDEX_PATH)
        self.dimension = dimension or settings.EMBEDDING_DIMENSION
        self.index: faiss.IndexIDMap2 = self._load_or_create_index()

    def _load_or_create_index(self) -> faiss.IndexIDMap2:
        """Loads an existing index from disk or creates a fresh IndexIDMap2(IndexFlatIP)."""
        self.index_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Clean up any leftover temporary files from interrupted writes
        tmp_path = Path(f"{self.index_path}.tmp")
        if tmp_path.exists():
            logger.warning(f"Found orphaned temporary FAISS file: {tmp_path}. Cleaning up.")
            try:
                tmp_path.unlink()
            except OSError as e:
                logger.error(f"Failed to remove orphaned tmp index: {e}")

        if self.index_path.exists():
            try:
                loaded_index = faiss.read_index(str(self.index_path))
                # Ensure the loaded index is an IndexIDMap or IndexIDMap2
                if not isinstance(loaded_index, (faiss.IndexIDMap, faiss.IndexIDMap2)):
                    logger.warning("Loaded index was not IndexIDMap2. Wrapping in IndexIDMap2.")
                    loaded_index = faiss.IndexIDMap2(loaded_index)
                logger.info(f"Loaded existing FAISS index from {self.index_path} with {loaded_index.ntotal} vectors.")
                return loaded_index
            except Exception as e:
                logger.error(f"Error reading index from {self.index_path}: {e}. Creating new index.")

        logger.info(f"Creating new FAISS IndexIDMap2(IndexFlatIP) of dimension {self.dimension}.")
        base_index = faiss.IndexFlatIP(self.dimension)
        return faiss.IndexIDMap2(base_index)

    def save(self) -> None:
        """
        Atomic serialization protocol:
        1. Write to temporary file (.tmp)
        2. Replace target file via atomic os.replace
        """
        tmp_path = Path(f"{self.index_path}.tmp")
        try:
            faiss.write_index(self.index, str(tmp_path))
            os.replace(str(tmp_path), str(self.index_path))
            logger.debug(f"Saved FAISS index atomically to {self.index_path} ({self.index.ntotal} vectors).")
        except Exception as e:
            if tmp_path.exists():
                try:
                    tmp_path.unlink()
                except OSError:
                    pass
            logger.error(f"Failed to save FAISS index atomically: {e}")
            raise e

    def add_vectors(self, embeddings: np.ndarray, faiss_ids: List[int]) -> List[int]:
        """
        Adds vectors to index with exact faiss_ids.
        Applies L2 normalization in-place so Inner Product equals Cosine Similarity.
        """
        if len(faiss_ids) == 0:
            return []

        vectors = np.ascontiguousarray(embeddings, dtype=np.float32)
        if vectors.ndim == 1:
            vectors = vectors.reshape(1, -1)

        if vectors.shape[1] != self.dimension:
            raise ValueError(f"Vector dimension mismatch: expected {self.dimension}, got {vectors.shape[1]}")

        if vectors.shape[0] != len(faiss_ids):
            raise ValueError(f"Mismatch between vector count ({vectors.shape[0]}) and ID count ({len(faiss_ids)})")

        # In-place L2 normalization for Cosine Similarity
        faiss.normalize_L2(vectors)

        id_array = np.ascontiguousarray(faiss_ids, dtype=np.int64)
        self.index.add_with_ids(vectors, id_array)
        self.save()
        logger.info(f"Successfully added {len(faiss_ids)} vectors to FAISS index (Total: {self.index.ntotal}).")
        return faiss_ids

    def remove_ids(self, faiss_ids: List[int]) -> int:
        """Removes vectors corresponding to given IDs and saves updated index."""
        if not faiss_ids:
            return 0

        id_array = np.ascontiguousarray(faiss_ids, dtype=np.int64)
        removed_count = self.index.remove_ids(id_array)
        self.save()
        logger.info(f"Removed {removed_count} vectors from FAISS index (Remaining: {self.index.ntotal}).")
        return removed_count

    def reload(self) -> None:
        """Reloads the index from disk if the file exists."""
        self.index = self._load_or_create_index()

    def search(self, query_embedding: np.ndarray, top_k: int = 4) -> List[Dict[str, float]]:
        """
        Performs Cosine Similarity search over L2-normalized vectors.
        Returns list of dicts with 'faiss_id' and 'similarity_score'.
        """
        if self.index.ntotal == 0 and self.index_path.exists():
            self.reload()

        if self.index.ntotal == 0:
            return []

        query = np.ascontiguousarray(query_embedding, dtype=np.float32)
        if query.ndim == 1:
            query = query.reshape(1, -1)

        # L2-normalize query vector for exact cosine similarity
        faiss.normalize_L2(query)

        k = min(top_k, self.index.ntotal)
        scores, indices = self.index.search(query, k)

        results = []
        for idx, score in zip(indices[0], scores[0]):
            if idx != -1:  # FAISS returns -1 for empty search slots
                results.append({
                    "faiss_id": int(idx),
                    "similarity_score": round(float(score), 4)
                })
        return results

    def get_indexed_ids(self) -> Set[int]:
        """Extracts the complete set of integer IDs currently indexed in FAISS."""
        if self.index.ntotal == 0 and self.index_path.exists():
            self.reload()
        if self.index.ntotal == 0:
            return set()
        id_array = faiss.vector_to_array(self.index.id_map)
        return set(id_array.tolist())

    def reconcile_with_db(self, db_faiss_ids: Set[int]) -> Dict[str, any]:
        """
        Compares the complete set of FAISS IDs against PostgreSQL active faiss_ids.
        Removes any orphans from FAISS. Returns missing IDs that require re-embedding.
        """
        if self.index.ntotal == 0 and self.index_path.exists():
            self.reload()
        current_faiss_ids = self.get_indexed_ids()
        orphans = current_faiss_ids - db_faiss_ids
        missing = db_faiss_ids - current_faiss_ids

        logger.info(
            f"FAISS Reconciliation: {len(current_faiss_ids)} in FAISS, {len(db_faiss_ids)} in DB. "
            f"Orphans: {len(orphans)}, Missing: {len(missing)}"
        )

        if orphans:
            self.remove_ids(list(orphans))

        return {
            "synced": len(missing) == 0 and len(orphans) == 0,
            "orphans_removed": len(orphans),
            "missing_in_faiss": list(missing),
            "total_active_in_faiss": self.index.ntotal,
            "total_active_in_db": len(db_faiss_ids)
        }

    def rebuild_index(self, embeddings: np.ndarray, faiss_ids: List[int]) -> bool:
        """
        Completely rebuilds index from a fresh batch of vectors and IDs.
        Verifies set equality upon completion.
        """
        logger.info(f"Rebuilding FAISS index from scratch with {len(faiss_ids)} vectors...")
        base_index = faiss.IndexFlatIP(self.dimension)
        new_index = faiss.IndexIDMap2(base_index)

        if len(faiss_ids) > 0:
            vectors = np.ascontiguousarray(embeddings, dtype=np.float32)
            if vectors.ndim == 1:
                vectors = vectors.reshape(1, -1)
            faiss.normalize_L2(vectors)
            id_array = np.ascontiguousarray(faiss_ids, dtype=np.int64)
            new_index.add_with_ids(vectors, id_array)

        self.index = new_index
        self.save()

        # Strict post-rebuild verification assertion
        rebuilt_ids = self.get_indexed_ids()
        expected_ids = set(faiss_ids)
        if rebuilt_ids != expected_ids:
            discrepancy = expected_ids.symmetric_difference(rebuilt_ids)
            raise AssertionError(f"Index rebuild verification failed! ID discrepancy: {discrepancy}")

        logger.info(f"FAISS index successfully rebuilt and verified! Active vectors: {self.index.ntotal}")
        return True

# Shared VectorStore singleton for application-wide consistency
vector_store = VectorStore()

