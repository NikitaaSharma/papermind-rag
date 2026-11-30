# PaperMind — Technical Research Assistant

PaperMind is a local retrieval-augmented QA project for technical papers and research documentation. The stack uses Python, FastAPI, LangChain, Ollama, Chroma, BM25, React, and Vite.

## Structure

- `backend/app/` — FastAPI application, ingestion, retrieval, reranking, and generation
- `backend/tests/` — backend tests
- `frontend/` — React chat interface
- `data/` — source PDFs and documents
- `storage/` — generated vector indexes and persisted state
- `evaluation/` — retrieval and answer evaluation datasets

## Local setup

### Prerequisites

- Python 3.12
- Ollama
- Node.js 20 or newer

Download the local models:

```bash
ollama pull mistral
ollama pull nomic-embed-text
```

### Backend

```bash
uv pip install --python .venv/bin/python -r backend/requirements.txt
cd backend
../.venv/bin/uvicorn app.main:app --reload --port 8000
```

API documentation: http://localhost:8000/docs

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Frontend: http://localhost:5173

## Planned pipeline

```text
Documents
  -> load and split
  -> Ollama embeddings
  -> Chroma + BM25
  -> hybrid retrieval
  -> reranking
  -> Mistral answer with citations
```

The current query endpoint is an implementation skeleton. It should be replaced as the ingestion, retrieval, reranking, and generation modules are completed.
