from backend.app.services.report_search import search_report
from backend.app.services.llm_service import LLMService


class InvestmentAgent:

    @staticmethod
    def analyze():

        sources = search_report("revenue growth market position investment outlook")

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