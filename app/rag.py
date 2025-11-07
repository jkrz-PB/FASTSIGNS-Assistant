from __future__ import annotations

import io
import uuid
from typing import List, Sequence

from openai import OpenAI
from PyPDF2 import PdfReader
from qdrant_client import QdrantClient
from qdrant_client.http.exceptions import UnexpectedResponse
from qdrant_client.models import Distance, PointStruct, VectorParams

from .config import get_settings

settings = get_settings()

EMBED_DIMENSION = 1536  # text-embedding-3-small


class RagService:
    def __init__(self) -> None:
        if not settings.openai_api_key:
            raise RuntimeError("OPENAI_API_KEY is not configured")
        self.openai = OpenAI(api_key=settings.openai_api_key)
        self.qdrant = QdrantClient(url=settings.qdrant_url, api_key=settings.qdrant_api_key or None)
        self._ensure_collection()

    def _ensure_collection(self) -> None:
        try:
            exists = self.qdrant.collection_exists(collection_name=settings.collection_name)
        except UnexpectedResponse:
            exists = False
        if not exists:
            self.qdrant.create_collection(
                collection_name=settings.collection_name,
                vectors_config=VectorParams(size=EMBED_DIMENSION, distance=Distance.COSINE),
            )

    def chunk_text(self, text: str) -> List[str]:
        cleaned = " ".join(text.split())
        if not cleaned:
            return []
        chunks: List[str] = []
        step = max(1, settings.chunk_size - settings.chunk_overlap)
        for start in range(0, len(cleaned), step):
            end = min(start + settings.chunk_size, len(cleaned))
            chunks.append(cleaned[start:end])
        return chunks

    def _embed(self, texts: Sequence[str]) -> List[List[float]]:
        response = self.openai.embeddings.create(model=settings.embedding_model, input=list(texts))
        return [item.embedding for item in response.data]

    def ingest(self, *, text: str, source: str) -> int:
        chunks = self.chunk_text(text)
        if not chunks:
            return 0
        vectors = self._embed(chunks)
        points = [
            PointStruct(
                id=str(uuid.uuid4()),
                vector=vector,
                payload={
                    "content": chunk,
                    "source": source,
                    "chunk_index": idx,
                },
            )
            for idx, (chunk, vector) in enumerate(zip(chunks, vectors))
        ]
        self.qdrant.upsert(collection_name=settings.collection_name, points=points)
        return len(points)

    def query(self, question: str):
        embedding = self._embed([question])[0]
        results = self.qdrant.search(
            collection_name=settings.collection_name,
            query_vector=embedding,
            limit=settings.top_k,
            with_payload=True,
        )
        contexts = []
        for res in results:
            payload = res.payload or {}
            contexts.append(
                {
                    "content": payload.get("content", ""),
                    "source": payload.get("source", "unknown"),
                    "score": res.score,
                }
            )
        return contexts

    def answer(self, question: str) -> dict:
        contexts = self.query(question)
        context_text = self._build_context_block(contexts)
        system_msg = (
            "You are the FASTSIGNS Expert Assistant. Answer with precise, actionable guidance for FASTSIGNS "
            "franchisees. Reference the provided knowledge base snippets. If information is missing, say so and "
            "suggest where to look."
        )
        user_prompt = f"Context:\n{context_text}\n\nQuestion: {question}\nAnswer in 2-4 paragraphs."
        response = self.openai.chat.completions.create(
            model=settings.openai_model,
            messages=[
                {"role": "system", "content": system_msg},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.2,
        )
        answer = response.choices[0].message.content or ""
        return {"answer": answer, "contexts": contexts}

    def extract_text(self, file_bytes: bytes, filename: str) -> str:
        lowered = filename.lower()
        if lowered.endswith(".pdf"):
            return self._extract_pdf(file_bytes)
        try:
            return file_bytes.decode("utf-8")
        except UnicodeDecodeError:
            return file_bytes.decode("latin-1", errors="ignore")

    def _extract_pdf(self, file_bytes: bytes) -> str:
        buffer = io.BytesIO(file_bytes)
        reader = PdfReader(buffer)
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n".join(pages)

    def _build_context_block(self, contexts: List[dict]) -> str:
        if not contexts:
            return "No supporting FASTSIGNS knowledge snippets were found."
        snippets: List[str] = []
        total_chars = 0
        for idx, ctx in enumerate(contexts, start=1):
            snippet = f"Snippet {idx} (source: {ctx['source']}):\n{ctx['content']}"
            total_chars += len(snippet)
            if total_chars > settings.max_context_chars:
                break
            snippets.append(snippet)
        return "\n\n".join(snippets)


_rag_service: RagService | None = None


def get_rag_service() -> RagService:
    global _rag_service
    if _rag_service is None:
        _rag_service = RagService()
    return _rag_service
