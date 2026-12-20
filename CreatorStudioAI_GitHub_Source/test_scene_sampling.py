import json
import math

work = r"C:\CreatorStudioAI\projects\transcriptions\c9e4e8ca-565e-4d00-851c-a316f3168eb1"

with open(work + r"\scene_analysis.json", "r", encoding="utf-8") as f:
    data = json.load(f)

candidates = data["candidates"]
duration = 675.36254
limit = 30
minimum_gap = 2.0

# Divide the video into time intervals.
interval_size = duration / limit
selected = []

for slot in range(limit):
    start = slot * interval_size
    end = (slot + 1) * interval_size

    pool = [
        c for c in candidates
        if start <= c["timestamp_seconds"] < end
    ]

    pool.sort(key=lambda c: c["score"], reverse=True)

    for candidate in pool:
        timestamp = candidate["timestamp_seconds"]

        if all(
            abs(timestamp - chosen["timestamp_seconds"]) >= minimum_gap
            for chosen in selected
        ):
            selected.append(candidate)
            break

# Fill empty intervals using the strongest remaining candidates.
remaining = [
    c for c in candidates
    if c not in selected
]

remaining.sort(key=lambda c: c["score"], reverse=True)

for candidate in remaining:
    if len(selected) >= limit:
        break

    timestamp = candidate["timestamp_seconds"]

    if all(
        abs(timestamp - chosen["timestamp_seconds"]) >= minimum_gap
        for chosen in selected
    ):
        selected.append(candidate)

selected.sort(key=lambda c: c["timestamp_seconds"])

print("===== SAMPLING TEST =====")
print("Total candidates:", len(candidates))
print("Selected:", len(selected))
print("First selected:", selected[0]["timestamp_seconds"] if selected else None)
print("Last selected:", selected[-1]["timestamp_seconds"] if selected else None)
print("Minimum separation:", min(
    (selected[i]["timestamp_seconds"] - selected[i-1]["timestamp_seconds"]
     for i in range(1, len(selected))),
    default=0
))

print("\n===== SELECTED CANDIDATES =====")
for c in selected:
    print(
        "ID:", c["id"],
        "| Time:", c["timestamp_seconds"],
        "| Score:", c["score"]
    )
