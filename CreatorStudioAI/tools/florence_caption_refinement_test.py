import json
import re
from pathlib import Path

SOURCE = Path(
    r"C:\CreatorStudioAI\projects\transcriptions\c9e4e8ca-565e-4d00-851c-a316f3168eb1\scene_evidence\filtered_review_30\florence_caption_quality_report.json"
)

OUTPUT = SOURCE.parent / "florence_caption_refinement_test_v2.json"

TARGETS = {
    "candidate_06_after.jpg",
    "candidate_10_after.jpg"
}

def normalize(text):
    return re.sub(r"[^a-z0-9 ]", "", text.lower()).strip()

def refine_caption(text):
    text = re.sub(
        r"\bIn this image\s+(?:I|we)\s+can see\s+",
        "",
        text,
        flags=re.I
    )
    text = re.sub(r"\bI can see\s+", "", text, flags=re.I)
    text = re.sub(r"\bThere are many\s+", "Several ", text, flags=re.I)
    text = re.sub(r"\bthe white color table\b", "a white table", text, flags=re.I)
    text = re.sub(r"\bdifferent color dresses\b", "different-coloured clothing", text, flags=re.I)

    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    cleaned = []
    seen = set()

    for sentence in sentences:
        sentence = sentence.strip()
        key = normalize(sentence)

        if not sentence or key in seen:
            continue

        seen.add(key)
        cleaned.append(sentence)

    result = " ".join(cleaned)
    result = re.sub(r"\s+", " ", result).strip()

    if result:
        result = result[0].upper() + result[1:]
        if result[-1] not in ".!?":
            result += "."

    return result

with SOURCE.open("r", encoding="utf-8") as f:
    report = json.load(f)

results = []

for item in report["results"]:
    if item["filename"] not in TARGETS:
        continue

    original = item["caption"]
    refined = refine_caption(original)

    results.append({
        "filename": item["filename"],
        "original_caption": original,
        "refined_caption": refined,
        "original_preserved": True,
        "method": "rule_based_cleanup_v2",
        "visual_accuracy_verified": False,
        "requires_human_review": True
    })

OUTPUT.write_text(
    json.dumps({"results": results}, indent=2, ensure_ascii=False),
    encoding="utf-8"
)

print("===== REFINEMENT TEST V2 =====")
print("Captions processed:", len(results))
print("Output:", OUTPUT)

for item in results:
    print("\nIMAGE:", item["filename"])
    print("ORIGINAL:", item["original_caption"])
    print("REFINED:", item["refined_caption"])
