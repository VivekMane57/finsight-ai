"""Retrieval for long reports: one search per topic, so no section is left out."""
from backend.app.services.search_service import SearchService

TOPICS = [
    "financial highlights turnover EBITDA margin profit after tax earnings per share",
    "statement of profit and loss revenue from operations total income profit for the year",
    "balance sheet total assets total equity total liabilities borrowings",
    "statement of cash flows net cash from operating investing financing activities",
    "key financial ratios current ratio debt equity return on equity",
    "key business risks credit risk liquidity risk market risk",
]


def search_report(question: str = "", per_topic: int = 3) -> list[dict]:
    queries = ([question] if question else []) + TOPICS
    found = {}
    for query in queries:
        for source in SearchService.search(query=query, top_k=per_topic):
            found.setdefault(source["chunk"], source)
    return [{**source, "source_id": i} for i, source in enumerate(found.values(), start=1)]
