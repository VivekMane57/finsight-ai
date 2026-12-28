from fastapi import APIRouter
import json

from backend.app.services.search_service import SearchService
from backend.app.services.llm_service import LLMService
from backend.app.services.bank_kpi import extract_bank_kpis

router = APIRouter()


@router.get("/financial-kpis")
def financial_kpis():

    queries = [
        "standalone net revenue for the year and growth",
        "standalone net profit and basic earnings per share",
        "standalone balance sheet total assets",
        "standalone cash flow from operating activities",
    ]
    sources, seen = [], set()
    for q in queries:
        for s in SearchService.search(query=q, top_k=3):
            if s["chunk"] not in seen:
                seen.add(s["chunk"])
                sources.append({**s, "source_id": len(sources) + 1})

    raw_kpis = LLMService.extract_kpis(
        sources=sources
    )

    try:
        kpis = json.loads(raw_kpis)
    except Exception:
        kpis = {
            "company": "Unknown",
            "fiscal_year": "Unknown",
            "currency": "Unknown",
            "revenue": None,
            "revenue_growth": None,
            "gross_profit": None,
            "operating_profit": None,
            "net_profit": None,
            "operating_margin": None,
            "net_margin": None,
            "eps_basic": None,
            "operating_cash_flow": None,
            "free_cash_flow": None,
            "total_assets": None,
            "total_liabilities": None,
            "raw_response": raw_kpis
        }

    return {
        "analysis_type": "auto_kpi_extraction",
        "kpis": kpis,
        "sources_used": len(sources),
        "sources": sources
    }


@router.get("/bank-kpis")
def bank_kpis():
    return {"analysis_type": "bank_kpi_extraction", "metrics": extract_bank_kpis()}