from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .config import get_settings
from .rag import get_rag_service

app = FastAPI(title="FASTSIGNS Expert Assistant", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

settings = get_settings()


@app.on_event("startup")
async def startup_event() -> None:
    # Instantiate service once to surface misconfiguration early.
    get_rag_service()


@app.get("/api/health")
def healthcheck() -> dict:
    return {"status": "ok"}


@app.post("/api/ingest")
async def ingest_document(file: UploadFile = File(...)) -> dict:
    rag = get_rag_service()
    file_bytes = await file.read()
    if not file_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    text = rag.extract_text(file_bytes, file.filename or "uploaded_file")
    if not text.strip():
        raise HTTPException(status_code=400, detail="Unable to extract text from the uploaded file.")
    chunks_added = rag.ingest(text=text, source=file.filename or "uploaded_file")
    return {"chunks_added": chunks_added}


@app.post("/api/chat")
async def chat(payload: dict) -> dict:
    question = (payload.get("question") or "").strip()
    if not question:
        raise HTTPException(status_code=400, detail="Question is required.")
    rag = get_rag_service()
    result = rag.answer(question)
    return result


app.mount("/", StaticFiles(directory="frontend", html=True), name="frontend")
