from typing import Literal

from pydantic import BaseModel, Field


class Citation(BaseModel):
    source: str
    page: int | None = None
    excerpt: str


class QuestionRequest(BaseModel):
    question: str = Field(min_length=3)
    retriever: Literal["vector", "bm25", "hybrid"] = "hybrid"


class AnswerResponse(BaseModel):
    answer: str
    citations: list[Citation]


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"


class IngestionResponse(BaseModel):
    files_found: int
    files_loaded: int
    pages_loaded: int
    chunks_created: int


class DocumentUploadResponse(IngestionResponse):
    filename: str
