import logging
from typing import List, Union
import numpy as np
from sentence_transformers import SentenceTransformer
from ..core.config import settings

logger = logging.getLogger(__name__)

class EmbeddingService:
    """
    Generates dense vector embeddings using Sentence Transformers (all-MiniLM-L6-v2).
    Uses lazy model initialization to avoid overhead during import/startup.
    """

    def __init__(self, model_name: str = None):
        self.model_name = model_name or settings.EMBEDDING_MODEL_NAME
        self._model: SentenceTransformer = None

    @property
    def model(self) -> SentenceTransformer:
        """Lazy-loaded SentenceTransformer instance."""
        if self._model is None:
            logger.info(f"Loading SentenceTransformer model: '{self.model_name}'...")
            self._model = SentenceTransformer(self.model_name)
            logger.info(f"Embedding model loaded successfully (Dimension: {settings.EMBEDDING_DIMENSION}).")
        return self._model

    def encode(self, texts: Union[str, List[str]], batch_size: int = 32) -> np.ndarray:
        """
        Encodes a single text or list of texts into dense vectors.
        Returns:
            np.ndarray of shape (N, 384) with dtype float32
        """
        if isinstance(texts, str):
            texts = [texts]

        if not texts:
            return np.empty((0, settings.EMBEDDING_DIMENSION), dtype=np.float32)

        embeddings = self.model.encode(
            texts,
            batch_size=batch_size,
            show_progress_bar=False,
            convert_to_numpy=True,
            normalize_embeddings=False  # Normalization is explicitly handled by VectorStore
        )
        return embeddings.astype(np.float32)

embedding_service = EmbeddingService()
