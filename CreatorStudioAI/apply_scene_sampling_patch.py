from pathlib import Path

path = Path(r"C:\CreatorStudioAI\main.py")
source = path.read_text(encoding="utf-8")

anchor = '''    video_duration = max(
        (item["timestamp_seconds"] for item in records),
        default=0.0,
    )

    candidates = []
'''

replacement = '''    video_duration = max(
        (item["timestamp_seconds"] for item in records),
        default=0.0,
    )

    # Select strong candidates across the full video.
    sampling_limit = max(0, int(max_candidates))
    minimum_sampling_gap = 2.0
    selected_indices = set()
    selected_candidates = []
    selection_reasons = {}

    if sampling_limit > 0 and video_duration > 0:
        interval_size = video_duration / sampling_limit

        for slot in range(sampling_limit):
            start = slot * interval_size
            end = (slot + 1) * interval_size

            pool = [
                (index, item)
                for index, item in enumerate(detected)
                if start <= item["timestamp_seconds"] < end
            ]

            pool.sort(
                key=lambda pair: pair[1]["score"],
                reverse=True,
            )

            for index, item in pool:
                timestamp = item["timestamp_seconds"]

                if all(
                    abs(timestamp - chosen["timestamp_seconds"])
                    >= minimum_sampling_gap
                    for chosen in selected_candidates
                ):
                    selected_indices.add(index)
                    selected_candidates.append(item)
                    selection_reasons[index] = (
                        "strongest_eligible_candidate_in_time_interval"
                    )
                    break

        # Fill any empty intervals with the strongest remaining candidates.
        remaining = [
            (index, item)
            for index, item in enumerate(detected)
            if index not in selected_indices
        ]

        remaining.sort(
            key=lambda pair: pair[1]["score"],
            reverse=True,
        )

        for index, item in remaining:
            if len(selected_indices) >= sampling_limit:
                break

            timestamp = item["timestamp_seconds"]

            if all(
                abs(timestamp - chosen["timestamp_seconds"])
                >= minimum_sampling_gap
                for chosen in selected_candidates
            ):
                selected_indices.add(index)
                selected_candidates.append(item)
                selection_reasons[index] = (
                    "highest_remaining_score_with_minimum_separation"
                )

    candidates = []
'''

if source.count(anchor) != 1:
    raise SystemExit("STOP: Could not uniquely locate sampling insertion point.")

source = source.replace(anchor, replacement, 1)

old_candidate_fields = '''            "visually_verified": False,
            "frame_evidence": {
'''

new_candidate_fields = '''            "visually_verified": False,
            "selection_status": (
                "selected_for_evidence"
                if index in selected_indices
                else "not_selected"
            ),
            "selection_reason": selection_reasons.get(
                index, "not_selected_by_time_distributed_sampling"
            ),
            "frame_evidence": {
'''

if source.count(old_candidate_fields) != 1:
    raise SystemExit("STOP: Could not uniquely locate candidate metadata.")

source = source.replace(old_candidate_fields, new_candidate_fields, 1)

if source.count("if index < max_candidates:") != 1:
    raise SystemExit("STOP: Could not uniquely locate extraction condition.")

source = source.replace(
    "if index < max_candidates:",
    "if index in selected_indices:",
    1,
)

old_limit_status = '''            candidate["frame_evidence"] = {
                "status": "not_attempted_limit",
                "frames": [],
            }
'''

new_limit_status = '''            candidate["frame_evidence"] = {
                "status": "not_attempted_sampling",
                "frames": [],
            }
'''

if source.count(old_limit_status) != 1:
    raise SystemExit("STOP: Could not uniquely locate unselected status.")

source = source.replace(old_limit_status, new_limit_status, 1)

old_result = '''        "candidate_count": len(candidates),
        "candidates": candidates,
        "visual_verification_performed": False,
'''

new_result = '''        "candidate_count": len(candidates),
        "candidates": candidates,
        "evidence_sampling": {
            "limit": sampling_limit,
            "selected_count": len(selected_indices),
            "minimum_separation_seconds": minimum_sampling_gap,
            "selected_candidate_ids": sorted(selected_indices),
        },
        "visual_verification_performed": False,
'''

if source.count(old_result) != 1:
    raise SystemExit("STOP: Could not uniquely locate result metadata.")

source = source.replace(old_result, new_result, 1)

path.write_text(source, encoding="utf-8")
print("PATCH APPLIED")
print("Selected candidate limit:", sampling_limit)
print("Selected candidate count:", len(selected_indices))
