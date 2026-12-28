import pickle
import numpy as np
from langsmith import traceable

from backend.app.services.embedding_service import EmbeddingService
from backend.app.services.bm25_store import BM25Store
from backend.app.services.reranker_service import RerankerService

# Traced separately, so LangSmith shows where the search time goes.
embed_query = traceable(name="Query Embedding")(EmbeddingService.create_query_embedding)
rerank = traceable(name="Rerank")(RerankerService.rerank)


def fuse(*rankings):
    """Reciprocal rank fusion: favours chunks that several rankings place high."""
    scores = {}
    for ranking in rankings:
        for rank, chunk in enumerate(ranking, start=1):
            scores[chunk] = scores.get(chunk, 0) + 1 / (60 + rank)
    return sorted(scores, key=scores.get, reverse=True)


class SearchService:

    @staticmethod
    @traceable(name="FinSight Search")
    def search(query, top_k=5):
        """Return the reranker's top_k chunks, plus top_k // 2 more that FAISS and
        BM25 rank highly. The reranker tends to push down number-heavy tables."""

        with open("vectorstore/faiss_index.pkl", "rb") as f:
            index = pickle.load(f)

        with open("vectorstore/chunks.pkl", "rb") as f:
            chunks = pickle.load(f)

        query_embedding = np.array(embed_query(query)).astype("float32")

        candidate_k = max(top_k * 4, 20)

        distances, indices = index.search(query_embedding, candidate_k)

        faiss_results = [chunks[i] for i in indices[0] if i != -1 and i < len(chunks)]
        bm25_results = BM25Store.search(query, candidate_k)

        candidates = [
            {"source_id": i, "chunk": chunk}
            for i, chunk in enumerate(dict.fromkeys(faiss_results + bm25_results), start=1)
        ]

        # Score every candidate once, then pick from the two rankings.
        reranked = rerank(
            query=query,
            documents=candidates,
            top_k=len(candidates)
        )

        selected = reranked[:top_k]
        chosen = {source["chunk"] for source in selected}
        by_chunk = {source["chunk"]: source for source in reranked}

        extra = [c for c in fuse(faiss_results, bm25_results) if c not in chosen and c in by_chunk]
        selected += [by_chunk[c] for c in extra[:top_k // 2]]

        return [
            {
                "source_id": i,
                "chunk": source["chunk"],
                "rerank_score": source.get("rerank_score")
            }
            for i, source in enumerate(selected, start=1)
        ]