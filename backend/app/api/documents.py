from fastapi import APIRouter, HTTPException, UploadFile, File
import hashlib
import json
import os
import pickle
import re
import shutil
import tempfile
import time

from backend.app.services import chunking, document_processor, index_store
from backend.app.services.document_processor import DocumentProcessor
from backend.app.services.chunking import ChunkingService
from backend.app.services.embedding_service import EmbeddingService
from backend.app.services.faiss_store import FaissStore
from backend.app.services.bm25_store import BM25Store

router = APIRouter()

UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(index_store.LIBRARY_DIR, exist_ok=True)

MAX_BYTES = 100 * 1024 * 1024


def safe_pdf_name(filename: str) -> str:
    # Drop any folder part (Windows or Linux style), then unusual characters.
    name = (filename or "").replace("\\", "/").split("/")[-1]
    name = re.sub(r"[^A-Za-z0-9._ -]", "_", name).lstrip(". ")
    if not name.lower().endswith(".pdf"):
        raise HTTPException(400, "Only PDF files are allowed.")
    return name[-150:]


def index_key(file_path: str) -> str:
    """Changes when the PDF, the text processing code or the model changes."""
    digest = hashlib.sha256()
    for path in (file_path, document_processor.__file__, chunking.__file__):
        with open(path, "rb") as f:
            for block in iter(lambda: f.read(1024 * 1024), b""):
                digest.update(block)
    digest.update(os.getenv("AZURE_OPENAI_EMBEDDING_DEPLOYMENT", "").encode())
    return digest.hexdigest()


# A plain "def" runs in a worker thread, so a long upload does not freeze other requests.
@router.post("/upload")
def upload_document(file: UploadFile = File(...)):
    started = time.perf_counter()
    filename = safe_pdf_name(file.filename)

    if file.file.read(5) != b"%PDF-":
        raise HTTPException(400, "This file is not a valid PDF.")
    file.file.seek(0, os.SEEK_END)
    if file.file.tell() > MAX_BYTES:
        raise HTTPException(413, "PDF is larger than 100 MB.")
    file.file.seek(0)

    # Each upload works in its own folder, so two uploads cannot overwrite each other.
    with tempfile.TemporaryDirectory(dir=UPLOAD_DIR) as work:
        file_path = os.path.join(work, filename)
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        document_id = index_key(file_path)

        if index_store.exists(document_id):
            meta_path = os.path.join(index_store.folder(document_id), "meta.json")
            with open(meta_path, encoding="utf-8") as f:
                result = json.load(f)
            print(f"Loaded saved index in {time.perf_counter() - started:.1f}s", flush=True)
        else:
            result = build_index(file_path, document_id, work)
            print(f"Indexed in {time.perf_counter() - started:.1f}s", flush=True)

    return {**result, "filename": filename, "document_id": document_id}


def build_index(file_path: str, document_id: str, work: str) -> dict:
    extracted_text = DocumentProcessor.extract_pdf_text(file_path)

    chunks = ChunkingService.create_chunks(extracted_text)

    if not chunks:
        raise HTTPException(422, "No text found. Scanned PDFs need OCR first.")

    embeddings = EmbeddingService.create_embeddings(chunks)

    built = os.path.join(work, "index")
    os.makedirs(built)

    with open(os.path.join(built, "faiss_index.pkl"), "wb") as f:
        pickle.dump(FaissStore.build_index(embeddings), f)

    with open(os.path.join(built, "chunks.pkl"), "wb") as f:
        pickle.dump(chunks, f)

    BM25Store.build_index(chunks, os.path.join(built, "bm25_index.pkl"))

    result = {
        "characters": len(extracted_text),
        "chunks": len(chunks),
        "embedding_dimension": len(embeddings[0]),
        "faiss_status": "indexed",
        "bm25_status": "indexed",
        "status": "hybrid_indexed"
    }

    with open(os.path.join(built, "meta.json"), "w", encoding="utf-8") as f:
        json.dump(result, f)

    # The folder appears in the library only when it is complete.
    target = index_store.folder(document_id)
    if not index_store.exists(document_id):
        shutil.rmtree(target, ignore_errors=True)
        try:
            os.replace(built, target)
        except OSError:
            if not index_store.exists(document_id):  # else another upload saved it first
                raise

    return result
