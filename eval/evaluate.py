"""Ask every question in a CSV and score the answers. Backend must be running."""
import csv
import json
import re
import sys
import urllib.request
import uuid
from pathlib import Path

BASE = "http://127.0.0.1:8000"
URL = BASE + "/chat/query"
# Usage: python evaluate.py questions_x.csv path/to/report.pdf   -> results_x.csv
QUESTIONS = Path(sys.argv[1] if len(sys.argv) > 1 else "questions.csv")
NAME = QUESTIONS.name
RESULTS = QUESTIONS.with_name(
    NAME.replace("questions", "results") if "questions" in NAME else "results_" + NAME)
NOT_FOUND_PHRASES = ("could not find",)

MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December"
# Citations, financial years and dates contain digits that are not answers.
IGNORE = re.compile(
    r"\[(?:Source|PDF page)[^\]]*\]"
    r"|\bFY\s*['’]?\d{2,4}(?:\s*[-–]\s*\d{2,4})?"
    rf"|\b\d{{1,2}}(?:st|nd|rd|th)?\s+(?:{MONTHS}),?\s+\d{{4}}"
    rf"|\b(?:{MONTHS})\s+\d{{1,2}},?\s+\d{{4}}",
    re.IGNORECASE)


def numbers(text):
    """Return (value, decimal places) for every number in the text."""
    found = []
    for raw in re.findall(r"\d[\d,]*(?:\.\d+)?", IGNORE.sub(" ", text)):
        raw = raw.replace(",", "")
        found.append((float(raw), len(raw.partition(".")[2])))
    return found


def matches(value, decimals, expected):
    """Exact match, or the expected value correctly rounded to the precision shown."""
    if abs(value - expected) < 1e-9:
        return True
    # Small whole numbers must be exact: "20" is not an acceptable 19.55.
    if decimals or expected >= 1000:
        if abs(value - expected) <= 0.5 * 10 ** -decimals + 1e-9:
            return True
    # Large amounts are in crore; some statements print them in thousands (x 10,000).
    return expected >= 100_000 and abs(value - expected * 10_000) <= 5_000


def contains(text, expected):
    found = numbers(text)
    return all(any(matches(v, d, e) for v, d in found) for e in expected)


document_id = ""


def upload(pdf):
    """Index the PDF (instant if already saved) and return its document id."""
    boundary = uuid.uuid4().hex
    head = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; "
            f"filename=\"{pdf.name}\"\r\nContent-Type: application/pdf\r\n\r\n")
    body = head.encode() + pdf.read_bytes() + f"\r\n--{boundary}--\r\n".encode()
    request = urllib.request.Request(
        BASE + "/documents/upload", body,
        {"Content-Type": f"multipart/form-data; boundary={boundary}"})
    with urllib.request.urlopen(request, timeout=1800) as response:
        return json.load(response)["document_id"]


def ask(question):
    request = urllib.request.Request(
        URL, json.dumps({"query": question}).encode(), {"Content-Type": "application/json", "X-Document-Id": document_id})
    with urllib.request.urlopen(request, timeout=300) as response:
        return json.load(response)


def main():
    global document_id
    if len(sys.argv) < 3:
        sys.exit("Usage: python evaluate.py questions.csv path/to/report.pdf")
    print("Uploading the report...")
    document_id = upload(Path(sys.argv[2]))
    rows = []
    errors = 0
    with open(QUESTIONS, encoding="utf-8-sig") as f:
        for q in csv.DictReader(f):
            text = (q["expected"] or "").strip()
            if not text:
                print(f"{q['id']:5} skipped (expected is empty)")
                continue
            unanswerable = text.upper() == "NOT_FOUND"
            expected = [] if unanswerable else [float(x.replace(",", "")) for x in text.split(";")]
            retrieved = None if unanswerable else False  # None = nothing to retrieve
            try:
                reply = ask(q["question"])
                answer = reply["answer"]
                if unanswerable:
                    correct = any(p in answer.lower() for p in NOT_FOUND_PHRASES)
                else:
                    chunks = " ".join(s["chunk"] for s in reply["sources"])
                    retrieved = contains(chunks, expected)
                    correct = contains(answer, expected)
                status = "PASS" if correct else "FAIL"
            except Exception as error:
                answer, correct, status = f"ERROR: {error}", False, "ERROR"
                errors += 1
            rows.append({**q, "retrieved": retrieved, "correct": correct, "answer": answer})
            shown = "-" if retrieved is None else "hit" if retrieved else "MISS"
            print(f"{q['id']:5} retrieval={shown:4} answer={status}")
            if status == "ERROR":
                print(f"      {answer}")

    if not rows:
        sys.exit("No questions to score.")

    with open(RESULTS, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)

    answerable = [r for r in rows if r["retrieved"] is not None]
    print(f"\nRetrieval hit: {sum(r['retrieved'] for r in answerable)}/{len(answerable)}")
    print(f"Correct answers: {sum(r['correct'] for r in rows)}/{len(rows)}")
    if errors:
        print(f"WARNING: {errors} request(s) failed. This score is not valid; fix the error and rerun.")
    print(f"Details saved in {RESULTS}")


if __name__ == "__main__":
    main()