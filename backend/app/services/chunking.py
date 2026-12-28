import re
from collections import Counter

from langchain_text_splitters import RecursiveCharacterTextSplitter

# Nothing here names a particular company. Company names are read from the PDF.

# Matches unit notes such as "(` crore)", "in ` crore", "(` in '000)" or "₹ in million".
# Many PDFs extract the rupee sign as a backtick.
UNIT = re.compile(
    r"(?:(?:₹|`|\bRs\.?|\bINR\b)\s*(?:in\s+)?|\bin\s+(?:(?:₹|`|Rs\.?|INR)\s*)?|\bAmounts?\s+(?:are\s+)?in\s+)"
    r"['‘’]?\s*(000s?\b|thousands?\b|lakhs?\b|crores?\b|millions?\b|billions?\b)",
    re.IGNORECASE,
)

WORD = r"(?:[A-Z][A-Za-z&.'’-]*|\([A-Z][A-Za-z]*\))"
COMPANY = re.compile(
    rf"\b({WORD}(?:\s+(?:{WORD}|and|of|&)){{0,7}}?)\s+(?:Limited|Ltd\b\.?|LIMITED)(?![A-Za-z])"
    r"(?:\s*\(\s*[“\"'‘]?([A-Z]{2,8})[”\"'’]?\s*\))?"
)
LEADING = {
    "the", "a", "an", "of", "and", "in", "on", "at", "for", "with", "by", "to", "from", "as",
    "its", "our", "your", "their", "erstwhile", "m/s", "january", "february", "march", "april",
    "may", "june", "july", "august", "september", "october", "november", "december",
}
TRAILING = {"company", "insurance", "general", "services"}


def find_companies(text: str) -> tuple[str, dict[str, set[str]]]:
    """Return the reporting company and {other company: the ways it is written}."""
    counts, shown, short_forms = Counter(), {}, {}

    for match in COMPANY.finditer(text):
        words = match.group(1).split()
        while words and words[0].lower() in LEADING:
            words.pop(0)
        if not words:
            continue
        name = " ".join(words)
        key = name.lower()
        counts[key] += 1
        shown.setdefault(key, name)
        if match.group(2):
            short_forms.setdefault(key, set()).add(match.group(2))

    # "Directors Acme Limited" is the same company as the more frequent "Acme Limited".
    for key in sorted(counts, key=len, reverse=True):
        words = key.split()
        for i in range(1, len(words)):
            tail = " ".join(words[i:])
            if counts.get(tail, 0) > counts[key]:
                counts[tail] += counts.pop(key)
                short_forms.setdefault(tail, set()).update(short_forms.pop(key, set()))
                break

    if not counts:
        return "", {}

    # The company that the report is about is the one it names most often.
    main = counts.most_common(1)[0][0]
    others = {}
    for key, count in counts.items():
        if key == main or (count < 3 and key not in short_forms):
            continue
        words = shown[key].split()
        while len(words) > 2 and words[-1].lower() in TRAILING:
            words.pop()
        others[shown[key]] = {shown[key], " ".join(words)} | short_forms.get(key, set())

    return shown[main], others


def page_context(page: str, main: str = "", others: dict | None = None) -> str:
    """Facts about a whole page that a single chunk of it would lose."""
    lines = [line.strip() for line in page.splitlines()]
    # Short lines containing letters are likely headings or running headers.
    headings = [l for l in lines if 3 < len(l) <= 90 and re.search(r"[A-Za-z]{3}", l)]
    # Headers can be extracted first or last, so take both ends.
    picked = list(dict.fromkeys(headings[:3] + headings[-2:]))

    notes = []
    if main:
        notes.append(f"Reporting company: {main}")
    if picked:
        notes.append("Page headings: " + " | ".join(picked))

    units = list(dict.fromkeys(
        "thousands" if u.startswith(("000", "thousand")) else u.rstrip("s")
        for u in (m.group(1).lower() for m in UNIT.finditer(page))
    ))
    if units:
        notes.append("Units stated on this page: " + ", ".join(units))

    flat = " ".join(page.split())
    named = [
        name for name, forms in (others or {}).items()
        if any(re.search(rf"\b{re.escape(form)}\b", flat) for form in forms)
    ]
    if named:
        notes.append("Other companies named on this page: " + ", ".join(named[:8]))

    # Bank balance sheets often label their totals only as "Total", so search
    # cannot find them by "total assets" without this note.
    upper = page.upper()
    if "CAPITAL AND LIABILITIES" in upper and "ASSETS" in upper and "BALANCE SHEET" in upper:
        basis = "Consolidated" if "CONSOLIDATED BALANCE SHEET" in upper else "Standalone"
        notes.append(
            f"{basis} Balance Sheet. The 'Total' row is {basis.lower()} total assets "
            "and also total capital and liabilities."
        )

    return "\n".join(notes)


class ChunkingService:

    @staticmethod
    def create_chunks(text):

        splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=200
        )

        main, others = find_companies(text)

        chunks = []
        # Each chunk stays inside one page and carries that page number.
        # This is the PDF viewer's page number, not the one printed on the page.
        for number, page in enumerate(text.split("\f"), start=1):
            context = page_context(page, main, others)
            header = f"[PDF page {number}]\n{context}".rstrip()
            chunks.extend(f"{header}\n{chunk}" for chunk in splitter.split_text(page))

        return chunks