
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import Literal
from concurrent.futures import ThreadPoolExecutor
import subprocess
import os
import uuid
import json
import threading
import sys

app = FastAPI(title="CreatorStudio AI")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MEDIA_DIR = os.path.join(BASE_DIR, "media")
PROJECTS_DIR = os.path.join(BASE_DIR, "projects")
TRANSCRIBE_SCRIPT = os.path.join(
    BASE_DIR,
    ".claude",
    "skills",
    "ai-video-editor",
    "ai-video-editor",
    "scripts",
    "transcribe.py"
)

VIDEO_PYTHON = os.path.join(
    BASE_DIR,
    "video_env",
    "Scripts",
    "python.exe"
)

os.makedirs(MEDIA_DIR, exist_ok=True)
os.makedirs(PROJECTS_DIR, exist_ok=True)

# One transcription at a time to avoid overloading the CPU.
executor = ThreadPoolExecutor(max_workers=1)

jobs = {}
jobs_lock = threading.Lock()


class TranscriptionRequest(BaseModel):
    filename: str
    language: Literal["en", "hi"] = "en"


@app.get("/")
def home():
    return {
        "app": "CreatorStudio AI",
        "status": "running",
        "features": [
            "Video Import",
            "Video Metadata",
            "Video Playback",
            "Local Whisper Transcription",
            "Word-Level Timestamps",
            "Transcription Job Tracking"
        ]
    }


@app.post("/import-video")
async def import_video(file: UploadFile = File(...)):

    extension = os.path.splitext(file.filename or "")[1].lower()

    allowed_extensions = [
        ".mp4", ".mov", ".mkv", ".avi", ".webm"
    ]

    if extension not in allowed_extensions:
        raise HTTPException(
            status_code=400,
            detail="Unsupported video format"
        )

    filename = str(uuid.uuid4()) + extension
    path = os.path.join(MEDIA_DIR, filename)

    try:
        with open(path, "wb") as output:
            while chunk := await file.read(1024 * 1024):
                output.write(chunk)

        result = subprocess.run(
            [
                "ffprobe",
                "-v", "error",
                "-show_format",
                "-show_streams",
                "-of", "json",
                path
            ],
            capture_output=True,
            text=True,
            check=True
        )

        metadata = json.loads(result.stdout)

        video_stream = next(
            (
                stream
                for stream in metadata.get("streams", [])
                if stream.get("codec_type") == "video"
            ),
            {}
        )

        format_data = metadata.get("format", {})

        return {
            "filename": filename,
            "original_name": file.filename,
            "duration": float(format_data.get("duration", 0)),
            "size_bytes": int(format_data.get("size", 0)),
            "width": video_stream.get("width"),
            "height": video_stream.get("height"),
            "metadata": metadata
        }

    except (subprocess.CalledProcessError, json.JSONDecodeError):
        if os.path.exists(path):
            os.remove(path)

        raise HTTPException(
            status_code=422,
            detail="Could not read video metadata"
        )

    except Exception:
        if os.path.exists(path):
            os.remove(path)

        raise HTTPException(
            status_code=500,
            detail="Video import failed"
        )

    finally:
        await file.close()


def run_transcription(job_id, video_path, work_path, language, model):

    with jobs_lock:
        jobs[job_id]["status"] = "processing"
        jobs[job_id]["message"] = "Transcription is running"

    command = [
        VIDEO_PYTHON,
        TRANSCRIBE_SCRIPT,
        video_path,
        "--lang", language,
        "--model", model,
        "--device", "cpu",
        "--work", work_path
    ]

    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace"
        )

        if result.returncode != 0:
            error_message = result.stderr[-3000:] or "Transcription failed"

            with jobs_lock:
                jobs[job_id]["status"] = "failed"
                jobs[job_id]["message"] = error_message

            return

        transcript_path = os.path.join(work_path, "transcript.txt")
        words_path = os.path.join(work_path, "transcript.json")

        if not os.path.isfile(transcript_path):
            raise RuntimeError("Transcript text file was not generated")

        if not os.path.isfile(words_path):
            raise RuntimeError("Word-level transcript was not generated")

        with jobs_lock:
            jobs[job_id]["status"] = "completed"
            jobs[job_id]["message"] = "Transcription completed"
            jobs[job_id]["transcript_available"] = True

    except Exception as error:
        with jobs_lock:
            jobs[job_id]["status"] = "failed"
            jobs[job_id]["message"] = str(error)


@app.post("/transcribe")
def start_transcription(request: TranscriptionRequest):

    filename = request.filename

    if os.path.basename(filename) != filename:
        raise HTTPException(
            status_code=400,
            detail="Invalid video filename"
        )

    video_path = os.path.join(MEDIA_DIR, filename)

    if not os.path.isfile(video_path):
        raise HTTPException(
            status_code=404,
            detail="Imported video not found"
        )

    if not os.path.isfile(VIDEO_PYTHON):
        raise HTTPException(
            status_code=500,
            detail="Python 3.12 video environment not found"
        )

    if not os.path.isfile(TRANSCRIBE_SCRIPT):
        raise HTTPException(
            status_code=500,
            detail="Transcription engine not found"
        )

    job_id = str(uuid.uuid4())

    work_path = os.path.join(
        PROJECTS_DIR,
        "transcriptions",
        job_id
    )

    os.makedirs(work_path, exist_ok=True)

    model = "small.en" if request.language == "en" else "large-v3-turbo"

    with jobs_lock:
        jobs[job_id] = {
            "job_id": job_id,
            "filename": filename,
            "status": "queued",
            "message": "Waiting for the transcription engine",
            "language": request.language,
            "model": model,
            "transcript_available": False,
            "work_path": work_path
        }

    executor.submit(
        run_transcription,
        job_id,
        video_path,
        work_path,
        request.language,
        model
    )

    return {
        "job_id": job_id,
        "status": "queued",
        "message": "Transcription job created"
    }


@app.get("/jobs/{job_id}")
def get_job_status(job_id: str):

    with jobs_lock:
        job = jobs.get(job_id)

        if not job:
            raise HTTPException(
                status_code=404,
                detail="Job not found"
            )

        return {
            key: value
            for key, value in job.items()
            if key != "work_path"
        }


@app.get("/jobs/{job_id}/transcript")
def get_transcript(job_id: str):

    with jobs_lock:
        job = jobs.get(job_id)

        if not job:
            raise HTTPException(
                status_code=404,
                detail="Job not found"
            )

        if job["status"] != "completed":
            raise HTTPException(
                status_code=409,
                detail="Transcription is not completed yet"
            )

        work_path = job["work_path"]

    transcript_path = os.path.join(work_path, "transcript.txt")
    words_path = os.path.join(work_path, "transcript.json")

    try:
        with open(transcript_path, "r", encoding="utf-8") as file:
            transcript_text = file.read()

        with open(words_path, "r", encoding="utf-8") as file:
            transcript_words = json.load(file)

        return {
            "job_id": job_id,
            "transcript": transcript_text,
            "words": transcript_words
        }

    except (OSError, json.JSONDecodeError):
        raise HTTPException(
            status_code=500,
            detail="Could not read transcript files"
        )


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.get("/media/{filename}")
def get_media(filename: str):

    safe_name = os.path.basename(filename)

    if safe_name != filename:
        raise HTTPException(
            status_code=400,
            detail="Invalid filename"
        )

    path = os.path.join(MEDIA_DIR, safe_name)

    if not os.path.isfile(path):
        raise HTTPException(
            status_code=404,
            detail="Video not found"
        )

    return FileResponse(path)
