import logging
import time
from dataclasses import dataclass
from pathlib import Path

from langchain_core.documents import Document
from langchain_chroma import Chroma
from langchain_ollama import OllamaEmbeddings

logger = logging.getLogger("rag.retrieval")


@dataclass(frozen=True)
class RetrievedChunk:
    document: Document
    score: float


class RetrievalService:
    """Retrieves relevant document chunks from the persisted Chroma index."""

    def __init__(
        self,
        persist_directory: str | Path,
        embedding_model: str,
        ollama_base_url: str,
        collection_name: str = "rag_documents",
    ) -> None:
        self.persist_directory = str(persist_directory)
        self.collection_name = collection_name
        self.embeddings = OllamaEmbeddings(
            model=embedding_model,
            base_url=ollama_base_url,
        )

    def retrieve(
        self,
        question: str,
        mode: str = "hybrid",
        k: int = 5,
    ) -> list[RetrievedChunk]:
        del mode  # Vector retrieval is the first implementation stage.

        vector_store = Chroma(
            collection_name=self.collection_name,
            embedding_function=self.embeddings,
            persist_directory=self.persist_directory,
        )

        start_time = time.time()
        matches = vector_store.similarity_search_with_score(question, k=k)
        duration = time.time() - start_time

        logger.info(
            "Retrieved %d chunks for query '%s' in %.2f seconds.",
            len(matches),
            question,
            duration,
        )

        for document, score in matches:
            metadata = document.metadata
            logger.info(
                "Source selected: file=%s page=%d score=%.4f",
                metadata.get("file_name", "unknown"),
                int(metadata.get("page", 0)) + 1,
                float(score),
            )

        return [
            RetrievedChunk(document=document, score=float(score))
            for document, score in matches
        ]
