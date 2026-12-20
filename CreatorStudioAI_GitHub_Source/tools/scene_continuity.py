import argparse
import json
from pathlib import Path


def load_json(path):
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def confidence_for(samples, categories):
    usable = [
        item for item in samples
        if item.get("caption_status") == "generated"
        and item.get("caption", "").strip()
    ]

    if len(usable) < 2:
        return "insufficient_evidence"

    known = [
        item.get("primary_category", "unknown")
        for item in usable
    ]

    known = [value for value in known if value != "unknown"]

    if len(known) < 2:
        return "insufficient_evidence"

    if len(set(known)) != 1:
        return "low"

    return "medium"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--work-path", required=True)
    args = parser.parse_args()

    work = Path(args.work_path).resolve()

    scene_data = load_json(work / "scene_analysis.json")
    visual_data = load_json(work / "visual_analysis.json")
    class_data = load_json(work / "scene_classification.json")

    transcript_path = work / "transcript.json"
    transcript = load_json(transcript_path) if transcript_path.is_file() else {}

    duration = float(transcript.get("duration", 0) or 0)
    if duration <= 0:
        raise ValueError("A valid video duration is required.")

    candidates = sorted(
        scene_data.get("candidates", []),
        key=lambda item: float(item.get("timestamp_seconds", 0))
    )

    boundaries = []
    for candidate in candidates:
        timestamp = float(candidate.get("timestamp_seconds", -1))
        if 0 < timestamp < duration:
            boundaries.append({
                "timestamp_seconds": timestamp,
                "candidate_id": candidate.get("id"),
                "score": candidate.get("score"),
                "change_strength": candidate.get("change_strength"),
                "boundary_position": candidate.get("boundary_position"),
                "review_status": "pending",
            })

    visual_rows = visual_data.get("results", [])
    class_rows = class_data.get("results", [])

    class_lookup = {}
    for item in class_rows:
        key = (
            item.get("candidate_id"),
            item.get("frame_label"),
            item.get("timestamp_seconds"),
        )
        class_lookup[key] = item

    samples = []
    for item in visual_rows:
        key = (
            item.get("candidate_id"),
            item.get("frame_label"),
            item.get("timestamp_seconds"),
        )
        classification = class_lookup.get(key, {})

        samples.append({
            "candidate_id": item.get("candidate_id"),
            "frame_label": item.get("frame_label"),
            "timestamp_seconds": item.get("timestamp_seconds"),
            "caption": item.get("caption", ""),
            "caption_status": item.get("caption_status", "missing"),
            "primary_category": classification.get(
                "primary_category", "unknown"
            ),
            "scene_tags": classification.get("scene_tags", []),
            "classification_confidence": classification.get(
                "classification_confidence", "none"
            ),
            "evidence_quality": item.get("evidence_quality", {}),
            "review_status": "pending",
            "visually_verified": False,
        })

    edges = [0.0] + [b["timestamp_seconds"] for b in boundaries] + [duration]
    transcript_segments = transcript.get("segments", [])
    intervals = []

    for index in range(len(edges) - 1):
        start = edges[index]
        end = edges[index + 1]

        interval_samples = [
            item for item in samples
            if start <= float(item.get("timestamp_seconds") or 0) < end
        ]

        usable_samples = [
            item for item in interval_samples
            if item["caption_status"] == "generated"
            and item["caption"].strip()
        ]

        category_counts = {}
        tag_set = set()

        for item in usable_samples:
            category = item["primary_category"]
            if category != "unknown":
                category_counts[category] = (
                    category_counts.get(category, 0) + 1
                )
            tag_set.update(item["scene_tags"])

        primary = "unknown"
        if category_counts:
            primary = sorted(
                category_counts.items(),
                key=lambda pair: (-pair[1], pair[0])
            )[0][0]

        confidence = confidence_for(
            usable_samples, category_counts
        )

        if confidence == "low" and len(category_counts) > 1:
            primary = "mixed_or_conflicting"

        dialogue = []
        for segment in transcript_segments:
            seg_start = float(segment.get("s", 0))
            seg_end = float(segment.get("e", 0))

            if seg_end > start and seg_start < end:
                dialogue.append({
                    "start": seg_start,
                    "end": seg_end,
                    "text": segment.get("text", ""),
                })

        start_boundary = boundaries[index - 1] if index > 0 else None
        end_boundary = boundaries[index] if index < len(boundaries) else None

        intervals.append({
            "scene_id": index,
            "start_seconds": round(start, 3),
            "end_seconds": round(end, 3),
            "duration_seconds": round(end - start, 3),
            "start_boundary": start_boundary,
            "end_boundary": end_boundary,
            "primary_category": primary,
            "scene_tags": sorted(tag_set),
            "classification_confidence": confidence,
            "sample_count": len(interval_samples),
            "usable_caption_count": len(usable_samples),
            "visual_samples": interval_samples,
            "dialogue_segments": dialogue,
            "dialogue_status": (
                "available" if dialogue else "no_transcript_segment"
            ),
            "review_status": "pending",
            "visually_verified": False,
            "editing_decision": "not_made",
        })

    output = {
        "status": "completed",
        "source_files": [
            "scene_analysis.json",
            "visual_analysis.json",
            "scene_classification.json",
            "transcript.json",
        ],
        "duration_seconds": duration,
        "detected_boundary_count": len(boundaries),
        "scene_interval_count": len(intervals),
        "scene_intervals": intervals,
        "continuity_groups": [],
        "continuity_grouping_status": "deferred_insufficient_temporal_evidence",
        "notes": [
            "Intervals are provisional timeline regions between detected boundary candidates.",
            "A detected boundary is not automatically an editing cut.",
            "Captions and keyword classifications are machine-generated and unverified.",
            "Sparse or conflicting samples are not treated as reliable scene identity.",
            "Continuity groups require denser temporal sampling before they can be assigned safely.",
            "No editing decisions or media modifications were made."
        ],
    }

    output_path = work / "scene_continuity.json"
    temporary_path = work / "scene_continuity.json.tmp"

    temporary_path.write_text(
        json.dumps(output, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )
    temporary_path.replace(output_path)

    print(json.dumps({
        "status": output["status"],
        "scene_interval_count": len(intervals),
        "detected_boundary_count": len(boundaries),
        "output_file": str(output_path),
        "scenes": [
            {
                "scene_id": item["scene_id"],
                "start": item["start_seconds"],
                "end": item["end_seconds"],
                "category": item["primary_category"],
                "confidence": item["classification_confidence"],
                "samples": item["sample_count"],
                "dialogue_segments": len(item["dialogue_segments"]),
            }
            for item in intervals
        ],
    }, indent=2))


if __name__ == "__main__":
    main()
