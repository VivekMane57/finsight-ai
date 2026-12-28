from fastapi import APIRouter, HTTPException, UploadFile, File
import hashlib
import json
import os
import pickle
import re
import shutil
import time

from backend.app.services import chunking, document_processor
from backend.app.services.document_processor import DocumentProcessor
from backend.app.services.chunking import ChunkingService
from backend.app.services.embedding_service import EmbeddingService
from backend.app.services.faiss_store import FaissStore
from backend.app.services.bm25_store import BM25Store

router = APIRouter()

UPLOAD_DIR = "uploads"
VECTORSTORE_DIR = "vectorstore"
LIBRARY_DIR = os.path.join(VECTORSTORE_DIR, "library")  # one saved index per PDF
INDEX_FILES = ["faiss_index.pkl", "chunks.pkl", "bm25_index.pkl"]

os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(LIBRARY_DIR, exist_ok=True)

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

    file_path = os.path.join(UPLOAD_DIR, filename)

    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    saved = os.path.join(LIBRARY_DIR, index_key(file_path))
    meta_path = os.path.join(saved, "meta.json")

    if os.path.exists(meta_path):
        # Already indexed: copy its index into place.
        for name in INDEX_FILES:
            shutil.copyfile(os.path.join(saved, name), os.path.join(VECTORSTORE_DIR, name))
        with open(meta_path, encoding="utf-8") as f:
            result = json.load(f)
        result["filename"] = filename
        print(f"Loaded saved index in {time.perf_counter() - started:.1f}s", flush=True)
        return result

    extracted_text = DocumentProcessor.extract_pdf_text(file_path)

    chunks = ChunkingService.create_chunks(extracted_text)

    if not chunks:
        raise HTTPException(422, "No text found. Scanned PDFs need OCR first.")

    embeddings = EmbeddingService.create_embeddings(chunks)

    faiss_index = FaissStore.build_index(embeddings)

    BM25Store.build_index(chunks)

    with open(os.path.join(VECTORSTORE_DIR, "faiss_index.pkl"), "wb") as f:
        pickle.dump(faiss_index, f)

    with open(os.path.join(VECTORSTORE_DIR, "chunks.pkl"), "wb") as f:
        pickle.dump(chunks, f)

    result = {
        "filename": filename,
        "characters": len(extracted_text),
        "chunks": len(chunks),
        "embedding_dimension": len(embeddings[0]),
        "faiss_status": "indexed",
        "bm25_status": "indexed",
        "status": "hybrid_indexed"
    }

    os.makedirs(saved, exist_ok=True)
    for name in INDEX_FILES:
        shutil.copyfile(os.path.join(VECTORSTORE_DIR, name), os.path.join(saved, name))
    # Written last, so a half-saved index is never used.
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(result, f)

    print(f"Indexed in {time.perf_counter() - started:.1f}s", flush=True)
    return result