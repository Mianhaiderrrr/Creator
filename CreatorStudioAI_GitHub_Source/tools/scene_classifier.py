import argparse
import json
import re
from pathlib import Path


RULES = [
    ("gaming", [
        r"\bvideo game\b", r"\bgameplay\b", r"\bin a game\b",
        r"\bvideo game footage\b", r"\bgaming\b"
    ]),
    ("editing_software", [
        r"\bblender\b", r"\bediting software\b",
        r"\bvideo editing\b", r"\banimation studio\b",
        r"\bediting timeline\b"
    ]),
    ("animation", [
        r"\bcartoon\b", r"\banimated\b", r"\banimation\b"
    ]),
    ("tutorial", [
        r"\btutorial\b", r"\bstep by step\b",
        r"\bhow to\b", r"\binstructional\b"
    ]),
    ("talking_head", [
        r"\btalking to the camera\b",
        r"\bspeaking to the camera\b",
        r"\bpresenter\b"
    ]),
    ("indoor", [
        r"\bin a room\b", r"\bliving room\b",
        r"\bbedroom\b", r"\bindoor\b",
        r"\binside a house\b", r"\boffice\b",
        r"\binside a living room\b"
    ]),
    ("outdoor", [
        r"\boutdoor\b", r"\bstreet\b",
        r"\boutside\b", r"\bgarden\b",
        r"\blandscape\b"
    ]),
    ("person_scene", [
        r"\bman\b", r"\bwoman\b", r"\bperson\b",
        r"\bpeople\b", r"\bfamily\b"
    ]),
    ("physical_action", [
        r"\bjumping\b", r"\bflying through the air\b",
        r"\brunning\b", r"\bwalking\b"
    ]),
    ("vehicle", [
        r"\bplane\b", r"\bairplane\b", r"\baircraft\b",
        r"\bcar\b", r"\btruck\b", r"\btrain\b",
        r"\bbus\b", r"\bboat\b"
    ]),
    ("furniture", [
        r"\bcouch\b", r"\bsofa\b", r"\bchair\b",
        r"\bbed\b", r"\btable\b", r"\bdesk\b"
    ]),
    ("object_scene", [
        r"\bwindow\b", r"\bvase\b", r"\bprice tag\b",
        r"\bsign\b", r"\bproduct\b"
    ]),
]


PRIORITY = [
    "gaming",
    "editing_software",
    "animation",
    "tutorial",
    "talking_head",
    "indoor",
    "outdoor",
    "person_scene",
    "physical_action",
    "vehicle",
    "furniture",
    "object_scene",
]


def classify_caption(caption):
    text = caption.lower()
    matches = {}

    for category, patterns in RULES:
        found = []
        for pattern in patterns:
            if re.search(pattern, text):
                found.append(pattern.replace(r"\b", "").replace("\\", ""))
        if found:
            matches[category] = found

    tags = list(matches.keys())

    primary = next(
        (category for category in PRIORITY if category in matches),
        "unknown"
    )

    if primary in ("gaming", "editing_software", "animation", "tutorial",
                   "talking_head"):
        confidence = "medium"
    elif primary in ("indoor", "outdoor", "person_scene"):
        confidence = "low"
    else:
        confidence = "low" if primary != "unknown" else "none"

    evidence = [
        {"category": category, "matched_terms": terms}
        for category, terms in matches.items()
    ]

    return {
        "primary_category": primary,
        "scene_tags": tags,
        "classification_confidence": confidence,
        "classification_method": "caption_keyword_heuristic",
        "classification_basis": evidence,
        "review_status": "pending",
        "visually_verified": False,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--work-path", required=True)
    args = parser.parse_args()

    work_path = Path(args.work_path).resolve()
    input_file = work_path / "visual_analysis.json"
    output_file = work_path / "scene_classification.json"

    if not input_file.is_file():
        raise FileNotFoundError(f"Input file not found: {input_file}")

    source = json.loads(input_file.read_text(encoding="utf-8"))
    results = []

    for item in source.get("results", []):
        caption = item.get("caption", "")
        caption_status = item.get("caption_status", "missing")

        if caption_status == "generated" and caption.strip():
            classification = classify_caption(caption)
        else:
            classification = {
                "primary_category": "unknown",
                "scene_tags": [],
                "classification_confidence": "none",
                "classification_method": "caption_keyword_heuristic",
                "classification_basis": [],
                "review_status": "pending",
                "visually_verified": False,
            }

        results.append({
            "candidate_id": item.get("candidate_id"),
            "frame_label": item.get("frame_label"),
            "timestamp_seconds": item.get("timestamp_seconds"),
            "caption": caption,
            **classification,
        })

    output = {
        "status": "completed",
        "source": "visual_analysis.json",
        "classification_method": "caption_keyword_heuristic",
        "frame_count": len(results),
        "classified_frames": sum(
            1 for item in results
            if item["primary_category"] != "unknown"
        ),
        "results": results,
        "note": (
            "Heuristic labels based only on machine-generated captions. "
            "They are unverified suggestions, not automatic editing decisions."
        ),
    }

    temporary_file = output_file.with_suffix(".json.tmp")
    temporary_file.write_text(
        json.dumps(output, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )
    temporary_file.replace(output_file)

    print(json.dumps(output, indent=2, ensure_ascii=False))
    print(f"\nSaved: {output_file}")


if __name__ == "__main__":
    main()

