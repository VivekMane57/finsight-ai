from backend.app.services.search_service import SearchService
from backend.app.services.llm_service import LLMService


class InvestmentAgent:

    @staticmethod
    def analyze():

        sources = SearchService.search(
            """
            revenue growth profitability operating margin
            net margin cash flow risks market position
            investment outlook
            """,
            top_k=10
        )

        prompt = """
Act as a Senior Equity Research Analyst.

Generate:

1. Bull Case
2. Bear Case
3. Growth Drivers
4. Risks
5. Valuation Perspective

Do not assign any numeric score or a BUY, HOLD or SELL recommendation.
Use only provided evidence.
"""

        report = LLMService.generate_custom_analysis(
            prompt,
            sources
        )

        return {
            "investment_report": report,
            "sources_used": len(sources),
            "sources": sources
        }