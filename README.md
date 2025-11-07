# FASTSIGNS Expert Assistant (v1)

A minimal end-to-end Retrieval Augmented Generation (RAG) app for FASTSIGNS franchisees. Upload PDFs or text-based documents and chat with an assistant that uses Qdrant for vector storage and OpenAI for embeddings + answers.

## Features

- Drag-and-drop style document ingestion over HTTP (PDF + UTF-8 text/markdown/html)
- Automatic chunking, embedding (`text-embedding-3-small`), and storage in Qdrant
- Lightweight FastAPI backend with `/api/chat` and `/api/ingest`
- Zero-dependency vanilla frontend for uploading files and chatting
- Configurable via environment variables (`.env`)

## Requirements

- Python 3.11+
- Access to an OpenAI API key
- Access to a Qdrant cluster (cloud or self-hosted)

## Setup

1. Clone this repo and create a virtual environment
   ```bash
   python3 -m venv .venv && source .venv/bin/activate
   ```
2. Install dependencies
   ```bash
   pip install -r requirements.txt
   ```
3. Copy the example environment file and fill in your credentials
   ```bash
   cp .env.example .env
   ```
4. Start the FastAPI app
   ```bash
   uvicorn app.main:app --reload
   ```
5. Open `http://localhost:8000` in a browser

## Environment Variables

| Variable | Description |
| --- | --- |
| `OPENAI_API_KEY` | OpenAI secret used for both embeddings + chat |
| `OPENAI_MODEL` | Chat model (`gpt-4o-mini` by default) |
| `EMBEDDING_MODEL` | Embedding model (`text-embedding-3-small`) |
| `QDRANT_URL` | Qdrant endpoint (e.g. `https://xxxx.qdrant.tech`) |
| `QDRANT_API_KEY` | Qdrant API key (omit for local/no auth) |
| `QDRANT_COLLECTION` | Collection name for FASTSIGNS knowledge |
| `RAG_TOP_K` | Number of chunks pulled per answer |
| `CHUNK_SIZE` | Characters per stored chunk |
| `CHUNK_OVERLAP` | Overlap between successive chunks |
| `MAX_CONTEXT_CHARS` | Max context used to prime the LLM |

## API Overview

- `POST /api/ingest`
  - Body: `multipart/form-data` with `file`
  - Response: `{ "chunks_added": <int> }`
- `POST /api/chat`
  - Body: `{ "question": "..." }`
  - Response: `{ "answer": "...", "contexts": [{"content": "...", "source": "...", "score": 0.42}, ...] }`

## Notes

- Only two file types are handled in v1: PDF and UTF-8 text (including `.txt`, `.md`, `.html`). Extend `RagService.extract_text` for DOCX or other formats.
- The app lazily creates a Qdrant collection (1536-d vector size) if it does not already exist.
- For production, lock down CORS origins and consider auth/row-level isolation per franchise.
