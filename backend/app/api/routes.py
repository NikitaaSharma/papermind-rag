import logging
import re
import time
import uuid
from pathlib import Path

from fastapi import APIRouter, File, HTTPException, UploadFile

from app.core.config import settings
from app.generation.service import GenerationService
from app.ingestion.pipeline import ingest_pdfs
from app.models.schemas import (
    AnswerResponse,
    Citation,
    DocumentUploadResponse,
    HealthResponse,
    IngestionResponse,
    QuestionRequest,
)
from app.retrieval.service import RetrievalService

router = APIRouter()
logger = logging.getLogger("rag.api")
MAX_PDF_SIZE_BYTES = 25 * 1024 * 1024


def _safe_pdf_filename(filename: str | None) -> str:
    normalized_name = (filename or "").replace("\\", "/").rsplit("/", 1)[-1]
    original_path = Path(normalized_name)
    if original_path.suffix.lower() != ".pdf":
        raise HTTPException(status_code=415, detail="Only PDF files can be uploaded.")

    stem = re.sub(r"[^A-Za-z0-9._ -]+", "_", original_path.stem).strip(" ._-")[:120]
    return f"{stem or 'paper'}.pdf"


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse()


@router.post("/ingest", response_model=IngestionResponse)
def ingest() -> IngestionResponse:
    start_time = time.time()
    data_dir = settings.resolved_data_dir
    persist_directory = settings.resolved_chroma_persist_dir
    logger.info("Ingestion requested: data_dir=%s", data_dir)

    try:
        result = ingest_pdfs(
            data_dir=data_dir,
            persist_directory=persist_directory,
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


@router.post("/upload", response_model=DocumentUploadResponse)
def upload_paper(file: UploadFile = File(...)) -> DocumentUploadResponse:
    filename = _safe_pdf_filename(file.filename)
    file_content = file.file.read(MAX_PDF_SIZE_BYTES + 1)

    if len(file_content) > MAX_PDF_SIZE_BYTES:
        raise HTTPException(
            status_code=413,
            detail="The PDF exceeds the 25 MB upload limit.",
        )
    if b"%PDF-" not in file_content[:1024]:
        raise HTTPException(
            status_code=400,
            detail="The uploaded file does not appear to be a valid PDF.",
        )

    data_dir = settings.resolved_data_dir
    data_dir.mkdir(parents=True, exist_ok=True)

    original_path = Path(filename)
    destination: Path | None = None
    for attempt in range(5):
        stored_filename = (
            filename
            if attempt == 0
            else f"{original_path.stem}-{uuid.uuid4().hex[:8]}.pdf"
        )
        candidate = data_dir / stored_filename
        try:
            with candidate.open("xb") as uploaded_file:
                uploaded_file.write(file_content)
            destination = candidate
            break
        except FileExistsError:
            continue

    if destination is None:
        raise HTTPException(
            status_code=409,
            detail="Could not create a unique filename for this upload.",
        )

    start_time = time.time()
    persist_directory = settings.resolved_chroma_persist_dir
    logger.info("Upload saved: file=%s data_dir=%s", destination.name, data_dir)

    try:
        result = ingest_pdfs(
            data_dir=data_dir,
            persist_directory=persist_directory,
            embedding_model=settings.embedding_model,
            ollama_base_url=settings.ollama_base_url,
        )
        duration = time.time() - start_time
        logger.info(
            "Upload indexed: file=%s files=%d pages=%d chunks=%d duration=%.2fs",
            destination.name,
            result.files_loaded,
            result.pages_loaded,
            result.chunks_created,
            duration,
        )
        return DocumentUploadResponse(filename=destination.name, **result.__dict__)
    except Exception:
        duration = time.time() - start_time
        logger.exception(
            "Upload indexing failed: file=%s duration=%.2fs",
            destination.name,
            duration,
        )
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
            persist_directory=settings.resolved_chroma_persist_dir,
            embedding_model=settings.embedding_model,
            ollama_base_url=settings.ollama_base_url,
        )
        matches = retrieval.retrieve(request.question, mode=request.retriever, k=5)

        documents = [match.document for match in matches]
        generator = GenerationService(
            chat_model=settings.chat_model,
            ollama_base_url=settings.ollama_base_url,
        )
        history = [(message.role, message.content) for message in request.history]
        answer = generator.generate(request.question, documents, history=history)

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