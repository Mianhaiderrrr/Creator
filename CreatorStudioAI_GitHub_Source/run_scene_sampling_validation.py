import os
import json
import main

video = r"C:\CreatorStudioAI\media\bc8ec955-b678-43f5-afe2-639239ad2d0e.mp4"
work = r"C:\CreatorStudioAI\projects\scene_sampling_validation"

os.makedirs(work, exist_ok=False)

print("Running patched scene detector...")
print("Source:", video)
print("Output:", work)

result = main.analyze_scene_boundaries(
    video,
    work,
    threshold=10.0,
    max_candidates=30,
)

path = os.path.join(work, "scene_analysis.json")

with open(path, "r", encoding="utf-8") as f:
    data = json.load(f)

candidates = data.get("candidates", [])
selected = [
    c for c in candidates
    if c.get("selection_status") == "selected_for_evidence"
]

extracted = [
    c for c in selected
    if c.get("frame_evidence", {}).get("status") == "extracted"
]

print("\n===== ACTUAL FUNCTION RESULTS =====")
print("Status:", result.get("status"))
print("Total candidates:", len(candidates))
print("Selected:", len(selected))
print("Successfully extracted:", len(extracted))
print("Sampling metadata:", data.get("evidence_sampling"))

print("\n===== SELECTED FRAME EVIDENCE =====")
for c in selected:
    frames = c.get("frame_evidence", {}).get("frames", [])
    good = sum(
        1 for frame in frames
        if frame.get("status") in ("extracted", "extracted_retry")
    )
    print(
        "ID:", c["id"],
        "| Time:", c["timestamp_seconds"],
        "| Frames:", good,
        "| Status:", c.get("frame_evidence", {}).get("status")
    )

print("\nOutput saved:", path)
