"""One saved search index per document. Each request says which one it wants."""
import os
import pickle
import re
from contextvars import ContextVar
from functools import lru_cache

from fastapi import Header, HTTPException

LIBRARY_DIR = os.path.join("vectorstore", "library")
DOCUMENT_ID = re.compile(r"[0-9a-f]{64}")

# Set per request, so two users never see each other's report.
current_document = ContextVar("current_document", default="")


def folder(document_id: str) -> str:
    return os.path.join(LIBRARY_DIR, document_id)


def exists(document_id: str) -> bool:
    # meta.json is part of a finished index only.
    return os.path.exists(os.path.join(folder(document_id), "meta.json"))


# Must stay "async": a value set in a plain "def" dependency does not reach the endpoint.
async def require_document(x_document_id: str = Header("")):
    if not x_document_id:
        raise HTTPException(400, "Pehle Documents page par report upload karo.")
    # The pattern check also keeps paths such as "../" out of the folder name.
    if not DOCUMENT_ID.fullmatch(x_document_id) or not exists(x_document_id):
        raise HTTPException(404, "Ye report server par nahi mili. Dobara upload karo.")
    current_document.set(x_document_id)


@lru_cache(maxsize=4)  # recently used reports stay in memory
def _load(document_id: str):
    loaded = []
    for name in ("faiss_index.pkl", "chunks.pkl", "bm25_index.pkl"):
        with open(os.path.join(folder(document_id), name), "rb") as f:
            loaded.append(pickle.load(f))
    return tuple(loaded)


def load_index():
    """(faiss index, chunks, bm25) of the document chosen for this request."""
    document_id = current_document.get()
    if not document_id:
        raise RuntimeError("No document chosen for this search.")
    return _load(document_id)
