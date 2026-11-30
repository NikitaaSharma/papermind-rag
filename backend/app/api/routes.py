import logging
import time

from fastapi import APIRouter

from app.core.config import settings
from app.generation.service import GenerationService
from app.ingestion.pipeline import ingest_pdfs
from app.models.schemas import (
    AnswerResponse,
    Citation,
    HealthResponse,
    IngestionResponse,
    QuestionRequest,
)
from app.retrieval.service import RetrievalService

router = APIRouter()
logger = logging.getLogger("rag.api")


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse()


@router.post("/ingest", response_model=IngestionResponse)
def ingest() -> IngestionResponse:
    start_time = time.time()
    logger.info("Ingestion requested: data_dir=%s", settings.data_dir)

    try:
        result = ingest_pdfs(
            data_dir=settings.data_dir,
            persist_directory=settings.chroma_persist_dir,
            embedding_model=settings.embedding_model,
            ollama_base_url=settings.ollama_base_url,
        )
        duration = time.time() - start_time
        logger.info(
            "Ingestion complete: files=%d pages=%d chunks=%d duration=%.2fs",
            result.files_loaded,
            result.pages_loaded,
            result.chunks_created,
            duration,
        )
        return IngestionResponse(**result.__dict__)

    except Exception:
        duration = time.time() - start_time
        logger.exception("Ingestion failed after %.2fs", duration)
        raise


@router.post("/query", response_model=AnswerResponse)
def query(request: QuestionRequest) -> AnswerResponse:
    start_time = time.time()
    logger.info(
        "Query received: chars=%d retriever=%s",
        len(request.question),
        request.retriever,
    )

    try:
        retrieval = RetrievalService(
            persist_directory=settings.chroma_persist_dir,
            embedding_model=settings.embedding_model,
            ollama_base_url=settings.ollama_base_url,
        )
        matches = retrieval.retrieve(request.question, mode=request.retriever, k=5)

        documents = [match.document for match in matches]
        generator = GenerationService(
            chat_model=settings.chat_model,
            ollama_base_url=settings.ollama_base_url,
        )
        answer = generator.generate(request.question, documents)

        citations = [
            Citation(
                source=match.document.metadata.get("file_name", "unknown"),
                page=int(match.document.metadata.get("page", 0)),
                excerpt=match.document.page_content[:500],
            )
            for match in matches
        ]

        duration = time.time() - start_time
        logger.info(
            "Query complete: citations=%d answer_chars=%d duration=%.2fs",
            len(citations),
            len(answer),
            duration,
        )
        return AnswerResponse(answer=answer, citations=citations)

    except Exception:
        duration = time.time() - start_time
        logger.exception("Query failed after %.2fs", duration)
        raise