import pickle
import numpy as np
from rank_bm25 import BM25Okapi

from backend.app.services.index_store import load_index


class BM25Store:

    @staticmethod
    def build_index(chunks, path):
        bm25 = BM25Okapi([chunk.lower().split() for chunk in chunks])

        with open(path, "wb") as f:
            pickle.dump(bm25, f)

        return bm25

    @staticmethod
    def search(query, top_k=5):
        _, chunks, bm25 = load_index()
        scores = bm25.get_scores(query.lower().split())
        top_indices = np.argsort(scores)[::-1][:top_k]
        return [chunks[i] for i in top_indices]
