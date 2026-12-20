import os
import json
import uuid
import shutil
import subprocess
from pathlib import Path
from fastapi.testclient import TestClient
import main

root = Path(r"C:\CreatorStudioAI\projects\render_e2e_test")
job_id = "c0eb7da2-9f52-41d1-ae8f-a196858d605b"
project = Path(r"C:\CreatorStudioAI\projects\transcriptions") / job_id
media = root / "media"
exports = root / "exports"

original_media = main.MEDIA_DIR
original_exports = main.EDITED_VIDEOS_DIR

try:
    main.MEDIA_DIR = str(media)
    main.EDITED_VIDEOS_DIR = str(exports)

    with main.jobs_lock:
        main.jobs.pop(job_id, None)

    client = TestClient(main.app)
    response = client.post(f"/jobs/{job_id}/render")

    print("HTTP STATUS:", response.status_code)
    print("RESPONSE:", response.text)

    if response.status_code != 200:
        raise RuntimeError("Real render endpoint did not return HTTP 200")

    data = response.json()
    output = exports / data["filename"]

    if not output.is_file() or output.stat().st_size == 0:
        raise RuntimeError("Rendered output missing or empty")

    probe = subprocess.run([
        r"C:\ffmpeg\bin\ffprobe.exe",
        "-v", "error",
        "-show_entries", "format=duration,size:stream=codec_name,codec_type,width,height",
        "-of", "json", str(output)
    ], capture_output=True, text=True, check=True)

    metadata = json.loads(probe.stdout)
    print("OUTPUT:", output)
    print("OUTPUT SIZE:", output.stat().st_size)
    print("OUTPUT METADATA:", json.dumps(metadata, indent=2))

    duration = float(metadata["format"]["duration"])
    if abs(duration - 17.0) > 0.5:
        raise RuntimeError(f"Unexpected output duration: {duration}")

    decode = subprocess.run([
        r"C:\ffmpeg\bin\ffmpeg.exe",
        "-v", "error", "-i", str(output), "-f", "null", "-"
    ], capture_output=True, text=True)

    if decode.returncode != 0:
        raise RuntimeError("Output decode validation failed: " + decode.stderr[-1500:])

    print("\nSUCCESS: REAL API + FFPROBE + FFMPEG END-TO-END TEST PASSED")

finally:
    main.MEDIA_DIR = original_media
    main.EDITED_VIDEOS_DIR = original_exports
    with main.jobs_lock:
        main.jobs.pop(job_id, None)
