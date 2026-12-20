
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import subprocess
import os
import uuid
import json

app = FastAPI(title="CreatorStudio AI")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MEDIA_DIR = os.path.join(BASE_DIR, "media")
os.makedirs(MEDIA_DIR, exist_ok=True)


@app.get("/")
def home():
    return {
        "app": "CreatorStudio AI",
        "status": "running",
        "features": [
            "Video Import",
            "Video Metadata",
            "Clipping"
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


@app.get("/health")
def health():
    return {"status": "healthy"}


from fastapi.responses import FileResponse

@app.get("/media/{filename}")
def get_media(filename: str):
    # Only allow files stored in the media folder
    safe_name = os.path.basename(filename)

    if safe_name != filename:
        raise HTTPException(status_code=400, detail="Invalid filename")

    path = os.path.join(MEDIA_DIR, safe_name)

    if not os.path.isfile(path):
        raise HTTPException(status_code=404, detail="Video not found")

    return FileResponse(path)
