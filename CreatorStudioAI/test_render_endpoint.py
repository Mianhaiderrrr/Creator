import json
import tempfile
import subprocess
from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient
import main


def run_tests():
    with tempfile.TemporaryDirectory(prefix="creatorstudio_render_test_") as temp:
        root = Path(temp)
        media_dir = root / "media"
        export_dir = root / "exports"
        work_dir = root / "project"

        media_dir.mkdir()
        export_dir.mkdir()
        work_dir.mkdir()

        source = media_dir / "test_source.mp4"
        source.write_bytes(b"fake test video")

        job_id = "render-test"

        job = {
            "status": "completed",
            "filename": source.name,
            "work_path": str(work_dir),
        }

        original_lookup = main.get_or_restore_job
        original_media_dir = main.MEDIA_DIR
        original_export_dir = main.EDITED_VIDEOS_DIR
        original_run = main.subprocess.run

        mode = {"value": "success"}
        ffprobe_calls = {"count": 0}

        def fake_run(command, **kwargs):
            if command[0] == "ffprobe":
                ffprobe_calls["count"] += 1
                metadata = {
                    "format": {"duration": "10.0"},
                    "streams": [
                        {
                            "codec_type": "video",
                            "width": 1280,
                            "height": 720,
                        },
                        {"codec_type": "audio"},
                    ],
                }
                return SimpleNamespace(
                    returncode=0,
                    stdout=json.dumps(metadata),
                    stderr="",
                )

            if command[0] == "ffmpeg":
                output = Path(command[-1])

                if mode["value"] == "timeout":
                    output.write_bytes(b"partial")
                    raise subprocess.TimeoutExpired(command, 1800)

                if mode["value"] == "failure":
                    output.write_bytes(b"partial")
                    return SimpleNamespace(
                        returncode=1,
                        stdout="",
                        stderr="Simulated FFmpeg failure",
                    )

                if mode["value"] == "empty":
                    output.write_bytes(b"")
                    return SimpleNamespace(
                        returncode=0,
                        stdout="",
                        stderr="",
                    )

                output.write_bytes(b"simulated rendered video")
                return SimpleNamespace(
                    returncode=0,
                    stdout="",
                    stderr="",
                )

            raise AssertionError(f"Unexpected command: {command[0]}")

        main.get_or_restore_job = (
            lambda requested_id: job if requested_id == job_id else None
        )
        main.MEDIA_DIR = str(media_dir)
        main.EDITED_VIDEOS_DIR = str(export_dir)
        main.subprocess.run = fake_run

        try:
            client = TestClient(main.app)

            def save_approvals(edits):
                data = {
                    "job_id": job_id,
                    "approved_count": len(edits),
                    "approved_edits": edits,
                }
                (work_dir / "approved_edits.json").write_text(
                    json.dumps(data),
                    encoding="utf-8",
                )

            # 1. Successful simulated render.
            save_approvals([{"from_s": 2.0, "to_s": 4.0}])
            mode["value"] = "success"

            response = client.post(f"/jobs/{job_id}/render")
            assert response.status_code == 200, response.text

            result = response.json()
            rendered_file = export_dir / result["filename"]

            assert result["rendered"] is True
            assert rendered_file.is_file()
            assert rendered_file.stat().st_size > 0
            assert result["approved_cuts"] == 1

            print("PASS: Successful render and output verification.")

            # 2. Empty approval list must stop before FFprobe.
            save_approvals([])
            before_probe = ffprobe_calls["count"]

            response = client.post(f"/jobs/{job_id}/render")
            assert response.status_code == 400, response.text
            assert ffprobe_calls["count"] == before_probe

            print("PASS: Empty approvals rejected before FFprobe.")

            # 3. Invalid non-finite timestamp.
            approval_path = work_dir / "approved_edits.json"
            approval_path.write_text(
                '{"job_id":"render-test","approved_edits":'
                '[{"from_s":1e309,"to_s":4.0}]}',
                encoding="utf-8",
            )

            response = client.post(f"/jobs/{job_id}/render")
            assert response.status_code == 400, response.text

            print("PASS: Non-finite render timestamp rejected.")

            # 4. Entire video cut must be rejected.
            save_approvals([{"from_s": 0.0, "to_s": 10.0}])

            response = client.post(f"/jobs/{job_id}/render")
            assert response.status_code == 422, response.text

            print("PASS: Render rejected when no footage remains.")

            # 5. FFmpeg failure must remove partial output.
            save_approvals([{"from_s": 2.0, "to_s": 4.0}])
            mode["value"] = "failure"
            before = set(export_dir.iterdir())

            response = client.post(f"/jobs/{job_id}/render")
            assert response.status_code == 500, response.text
            assert set(export_dir.iterdir()) == before

            print("PASS: FFmpeg failure removes partial output.")

            # 6. Timeout must remove partial output.
            mode["value"] = "timeout"
            before = set(export_dir.iterdir())

            response = client.post(f"/jobs/{job_id}/render")
            assert response.status_code == 408, response.text
            assert set(export_dir.iterdir()) == before

            print("PASS: Render timeout removes partial output.")

            # 7. Zero-byte output must be rejected and removed.
            mode["value"] = "empty"
            before = set(export_dir.iterdir())

            response = client.post(f"/jobs/{job_id}/render")
            assert response.status_code == 500, response.text
            assert set(export_dir.iterdir()) == before

            print("PASS: Empty output rejected and removed.")

            print("\nALL RENDER ENDPOINT TESTS PASSED.")

        finally:
            main.get_or_restore_job = original_lookup
            main.MEDIA_DIR = original_media_dir
            main.EDITED_VIDEOS_DIR = original_export_dir
            main.subprocess.run = original_run


if __name__ == "__main__":
    run_tests()
