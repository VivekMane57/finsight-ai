import os
from dotenv import load_dotenv
from openai import AzureOpenAI, OpenAI
from langsmith import traceable
from langsmith.wrappers import wrap_openai

load_dotenv()

# wrap_openai records tokens and latency of every call in LangSmith.
client = wrap_openai(AzureOpenAI(
    api_key=os.getenv("AZURE_OPENAI_API_KEY"),
    azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT"),
    api_version=os.getenv("AZURE_OPENAI_API_VERSION"),
))


def _chat(messages: list[dict], max_tokens: int, temperature: float, stream: bool = False, **extra):
    """Chat call that works for gpt-4o-mini and for GPT-5 / GPT-6 deployments."""
    model = os.getenv("AZURE_OPENAI_DEPLOYMENT", "")

    # Older models (gpt-4o-mini): same call as before.
    if not model.lower().startswith(("gpt-5", "gpt-6")):
        return client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            stream=stream,
            **extra,
        )

    # Newer models: Azure v1 endpoint, so no api_version is needed.
    v1_client = wrap_openai(OpenAI(
        api_key=os.getenv("AZURE_OPENAI_API_KEY"),
        base_url=os.getenv("AZURE_OPENAI_ENDPOINT", "").rstrip("/") + "/openai/v1/",
    ))
    effort = os.getenv("LLM_REASONING_EFFORT", "none")
    params = {"model": model, "messages": messages, "reasoning_effort": effort, "stream": stream, **extra}
    if stream:
        # Streamed answers report token counts only when asked.
        params["stream_options"] = {"include_usage": True}

    if effort == "none":
        params["temperature"] = temperature
        params["max_completion_tokens"] = max_tokens
    else:
        # Reasoning tokens count against this limit, so leave extra room.
        params["max_completion_tokens"] = max_tokens + 4000

    return v1_client.chat.completions.create(**params)


# Shared by the long reports, where flattened tables caused year and basis mix-ups.
TABLE_RULES = """
Rules for reading numbers:
- Tables are flattened text. The first figure under a row label usually belongs to the latest year and the second to the year before. Check this against the column headings.
- If you cannot tell which year or column a figure belongs to, leave it out.
- Say whether each figure is standalone or consolidated. Never mix the two in one comparison, and never assume a basis that the source does not state.
"""


class LLMService:

    @staticmethod
    def _build_context(sources: list[dict]) -> str:
        context = ""

        for source in sources:
            context += f"\n\n[Source {source['source_id']}]\n{source['chunk']}"

        return context

    @staticmethod
    def _answer_messages(query: str, sources: list[dict]) -> list[dict]:
        context = LLMService._build_context(sources)

        prompt = f"""
You are FinSight AI, a senior financial analyst copilot.

Answer the user question using ONLY the provided financial document context.

Rules:
- Use only the context. Do not use outside knowledge or guess.
- Cite sources like [Source 1] after important claims.
- Unless the question says consolidated or names a subsidiary, give the reporting company's own standalone figure. Never present a subsidiary's figure as the company's.
- The context is text extracted from a PDF, so tables may be flattened. Match each number to its row label and column year before using it.
- "X as against Y in the previous year" means X belongs to the year being discussed and Y to the year before it.
- Keep the unit stated in the source. Convert only when the unit is clear: 1 crore = 10 million = 100 lakh = 10,000 thousand.
- A growth sentence such as "increased by X%" answers a growth question.
- Before answering that something is missing, check every source for it, including tables and alternative names (for example, CAR and Capital Adequacy Ratio).
- If it is truly not present, or you cannot tell which number is correct, say: "I could not find this information in the uploaded document."
- Answer the question directly in one to three sentences.
- If a figure is not labelled standalone or consolidated, say the basis is not stated.
- Each source may start with its reporting company, page headings, units and other companies named. Use them to decide which company and unit a number belongs to.
- A table number is in the unit stated for its page. Do not call it crore if the page says thousands or million.

User Question:
{query}

Retrieved Financial Context:
{context}

Final Answer:
"""

        return [
            {
                "role": "system",
                "content": "You are FinSight AI, a financial intelligence copilot for analysts, bankers, auditors, and credit risk teams."
            },
            {
                "role": "user",
                "content": prompt
            }
        ]

    @staticmethod
    @traceable(name="FinSight Generate Answer")
    def generate_answer(query: str, sources: list[dict]) -> str:
        response = _chat(
            messages=LLMService._answer_messages(query, sources),
            temperature=0,
            max_tokens=700,
        )
        return response.choices[0].message.content

    @staticmethod
    @traceable(name="FinSight Stream Answer")
    def stream_answer(query: str, sources: list[dict]):
        """Same prompt as generate_answer, but yields the text as it is written."""
        response = _chat(
            messages=LLMService._answer_messages(query, sources),
            temperature=0,
            max_tokens=700,
            stream=True,
        )
        for part in response:
            # Azure can send parts with no choices (content filter results).
            if part.choices and part.choices[0].delta.content:
                yield part.choices[0].delta.content

    @staticmethod
    @traceable(name="FinSight Financial Summary")
    def generate_financial_summary(sources: list[dict]) -> str:
        context = LLMService._build_context(sources)

        prompt = f"""
You are FinSight AI, a senior equity research analyst.

Create a professional financial analyst report using ONLY the provided context.

Important:
- Do not say information is unavailable unless the context truly has no related evidence.
- Use citations like [Source 1], [Source 2].
- If exact numbers are not available, summarize trends and evidence qualitatively.
- Do not hallucinate numbers.
{TABLE_RULES}
Report Format:

1. Executive Summary
2. Revenue Overview
3. Profitability Analysis
4. Balance Sheet Highlights
5. Cash Flow Analysis
6. Key Business Risks
7. Investment / Credit Takeaways

Retrieved Financial Context:
{context}

Final Financial Analyst Report:
"""

        response = _chat(
            messages=[
                {
                    "role": "system",
                    "content": "You are a senior financial analyst generating source-grounded financial reports."
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            temperature=0.2,
            max_tokens=1200,
        )

        return response.choices[0].message.content

    @staticmethod
    @traceable(name="FinSight Credit Risk Analysis")
    def generate_credit_risk_analysis(sources: list[dict]) -> str:
        context = LLMService._build_context(sources)

        prompt = f"""
You are a Senior Credit Risk Analyst working at a global bank.

Analyze the company's credit risk using ONLY the provided financial document context.

Return a structured credit risk report.

Include:

1. Risk Level: Low, Moderate, or High
2. Revenue Assessment
3. Profitability Assessment
4. Liquidity Assessment
5. Cash Flow Assessment
6. Key Strengths
7. Key Weaknesses
8. Points a credit officer should verify

Rules:
- Do not hallucinate.
- Use citations like [Source 1], [Source 2].
- If exact data is unavailable, give qualitative assessment from available evidence.
- Be professional and bank/lending focused.
- Do not assign any numeric score or lending decision.
{TABLE_RULES}
Financial Context:
{context}

Final Credit Risk Report:
"""

        response = _chat(
            messages=[
                {
                    "role": "system",
                    "content": "You are a senior credit risk analyst for banks and NBFC lending teams."
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            temperature=0.2,
            max_tokens=1200,
        )

        return response.choices[0].message.content

    @staticmethod
    @traceable(name="FinSight Custom Analysis")
    def generate_custom_analysis(prompt: str, sources: list[dict]) -> str:
        context = LLMService._build_context(sources)

        final_prompt = f"""
{prompt}

Rules:
- Use ONLY the provided financial context.
- Do not hallucinate.
- Use citations like [Source 1], [Source 2].
- If exact valuation data is unavailable, say that valuation is qualitative.
- Do not provide personal financial advice.
{TABLE_RULES}
Financial Context:
{context}

Final Report:
"""

        response = _chat(
            messages=[
                {
                    "role": "system",
                    "content": "You are a senior equity research analyst and investment analyst."
                },
                {
                    "role": "user",
                    "content": final_prompt
                }
            ],
            temperature=0.2,
            max_tokens=1200,
        )

        return response.choices[0].message.content

    @staticmethod
    @traceable(name="FinSight KPI Extraction")
    def extract_kpis(sources: list[dict]) -> str:
        context = LLMService._build_context(sources)

        prompt = f"""
You are a financial KPI extraction engine.

Extract financial KPIs from the provided annual report context.

Return ONLY valid JSON. Do not include markdown. Do not include explanations.

JSON fields:
{{
  "company": null,
  "fiscal_year": null,
  "currency": null,
  "revenue": null,
  "revenue_growth": null,
  "gross_profit": null,
  "operating_profit": null,
  "net_profit": null,
  "operating_margin": null,
  "net_margin": null,
  "eps_basic": null,
  "operating_cash_flow": null,
  "free_cash_flow": null,
  "total_assets": null,
  "total_liabilities": null
}}

Rules:
- Use null if a value is not available.
- Do not hallucinate.
- Numbers must be numeric, not strings.
- Report only the bank's own standalone figures. Never use subsidiary or consolidated figures. If unsure, use null.
- Currency should be like "USD Millions".
- Percentages should be numeric only, e.g. 21.1.

Financial Context:
{context}

Valid JSON:
"""

        response = _chat(
            messages=[
                {
                    "role": "system",
                    "content": "You extract financial KPIs as strict valid JSON."
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            temperature=0,
            max_tokens=900,
        )

        return response.choices[0].message.content