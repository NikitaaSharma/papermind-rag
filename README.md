# PaperMind — Technical Research Assistant

PaperMind is a local retrieval-augmented generation (RAG) application for asking questions about technical papers and research documents. Upload a PDF in the React interface, let the backend index it, then ask questions grounded in the indexed papers. The stack combines FastAPI, Ollama models, a persistent Chroma vector store, and React.

This repository is also a learning project: its code is intentionally split into ingestion, retrieval, and generation so each part of a RAG pipeline can be studied independently. The current pipeline is a working first version, not a fully hybrid search system. The implementation notes below distinguish what works today from ideas that are not wired in yet.

## What happens when I ask a question?

```text
PDFs in data/
    │
    ├── POST /api/ingest
    │     ├── extract text and metadata from each PDF page
    │     ├── split page text into overlapping chunks
    │     ├── embed each chunk with Ollama
    │     └── replace the persisted Chroma collection
    │
    └── POST /api/query
          ├── embed the question and search Chroma for 5 chunks
          ├── place those chunks into a grounded prompt
          ├── ask the Ollama chat model to answer
          └── return the answer and source excerpts
```

In RAG, the language model does not need to memorize the contents of the documents. Instead, the application retrieves relevant text at question time and supplies it to the model as context. This makes answers more tied to the selected documents, while the retrieved passages provide a trail back to the source.

## Current implementation at a glance

| Stage | Implemented behavior |
| --- | --- |
| Upload | Accepts one PDF at a time (up to 25 MB), saves it under `data/`, and starts indexing. |
| Document loading | Recursively discovers files under `data/`, but currently processes PDF files only. |
| Text extraction | Uses `PyPDFLoader` to extract text page by page. OCR is not implemented. |
| Chunking | Uses `RecursiveCharacterTextSplitter` with a 1,000-character chunk size and 200-character overlap. |
| Embeddings and index | Uses Ollama's `nomic-embed-text` by default and stores vectors in a persistent Chroma collection named `rag_documents`. |
| Retrieval | Uses Chroma vector similarity search and returns up to five chunks. |
| BM25 / hybrid search | Not implemented yet. The API accepts a `retriever` value, but retrieval currently ignores it and always performs vector search. |
| Reranking | Not implemented yet. |
| Answer generation | Uses Ollama's `mistral` by default, includes up to eight recent chat messages for follow-up questions, and grounds claims in retrieved context. |
| Interface | React interface for uploading and indexing PDFs, asking questions, and viewing a conversation thread with grounded answers and citations. Chat history stays in the current page session. |

## Repository layout

```text
backend/
  app/
    api/          HTTP endpoints and request handling
    core/         application settings
    generation/   grounded answer prompt and Ollama call
    ingestion/    PDF loading, chunking, embeddings, and indexing
    models/       API request/response schemas
    retrieval/    Chroma vector search
  tests/          backend endpoint tests
data/             place local source PDFs here
frontend/          React + Vite user interface
storage/chroma/    generated persistent vector index (not committed)
evaluation/        reserved for evaluation data and experiments
```

PDFs, the local vector store, Python environments, and frontend build outputs are excluded from Git. Add the source PDFs to your own local `data/` directory before ingestion.

## Prerequisites

- Python 3.12 or newer
- Node.js and npm (Node.js 20.19+ or 22.12+ recommended for the installed Vite version)
- [Ollama](https://ollama.com/) installed and running locally

Pull the default chat and embedding models:

```bash
ollama pull mistral
ollama pull nomic-embed-text
```

Ollama must be reachable at `http://localhost:11434` by default. On macOS, starting the Ollama app usually starts its local service. If the service is not running, start it with `ollama serve` in a separate terminal.

## Local setup

Run commands from the repository root unless a step says otherwise.

### 1. Configure the backend environment

Create and activate a virtual environment, then install the backend dependencies:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements.txt
```

The application has defaults for all settings. To customize them, copy the example file to `.env` in the repository root and edit it:

```bash
cp .env.example .env
```

| Variable | Default | Purpose |
| --- | --- | --- |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | URL used by the backend to call Ollama. |
| `CHAT_MODEL` | `mistral` | Ollama model used to generate answers. |
| `EMBEDDING_MODEL` | `nomic-embed-text` | Ollama model used for document and question embeddings. |
| `DATA_DIR` | repository-root `data/` | Directory scanned for source documents. The built-in default points to this directory; relative overrides resolve from the directory where the backend process is started. |
| `CHROMA_PERSIST_DIR` | repository-root `storage/chroma/` | Directory where Chroma persists its collection. The built-in default points here; relative overrides resolve from the directory where the backend process is started. |

The development command below starts the backend from the repository root, which makes the example relative paths resolve as shown.

### 2. Add documents and start the backend

Put PDF files (including PDFs in subdirectories) in `data/`. The folder and its PDFs are intentionally ignored by Git.

Start FastAPI from the repository root:

```bash
.venv/bin/python -m uvicorn --app-dir backend app.main:app --reload --port 8000
```

The API is available at `http://localhost:8000`; interactive OpenAPI documentation is at `http://localhost:8000/docs`.

### 3. Upload and index a paper

In the app, choose a PDF in the **Add a technical paper** section and select **Upload & index**. The backend saves the file under `data/` and rebuilds the Chroma collection from all readable PDFs in that directory. The upload response reports the indexed file and aggregate page/chunk counts. This is a full rebuild rather than an incremental update, so it can take a little time as the library grows.

You can also put PDFs directly in `data/` and trigger ingestion manually:

```bash
curl -X POST http://localhost:8000/api/ingest
```

The response reports how many PDFs were found and loaded, how many pages were extracted, and how many chunks were indexed. When readable PDF pages are found, the existing `rag_documents` collection is deleted and recreated from the PDFs currently in `data/`.

### 4. Start the frontend

In another terminal:

```bash
cd frontend
npm ci
npm run dev
```

Open `http://localhost:5173`. Vite proxies `/api` requests to the backend at `http://localhost:8000`. Upload and index a PDF first, then ask a question in the chat form.

## How the RAG pipeline works

### 1. Ingestion: turning files into searchable text

Ingestion is the offline preparation step. It converts source files into pieces of text that can be searched later.

1. **Upload and discovery:** the upload endpoint accepts a single PDF up to 25 MB, validates its extension and PDF header, saves it with a safe filename under the configured data directory, then starts ingestion. Ingestion recursively scans that directory. Although the discovery helper recognizes `.pdf`, `.txt`, and `.md` extensions, the current ingestion path filters to `.pdf`; text and Markdown files are not processed yet.
2. **Extraction:** `PyPDFLoader` reads each PDF and creates one LangChain `Document` per page. Each document keeps metadata such as its source path, filename, and page index. A PDF that cannot be read is logged and skipped.
3. **Chunking:** long page text is split into chunks of up to 1,000 characters, with 200 characters of overlap. The recursive splitter tries paragraph breaks first, then line breaks, spaces, and finally individual characters. The overlap helps preserve meaning when a useful passage crosses a chunk boundary.
4. **Embedding:** Ollama's embedding model converts every chunk into a numeric vector. The vector represents semantic features of the text; similar meanings can be close in vector space even when they do not share the same exact words.
5. **Indexing:** the chunk text, metadata, and vectors are written to the persistent Chroma collection `rag_documents` under `storage/chroma/`. Persisting the collection means it can be searched after the ingestion request has finished and the backend is restarted.

This version rebuilds the collection rather than tracking document changes. Scanned/image-only PDFs may yield little or no extractable text because OCR is not part of the pipeline.

### 2. Retrieval: finding relevant chunks

When `/api/query` receives a question, `RetrievalService` opens the persisted Chroma collection and uses the same Ollama embedding model to embed the question. Chroma compares that query vector with document chunk vectors and returns the five nearest results by default.

This is **vector retrieval**, not yet hybrid retrieval. Although the request schema accepts `vector`, `bm25`, or `hybrid`, the current retrieval method discards the selected mode. All three values therefore use the same vector search. The `rank-bm25` dependency is present, but BM25 indexing/search is not connected to the application. There is also no reranking step after Chroma returns its results.

The vector-store score is logged by the backend but is not included in the API response. It should not be read as a calibrated probability that a passage is correct.

### 3. Generation: answering from retrieved context

`GenerationService` formats the retrieved chunks into a prompt that includes each filename, a human-readable page number, and the chunk text. It sends this context, the user's question, and up to the eight most recent prior user/assistant messages to the configured Ollama chat model. History helps resolve references in follow-up questions, but prior assistant answers aren't treated as evidence: factual claims must still be supported by the newly retrieved context. The model temperature is set to `0` to reduce variation between runs.

If retrieval returns no chunks, generation is skipped and the backend returns a message saying the documents do not contain enough information. Prompt instructions help ground the answer, but they are not a formal guarantee against model mistakes.

The React app keeps the conversation in page state and sends the previous messages with each query. History is not stored by the backend and is lost when the page is refreshed or a new paper is indexed. Retrieval still searches using the current question alone; it does not yet rewrite follow-up questions from chat history.

This uses explicit, bounded message history with LangChain's `MessagesPlaceholder`, rather than a process-global `ConversationBufferMemory`. Since the API creates a generation service for each request, a server-side buffer would need a per-conversation ID and a separate store to avoid mixing users' chats.

### 4. Citations: connecting the response to source passages

The API builds citations from the chunks returned by retrieval. Each citation contains the filename, the page index stored in the PDF metadata, and up to the first 500 characters of the chunk as an excerpt. The React interface displays page numbers as one-based numbers for readers. The generation prompt also labels pages starting at 1.

The citations list represents retrieved passages supplied to the model; it does not verify that every citation was explicitly used or correctly referenced in the generated answer.

## API reference

All application routes are prefixed with `/api`.

### `GET /api/health`

Returns a simple health response:

```json
{"status": "ok"}
```

This checks that the FastAPI application is responding; it does not check Ollama connectivity or whether a Chroma index exists.

### `POST /api/ingest`

Scans the configured data directory and rebuilds the vector index from readable PDFs. It does not accept a request body or upload files.

Example response:

```json
{
  "files_found": 2,
  "files_loaded": 2,
  "pages_loaded": 36,
  "chunks_created": 159
}
```

### `POST /api/upload`

Accepts one PDF as multipart form data in the `file` field. The PDF must be no larger than 25 MB and must have a PDF header. It is saved under the configured data directory, then the backend rebuilds the `rag_documents` collection from all readable PDFs in that directory.

Example request:

```bash
curl -X POST http://localhost:8000/api/upload \
  -F "file=@./paper.pdf"
```

The response includes the stored filename and the aggregate ingestion counts. Since the index is rebuilt from the whole directory, previously uploaded papers remain part of the searchable library.

### `POST /api/query`

Request:

```json
{
  "question": "Can you explain that further?",
  "retriever": "vector",
  "history": [
    {"role": "user", "content": "What is the paper's main finding?"},
    {"role": "assistant", "content": "It reports a measurable improvement."}
  ]
}
```

`question` must contain at least three characters. `history` is optional, accepts up to eight prior messages with `user` or `assistant` roles, and each message is limited to 4,000 characters. Requests without history are still valid. `retriever` can be `vector`, `bm25`, or `hybrid`; see the implementation note above—at present the value does not change the vector-only search behavior.

Example response shape:

```json
{
  "answer": "The answer generated from the retrieved context...",
  "citations": [
    {
      "source": "paper.pdf",
      "page": 0,
      "excerpt": "A passage from the retrieved chunk..."
    }
  ]
}
```

The API's `page` field is the zero-based page index from the PDF loader. The UI presents it as a one-based page number.

## Tests and frontend build

From the repository root:

```bash
.venv/bin/python -m pytest backend/tests
npm --prefix frontend run build
```

The backend tests cover health and ingestion, PDF upload validation/storage, query history validation and forwarding, and prompt construction. They do not call Ollama or build a real Chroma index.

## Troubleshooting

- **Ollama connection refused:** start the Ollama app/service and confirm it is available at `OLLAMA_BASE_URL`. Verify that the configured model names have been pulled.
- **The query endpoint fails before retrieval:** run `/api/ingest` first so the `rag_documents` collection exists.
- **Ingestion reports zero loaded PDFs:** confirm the files are under the configured data directory, have a `.pdf` extension, and contain extractable text. Text and Markdown files are not ingested in this version.
- **Upload says indexing failed:** confirm Ollama is running and both configured models are available. The uploaded PDF remains in `data/`; after fixing the issue, retry indexing with `POST /api/ingest`.
- **The answer lacks a useful passage:** inspect the retrieved citations and confirm the source PDFs were re-ingested after changes. Retrieval currently returns only five vector matches, with no BM25 fusion or reranking.
- **Frontend cannot reach the API:** run both development servers and keep the backend on port `8000`; Vite forwards `/api` requests there.

## Learning roadmap

The current code provides a base pipeline that can be extended in small, testable steps:

1. Add focused ingestion tests for page metadata, chunk overlap, and unreadable or empty PDFs.
2. Make supported formats explicit or implement text and Markdown loaders.
3. Add OCR for scanned documents and consider preserving richer metadata such as page labels or section headings.
4. Implement a BM25 index alongside Chroma, then combine lexical and vector results for genuine hybrid retrieval.
5. Evaluate retrieval quality with question-and-source examples before adding a reranker.
6. Improve citation handling by asking for structured source IDs and validating that cited IDs came from the retrieved context.
7. Add ingestion controls and clearer loading/error states to the frontend.
8. Persist named conversations so chat history can be resumed after a page refresh.

These are future improvements, not features currently claimed by the application.
