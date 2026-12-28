import json

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from backend.app.services.search_service import SearchService
from backend.app.services.llm_service import LLMService

router = APIRouter()


class QueryRequest(BaseModel):
    query: str


@router.post("/query")
def query_documents(data: QueryRequest):

    sources = SearchService.search(data.query, top_k=8)

    answer = LLMService.generate_answer(
        query=data.query,
        sources=sources
    )

    return {
        "query": data.query,
        "answer": answer,
        "retrieval_method": "hybrid_faiss_bm25_with_citations",
        "sources_used": len(sources),
        "sources": sources
    }

@router.post("/stream")
def stream_query(data: QueryRequest):
    """One JSON object per line: the sources first, then the answer in pieces."""
    sources = SearchService.search(data.query, top_k=8)

    def lines():
        yield json.dumps({"type": "sources", "sources": sources}) + "\n"
        try:
            for text in LLMService.stream_answer(query=data.query, sources=sources):
                yield json.dumps({"type": "text", "text": text}) + "\n"
            yield json.dumps({"type": "done"}) + "\n"
        except Exception as error:
            print(f"Streaming failed: {error}", flush=True)
            yield json.dumps({"type": "error"}) + "\n"

    return StreamingResponse(
        lines(),
        media_type="application/x-ndjson",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
