"""Ask every question in questions.csv and score the answers. Backend must be running."""
import csv
import json
import re
import urllib.request

URL = "http://127.0.0.1:8000/chat/query"
TOLERANCE = 0.003  # 0.3%, so 19.55 passes for 19.6


def numbers(text):
    text = re.sub(r"\[(?:Source|PDF page)[^\]]*\]", " ", text)  # citation numbers are not answers
    return [float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)]


def contains(text, expected):
    found = numbers(text)
    def matches(value, e):
        # Large amounts are in crore; the statements print them in thousands (x 10,000).
        targets = [e, e * 10_000] if e >= 100_000 else [e]
        return any(abs(value - t) <= abs(t) * TOLERANCE for t in targets)

    return all(any(matches(f, e) for f in found) for e in expected)


def ask(question):
    request = urllib.request.Request(
        URL, json.dumps({"query": question}).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=300) as response:
        return json.load(response)


rows = []
with open("questions.csv", encoding="utf-8-sig") as f:
    for q in csv.DictReader(f):
        text = (q["expected"] or "").strip()
        if not text:
            print(f"{q['id']:5} skipped (expected is empty)")
            continue
        unanswerable = text == "NOT_FOUND"
        expected = [] if unanswerable else [float(x.replace(",", "")) for x in text.split(";")]
        try:
            reply = ask(q["question"])
            answer = reply["answer"]
            retrieved = contains(" ".join(s["chunk"] for s in reply["sources"]), expected)
            if unanswerable:
                retrieved = None  # nothing to retrieve
                correct = "could not find" in answer.lower()
            else:
                correct = contains(answer, expected)
        except Exception as error:
            answer, retrieved, correct = f"ERROR: {error}", False, False
        rows.append({**q, "retrieved": retrieved, "correct": correct, "answer": answer})
        print(f"{q['id']:5} retrieval={'-   ' if retrieved is None else 'hit ' if retrieved else 'MISS'} answer={'PASS' if correct else 'FAIL'}")

with open("results.csv", "w", newline="", encoding="utf-8-sig") as f:
    writer = csv.DictWriter(f, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)

total = len(rows)
answerable = [r for r in rows if r["retrieved"] is not None]
print(f"\nRetrieval hit: {sum(r['retrieved'] for r in answerable)}/{len(answerable)}")
print(f"Correct answers: {sum(r['correct'] for r in rows)}/{total}")
print("Details saved in results.csv")