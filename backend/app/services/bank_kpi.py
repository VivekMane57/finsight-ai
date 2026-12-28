import json
import os
import pickle
import re

from pydantic import BaseModel, ValidationError

from backend.app.services.search_service import SearchService
from backend.app.services.llm_service import client

# key: (label, search query, is_ratio)
METRICS = {
    "nim": ("Net Interest Margin %", "standalone net interest margin", True),
    "gnpa": ("Gross NPA %", "standalone gross non-performing assets to gross advances ratio", True),
    "nnpa": ("Net NPA %", "standalone net non-performing assets to net advances ratio", True),
    "car": ("Capital Adequacy Ratio %", "standalone capital adequacy ratio Basel III total", True),
    "casa": ("CASA Ratio %", "standalone CASA ratio current and savings account deposits", True),
    "total_assets": ("Total Assets", "standalone balance sheet as at March 31 total assets", False),
    "deposits": ("Total Deposits", "standalone balance sheet as at March 31 deposits", False),
    "advances": ("Total Advances", "standalone balance sheet as at March 31 advances", False),
}

PL_QUERY = "standalone profit and loss account interest earned interest expended"
# Used only to work out Net Interest Income. Not shown as cards.
NII_PARTS = {
    "interest_earned": ("Interest earned (total, profit and loss account)", PL_QUERY, False),
    "interest_expended": ("Interest expended (total, profit and loss account)", PL_QUERY, False),
}


class Extracted(BaseModel):
    source_id: int
    current: str
    previous: str | None = None
    unit: str | None = None


def to_number(text):
    """'1,22,670.1' -> 122670.1, '(5.2)%' -> -5.2. None if it is not one number."""
    if not text:
        return None
    t = text.replace(",", "")
    # The model often adds "crore", "%" or a rupee sign around the figure.
    found = re.findall(r"-?\d+(?:\.\d+)?", t)
    if len(found) != 1:
        return None
    value = float(found[0])
    negative = re.search(r"\(\s*\d+(?:\.\d+)?\s*%?\s*\)", t)
    return -value if negative else value


def numbers_in(chunk):
    body = re.sub(r"^\[PDF page \d+\]\n", "", chunk)
    return {float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", body)}


def build_metric(key, raw, sources):
    """Validate the model's answer against the passage it cites."""
    label, _, is_ratio = {**METRICS, **NII_PARTS}[key]
    result = {"key": key, "label": label, "current": None, "previous": None,
              "change": None, "change_unit": "pp" if is_ratio else "%",
              "unit": None, "page": None, "source": None, "reason": None}
    try:
        item = Extracted.model_validate(raw)
    except ValidationError:
        result["reason"] = "model found no value in the retrieved passages"
        return result

    chunk = next((s["chunk"] for s in sources if s["source_id"] == item.source_id), None)
    if chunk is None:
        result["reason"] = f"model cited a missing source: {item.source_id}"
        return result

    # "NII as a percentage to working funds" is a different ratio from NIM.
    if key == "nim" and "working funds" in chunk.lower():
        result["reason"] = "cited passage is the working-funds ratio, not NIM"
        return result

    found = numbers_in(chunk)
    current, previous = to_number(item.current), to_number(item.previous)
    if current is None or abs(current) not in found:
        result["reason"] = f"'{item.current}' is not in the cited passage"
        return result
    if previous is not None and abs(previous) not in found:
        previous = None

    page = re.match(r"\[PDF page (\d+)\]", chunk)
    result.update(current=current, previous=previous, unit=item.unit,
                  page=int(page.group(1)) if page else None, source=chunk)
    if previous is not None:
        if is_ratio:
            result["change"] = round(current - previous, 2)
        elif previous != 0:
            result["change"] = round((current - previous) / abs(previous) * 100, 1)
    return result


def page_text(page):
    """All indexed text of one page. The unit is often in a heading above the chunk."""
    with open("vectorstore/chunks.pkl", "rb") as f:
        chunks = pickle.load(f)
    return "\n".join(c for c in chunks if c.startswith(f"[PDF page {page}]\n"))


def to_crore(metric, text):
    """Show rupee amounts in crore. Ratios are left as they are."""
    if metric["current"] is None or metric["change_unit"] == "pp":
        return metric
    if re.search(r"['\u2018\u2019]\s*000|in\s+thousands", text, re.I):
        # 1 crore = 10,000 thousands
        for field in ("current", "previous"):
            if metric[field] is not None:
                metric[field] = round(metric[field] / 10_000, 2)
        metric["unit"] = "INR crore"
    elif re.search(r"crore", text, re.I):
        metric["unit"] = "INR crore"
    else:
        metric["unit"] = "unit not detected"
    return metric


def ask_model(label, sources):
    context = "\n\n".join(f"[Source {s['source_id']}]\n{s['chunk']}" for s in sources)
    prompt = f"""From the context, find the bank's own standalone "{label}".
Never use subsidiary or consolidated figures.
Do not treat "as a percentage to working funds" as Net Interest Margin.
Return JSON: {{"source_id": int, "current": "the value for the latest year",
"previous": "the value for the year before, or null", "unit": "for example INR crore or %"}}
"current" and "previous" are the figures themselves, copied digit for digit.
Never return a date or a year such as "March 31, 2025" as a value.
Both values must come from the same source. If not clearly present, return {{}}.

{context}"""
    response = client.chat.completions.create(
        model=os.getenv("AZURE_OPENAI_DEPLOYMENT"),
        messages=[{"role": "user", "content": prompt}],
        temperature=0,
        max_tokens=200,
        response_format={"type": "json_object"},
    )
    return response.choices[0].message.content


def net_interest_income(earned, expended):
    """Interest earned minus interest expended, both read from the same page."""
    result = {**earned, "key": "nii", "label": "Net Interest Income",
              "current": None, "previous": None, "change": None, "page": None, "source": None}
    if earned["current"] is None or expended["current"] is None:
        missing = earned if earned["current"] is None else expended
        result["reason"] = f"{missing['label']}: {missing['reason']}"
        return result
    # Different pages may use different units (crore or thousands), so refuse.
    if earned["page"] is None or earned["page"] != expended["page"]:
        result["reason"] = "interest earned and expended came from different pages"
        return result

    result.update(current=round(earned["current"] - expended["current"], 2),
                  page=earned["page"], source=earned["source"], reason=None)
    if earned["previous"] is not None and expended["previous"] is not None:
        previous = round(earned["previous"] - expended["previous"], 2)
        result["previous"] = previous
        if previous != 0:
            result["change"] = round((result["current"] - previous) / abs(previous) * 100, 1)
    return result


def extract_one(key, spec):
    label, query, _ = spec
    sources = SearchService.search(query=query, top_k=8)
    try:
        raw = json.loads(ask_model(label, sources))
    except (json.JSONDecodeError, TypeError):
        raw = {}
    return build_metric(key, raw, sources)


def extract_bank_kpis():
    nii = net_interest_income(*(extract_one(k, v) for k, v in NII_PARTS.items()))
    metrics = [nii] + [extract_one(k, v) for k, v in METRICS.items()]
    return [to_crore(m, page_text(m["page"])) for m in metrics]