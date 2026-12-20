import json
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient
import main

# Temporary project and sample editing plan.
temp_dir = tempfile.TemporaryDirectory(prefix="creatorstudio_decision_test_")
work_path = Path(temp_dir.name)

plan = {
    "removed": [
        [1.0, 2.0, "pause", "First sample"],
        [3.0, 4.0, "pause", "Second sample"],
        [5.0, 6.0, "pause", "Third sample"],
    ]
}

(work_path / "cut_plan.json").write_text(
    json.dumps(plan),
    encoding="utf-8"
)

test_job = {
    "status": "completed",
    "work_path": str(work_path),
}

# Replace job lookup only during this isolated test.
original_lookup = main.get_or_restore_job
main.get_or_restore_job = lambda job_id: test_job if job_id == "decision-test" else None

try:
    client = TestClient(main.app)

    # Test all three decisions and legacy approval precedence.
    response = client.post(
        "/jobs/decision-test/editing-plan/approve",
        json={
            "approved_ids": [0],
            "decisions": [
                {"id": 0, "status": "rejected"},
                {
                    "id": 1,
                    "status": "modified",
                    "from_s": 3.2,
                    "to_s": 3.8,
                },
                {"id": 2, "status": "approved"},
            ],
        },
    )

    assert response.status_code == 200, response.text
    result = response.json()
    assert result["approved_count"] == 2, result
    assert result["decision_count"] == 3, result

    saved = json.loads((work_path / "approved_edits.json").read_text(encoding="utf-8"))
    statuses = {item["id"]: item["status"] for item in saved["decisions"]}

    assert statuses == {
        0: "rejected",
        1: "modified",
        2: "approved",
    }, statuses

    modified = next(item for item in saved["approved_edits"] if item["id"] == 1)
    assert modified["from_s"] == 3.2
    assert modified["to_s"] == 3.8

    print("PASS: Approve, reject and modify decisions saved.")
    print("PASS: Explicit decisions take precedence over legacy approvals.")
    print("PASS: Modified timestamps saved correctly.")

    # Invalid reversed range must be rejected.
    invalid_range = client.post(
        "/jobs/decision-test/editing-plan/approve",
        json={
            "decisions": [
                {
                    "id": 1,
                    "status": "modified",
                    "from_s": 4.0,
                    "to_s": 3.0,
                }
            ]
        },
    )
    assert invalid_range.status_code == 400, invalid_range.text
    print("PASS: Reversed timestamp range rejected.")

    # Non-finite timestamp must be rejected.
    invalid_finite = client.post(
        "/jobs/decision-test/editing-plan/approve",
        content='{"decisions":[{"id":1,"status":"modified","from_s":1e309,"to_s":4.0}]}',
        headers={"Content-Type": "application/json"},
    )
    assert invalid_finite.status_code == 400, invalid_finite.text
    print("PASS: Non-finite timestamp rejected.")

    # Legacy-only request remains supported.
    legacy = client.post(
        "/jobs/decision-test/editing-plan/approve",
        json={"approved_ids": [1]},
    )
    assert legacy.status_code == 200, legacy.text
    assert legacy.json()["approved_count"] == 1

    legacy_saved = json.loads((work_path / "approved_edits.json").read_text(encoding="utf-8"))
    assert legacy_saved["approved_edits"][0]["id"] == 1
    assert legacy_saved["decisions"][0]["status"] == "approved"

    print("PASS: Legacy approved_ids compatibility preserved.")
    print("\nALL BACKEND DECISION TESTS PASSED.")

finally:
    main.get_or_restore_job = original_lookup
    temp_dir.cleanup()
