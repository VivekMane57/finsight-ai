import json
import urllib.request

URL = "http://127.0.0.1:8000/chat/query"

QUESTIONS = [
    "What is the Gross NPA ratio for FY25 and FY24?",
    "What is the Capital Adequacy Ratio for FY25?",
    "What is the standalone net revenue for FY25?",
    "What are the consolidated total assets at the end of FY25?",
]

with open("sources.txt", "w", encoding="utf-8") as out:
    for question in QUESTIONS:
        request = urllib.request.Request(
            URL,
            data=json.dumps({"query": question}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(request, timeout=300) as response:
            result = json.load(response)

        out.write(f"\n{'=' * 80}\nQ: {question}\nA: {result['answer']}\n")
        for source in result["sources"]:
            out.write(f"\n--- Source {source['source_id']} ---\n{source['chunk']}\n")
        print("done:", question)

print("Saved sources.txt")