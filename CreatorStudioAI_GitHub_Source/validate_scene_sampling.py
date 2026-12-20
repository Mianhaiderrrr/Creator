import json
from pathlib import Path

path = Path(
    r"C:\CreatorStudioAI\projects\transcriptions\c9e4e8ca-565e-4d00-851c-a316f3168eb1\scene_analysis.json"
)

if not path.exists():
    raise SystemExit("STOP: Existing scene_analysis.json not found.")

data = json.loads(path.read_text(encoding="utf-8"))
candidates = data.get("candidates", [])

duration = max(
    (c["timestamp_seconds"] for c in candidates),
    default=0.0
)

limit = 30
minimum_gap = 2.0
selected = []
selected_ids = set()

if duration > 0:
    interval_size = duration / limit

    for slot in range(limit):
        start = slot * interval_size
        end = (slot + 1) * interval_size

        pool = [
            (i, c) for i, c in enumerate(candidates)
            if start <= c["timestamp_seconds"] < end
        ]

        pool.sort(key=lambda pair: pair[1]["score"], reverse=True)

        for index, candidate in pool:
            timestamp = candidate["timestamp_seconds"]

            if all(
                abs(timestamp - chosen["timestamp_seconds"]) >= minimum_gap
                for chosen in selected
            ):
                selected_ids.add(index)
                selected.append(candidate)
                break

    remaining = [
        (i, c) for i, c in enumerate(candidates)
        if i not in selected_ids
    ]

    remaining.sort(key=lambda pair: pair[1]["score"], reverse=True)

    for index, candidate in remaining:
        if len(selected_ids) >= limit:
            break

        timestamp = candidate["timestamp_seconds"]

        if all(
            abs(timestamp - chosen["timestamp_seconds"]) >= minimum_gap
            for chosen in selected
        ):
            selected_ids.add(index)
            selected.append(candidate)

selected.sort(key=lambda c: c["timestamp_seconds"])

print("===== EXISTING DATA =====")
print("Candidates:", len(candidates))
print("Duration:", round(duration, 2), "seconds")

print("\n===== SAMPLING TEST =====")
print("Selected:", len(selected))
print("Unselected:", len(candidates) - len(selected))

if len(selected) > 1:
    gaps = [
        selected[i]["timestamp_seconds"] -
        selected[i-1]["timestamp_seconds"]
        for i in range(1, len(selected))
    ]
    print("Minimum gap:", round(min(gaps), 3), "seconds")

print("\n===== SELECTED CANDIDATES =====")
for c in selected:
    print(
        "ID:", c["id"],
        "| Time:", round(c["timestamp_seconds"], 2),
        "| Score:", c["score"]
    )
