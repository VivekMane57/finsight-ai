from fastapi import APIRouter

from backend.app.services.report_search import search_report
from backend.app.services.llm_service import LLMService

router = APIRouter()


@router.post("/financial-summary")
def financial_summary():

    sources = search_report()

    summary = LLMService.generate_financial_summary(
        sources=sources
    )

    return {
        "analysis_type": "financial_summary",
        "summary": summary,
        "sources_used": len(sources),
        "sources": sources
    }


@router.post("/credit-risk")
def credit_risk_analysis():

    sources = search_report()

    credit_report = LLMService.generate_credit_risk_analysis(
        sources=sources
    )

    return {
        "analysis_type": "credit_risk",
        "credit_report": credit_report,
        "sources_used": len(sources),
        "sources": sources
    }