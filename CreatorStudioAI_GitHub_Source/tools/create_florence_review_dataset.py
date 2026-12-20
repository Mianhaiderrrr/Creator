from pathlib import Path
import csv
import json

folder = Path(r"C:\CreatorStudioAI\tools\florence_preprocessing_comparison")
source = folder / "florence_inference_comparison_60.json"
output = folder / "florence_human_review.csv"

data = json.loads(source.read_text(encoding="utf-8"))

grouped = {}

for item in data:
    if item.get("status") != "success":
        continue

    key = (item["candidate"], item["frame_position"])
    grouped.setdefault(key, {})[item["method"]] = item

methods = ["stretched", "preserved", "neutral"]

fields = [
    "candidate",
    "frame_position",
    "ground_truth",
    "stretched_caption",
    "preserved_caption",
    "neutral_caption",
    "stretched_seconds",
    "preserved_seconds",
    "neutral_seconds",
    "stretched_eos",
    "preserved_eos",
    "neutral_eos",
    "stretched_accuracy_1_to_5",
    "preserved_accuracy_1_to_5",
    "neutral_accuracy_1_to_5",
    "hallucination_notes",
    "review_notes"
]

rows = []

for (candidate, position), items in sorted(grouped.items()):
    row = {
        "candidate": candidate,
        "frame_position": position,
        "ground_truth": "",
        "hallucination_notes": "",
        "review_notes": ""
    }

    for method in methods:
        item = items.get(method, {})
        row[f"{method}_caption"] = item.get("caption", "")
        row[f"{method}_seconds"] = item.get("seconds", "")
        row[f"{method}_eos"] = item.get("eos_reached", "")
        row[f"{method}_accuracy_1_to_5"] = ""

    rows.append(row)

with output.open("w", newline="", encoding="utf-8-sig") as f:
    writer = csv.DictWriter(f, fieldnames=fields)
    writer.writeheader()
    writer.writerows(rows)

print("===== REVIEW DATASET =====")
print("Original frames:", len(rows))
print("Expected frames: 20")
print("Methods per frame: 3")
print("Expected captions: 60")
print("Actual successful captions:", sum(
    len(items) for items in grouped.values()
))
print("CSV:", output)
