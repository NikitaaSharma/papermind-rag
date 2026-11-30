import logging
import time
from dataclasses import dataclass
from pathlib import Path

import chromadb
from langchain_community.document_loaders import PyPDFLoader
from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_ollama import OllamaEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

logger = logging.getLogger("rag.ingestion")


@dataclass(frozen=True)
class IngestionResult:
    files_found: int
    files_loaded: int
    pages_loaded: int
    chunks_created: int


def build_text_splitter(chunk_size: int = 1000, chunk_overlap: int = 200):
    return RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", " ", ""],
    )


def supported_files(data_dir: str | Path) -> list[Path]:
    directory = Path(data_dir)
    if not directory.exists():
        return []

    return sorted(
        path
        for path in directory.rglob("*")
        if path.is_file() and path.suffix.lower() in {".pdf", ".txt", ".md"}
    )


def load_documents(files: list[Path]) -> tuple[list[Document], int]:
    documents: list[Document] = []
    files_loaded = 0

    for file_path in files:
        if file_path.suffix.lower() != ".pdf":
            continue

        try:
            loaded = PyPDFLoader(str(file_path)).load()
        except Exception as exc:
            logger.warning("Skipping PDF file=%s error=%s", file_path, exc)
            continue

        if not loaded:
            continue

        files_loaded += 1
        for document in loaded:
            document.metadata["source"] = str(file_path)
            document.metadata["file_name"] = file_path.name
            document.metadata.setdefault("page", document.metadata.get("page", 0))
        documents.extend(loaded)

    return documents, files_loaded


def ingest_pdfs(
    data_dir: str | Path,
    persist_directory: str | Path,
    embedding_model: str,
    ollama_base_url: str,
    collection_name: str = "rag_documents",
) -> IngestionResult:
    files = supported_files(data_dir)
    pdf_files = [file for file in files if file.suffix.lower() == ".pdf"]

    logger.info("PDF discovery complete: files=%d data_dir=%s", len(pdf_files), data_dir)

    start_time = time.time()
    pages, files_loaded = load_documents(pdf_files)
    duration = time.time() - start_time
    logger.info(
        "PDF loading complete: files_loaded=%d pages=%d duration=%.2fs",
        files_loaded,
        len(pages),
        duration,
    )

    if not pages:
        logger.warning("Ingestion skipped: no readable PDF pages found")
        return IngestionResult(
            files_found=len(pdf_files),
            files_loaded=0,
            pages_loaded=0,
            chunks_created=0,
        )

    start_time = time.time()
    chunks = build_text_splitter().split_documents(pages)
    logger.info(
        "Text splitting complete: pages=%d chunks=%d duration=%.2fs",
        len(pages),
        len(chunks),
        time.time() - start_time,
    )

    persist_path = Path(persist_directory)
    persist_path.mkdir(parents=True, exist_ok=True)

    client = chromadb.PersistentClient(path=str(persist_path))
    try:
        client.delete_collection(collection_name)
        logger.info("Deleted existing Chroma collection: %s", collection_name)
    except Exception:
        logger.info("Chroma collection does not exist; creating: %s", collection_name)

    embeddings = OllamaEmbeddings(
        model=embedding_model,
        base_url=ollama_base_url,
    )

    start_time = time.time()
    logger.info("Creating Ollama embeddings and writing Chroma collection")
    Chroma.from_documents(
        documents=chunks,
        embedding=embeddings,
        collection_name=collection_name,
        persist_directory=str(persist_path),
    )
    logger.info(
        "Chroma indexing complete: chunks=%d duration=%.2fs",
        len(chunks),
        time.time() - start_time,
    )

    return IngestionResult(
        files_found=len(pdf_files),
        files_loaded=files_loaded,
        pages_loaded=len(pages),
        chunks_created=len(chunks),
    )
