import json
import re
from pathlib import Path

BASE = Path(
    r"C:\CreatorStudioAI\projects\transcriptions\c9e4e8ca-565e-4d00-851c-a316f3168eb1\scene_evidence\filtered_review_30"
)

INPUT = BASE / "florence_detailed_80_results.json"
OUTPUT = BASE / "florence_caption_quality_report.json"

def inspect_caption(item):
    caption = (item.get("caption") or "").strip()
    flags = []

    words = re.findall(r"\b[\w']+\b", caption.lower())

    if not caption:
        flags.append("empty_caption")

    if len(caption) < 25:
        flags.append("very_short_review")

    if caption.lower() in {"unanswerable", "unavailable", "unknown"}:
        flags.append("unanswerable_response")

    if re.search(r"\b(\w+)\s+\1\b", caption.lower()):
        flags.append("repeated_adjacent_word")

    vague_terms = [
        "something", "some objects", "other objects",
        "many objects", "things"
    ]

    if any(term in caption.lower() for term in vague_terms):
        flags.append("vague_description")

    if len(words) >= 8:
        unique_ratio = len(set(words)) / len(words)
        if unique_ratio < 0.55:
            flags.append("high_word_repetition")

    if not item.get("ended_with_eos", False):
        flags.append("generation_did_not_end_with_eos")

    return {
        "filename": item.get("filename", "unknown"),
        "caption": caption,
        "word_count": len(words),
        "generation_seconds": item.get("generation_seconds"),
        "flags": flags,
        "review_status": "REVIEW" if flags else "NO_HEURISTIC_WARNING"
    }

def main():
    if not INPUT.exists():
        raise FileNotFoundError(f"Input file not found: {INPUT}")

    data = json.loads(INPUT.read_text(encoding="utf-8"))

    results = [
        inspect_caption(item)
        for item in data.get("results", [])
    ]

    flagged = sum(
        result["review_status"] == "REVIEW"
        for result in results
    )

    report = {
        "source_file": str(INPUT),
        "image_count": len(results),
        "flagged_for_review": flagged,
        "no_heuristic_warning": len(results) - flagged,
        "note": "Heuristic warnings do not establish visual inaccuracy.",
        "results": results
    }

    OUTPUT.write_text(
        json.dumps(report, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )

    print("===== CAPTION QUALITY CHECK =====")
    print(f"Images checked: {len(results)}")
    print(f"Flagged for review: {flagged}")
    print(f"No heuristic warning: {len(results) - flagged}")
    print(f"Report: {OUTPUT}")

    print("\n===== INDIVIDUAL RESULTS =====")
    for result in results:
        print(
            f"{result['review_status']:22} "
            f"{result['filename']} | "
            f"{', '.join(result['flags']) or 'No flags'}"
        )

if __name__ == "__main__":
    main()
