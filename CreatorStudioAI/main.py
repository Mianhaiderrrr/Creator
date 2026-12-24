
import re
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import Literal, Any
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor
import subprocess
import os
import uuid
import json
import hashlib
import threading
import sys
import xml.etree.ElementTree as ET
import math
import shutil
from fractions import Fraction
from PIL import Image, ImageStat

app = FastAPI(title="CreatorStudio AI")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173", "null"],
    allow_methods=["*"],
    allow_headers=["*"],
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Existing folders ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Â preserved for compatibility
MEDIA_DIR = os.path.join(BASE_DIR, "media")
PROJECTS_DIR = os.path.join(BASE_DIR, "projects")

# Smart folder system
RAW_DATA_DIR = os.path.join(BASE_DIR, "01_RAW_DATA")
EDITED_VIDEOS_DIR = os.path.join(BASE_DIR, "03_EDITED_VIDEOS")
SHORTS_DIR = os.path.join(BASE_DIR, "04_SHORTS")
ASSETS_DIR = os.path.join(BASE_DIR, "05_ASSETS")
SUBTITLES_DIR = os.path.join(BASE_DIR, "06_SUBTITLES")
THUMBNAILS_DIR = os.path.join(BASE_DIR, "07_THUMBNAILS")
ARCHIVE_DIR = os.path.join(BASE_DIR, "08_ARCHIVE")
TRANSCRIBE_SCRIPT = os.path.join(
    BASE_DIR,
    ".claude",
    "skills",
    "ai-video-editor",
    "ai-video-editor",
    "scripts",
    "transcribe.py"
)

CUT_SCRIPT = os.path.join(BASE_DIR, ".claude", "skills", "ai-video-editor", "ai-video-editor", "scripts", "cut.py")

VIDEO_PYTHON = os.path.join(
    BASE_DIR,
    "video_env",
    "Scripts",
    "python.exe"
)

for folder in [
    MEDIA_DIR,
    PROJECTS_DIR,
    RAW_DATA_DIR,
    EDITED_VIDEOS_DIR,
    SHORTS_DIR,
    ASSETS_DIR,
    SUBTITLES_DIR,
    THUMBNAILS_DIR,
    ARCHIVE_DIR,
]:
    os.makedirs(folder, exist_ok=True)

# One transcription at a time to avoid overloading the CPU.
executor = ThreadPoolExecutor(max_workers=1)

jobs = {}
jobs_lock = threading.Lock()

def get_or_restore_job(job_id):
    """
    Retrieve an in-memory job or restore a completed
    transcription job from its saved project files.
    """

    with jobs_lock:
        existing_job = jobs.get(job_id)

        if existing_job:
            return existing_job

    # Accept only valid UUID project identifiers.
    try:
        normalized_id = str(uuid.UUID(job_id))
    except (ValueError, TypeError, AttributeError):
        return None

    if normalized_id != job_id:
        return None

    work_path = os.path.abspath(
        os.path.join(PROJECTS_DIR, "transcriptions", job_id)
    )

    expected_root = os.path.abspath(
        os.path.join(PROJECTS_DIR, "transcriptions")
    )

    if os.path.commonpath([work_path, expected_root]) != expected_root:
        return None

    transcript_json = os.path.join(work_path, "transcript.json")
    transcript_txt = os.path.join(work_path, "transcript.txt")

    if not (
        os.path.isdir(work_path)
        and os.path.isfile(transcript_json)
        and os.path.isfile(transcript_txt)
    ):
        return None

    try:
        with open(transcript_json, "r", encoding="utf-8") as file:
            transcript = json.load(file)

        if not isinstance(transcript, dict):
            return None

        source = transcript.get("source", "")
        language = transcript.get("language", "en")
        model = transcript.get("model", "small.en")

        restored_job = {
            "job_id": job_id,
            "filename": os.path.basename(source) if source else "",
            "status": "completed",
            "message": "Transcription restored from saved project",
            "language": language,
            "model": model,
            "transcript_available": True,
            "work_path": work_path,
        }

        with jobs_lock:
            # Avoid overwriting a job registered concurrently.
            if job_id not in jobs:
                jobs[job_id] = restored_job

            return jobs[job_id]

    except (OSError, json.JSONDecodeError, TypeError, ValueError):
        return None


class StudioProjectSaveRequest(BaseModel):
    name: str
    snapshot: dict[str, Any]


class TranscriptionRequest(BaseModel):
    filename: str
    language: Literal["en", "hi"] = "en"
class EditingPlanRequest(BaseModel):
    remove_pauses: bool = True
    intensity: Literal["Light", "Balanced", "Aggressive"] = "Balanced"
    reference_ids: list[str] = []
    # The brief is persisted with the project for review and future execution.
    # Existing clients remain compatible because both fields are optional.
    prompt: str = ""
    director_preferences: dict[str, str | bool] = {}

class EditingDecision(BaseModel):
    id: int
    status: Literal["approved", "rejected", "modified"]
    from_s: float | None = None
    to_s: float | None = None


class ApprovedEditsRequest(BaseModel):
    approved_ids: list[int] = []
    decisions: list[EditingDecision] = []
class PremiereExecutionHistoryRequest(BaseModel):
    job_id: str
    run_id: str
    status: Literal["BUILD_STARTED", "SUCCESS_TRACKS_VERIFIED", "CREATED_VERIFY_WARNING",
                    "EXISTING_SEQUENCE", "RECOVERY_REQUIRED", "RECOVERY_INSPECTED", "FAILED_PARTIAL", "FAILED", "UNEXPECTED",
                    "CANCELLED", "MANIFEST_FAILED"]
    sequence_name: str = ""
    created_segments: int = 0
    track_summary: str = ""
    message: str = ""


class PremiereExportRequest(BaseModel):
    sequence_format: Literal[
        "source",
        "vertical",
        "landscape",
        "square"
    ] = "source"

    scale_mode: Literal["fit", "fill"] = "fit"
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

    # Main processing copy
    path = os.path.join(MEDIA_DIR, filename)

    # Permanent original-video archive
    raw_path = os.path.join(RAW_DATA_DIR, filename)

    try:
        with open(path, "wb") as output:
            while chunk := await file.read(1024 * 1024):
                output.write(chunk)

        # Save a permanent original copy
        import shutil
        shutil.copy2(path, raw_path)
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



# ==========================================
# REFERENCE LIBRARY
# ==========================================

REFERENCE_LIBRARY_DIR = os.path.join(
    BASE_DIR,
    "02_REFERENCE_LIBRARY"
)

REFERENCE_DATABASE = os.path.join(
    PROJECTS_DIR,
    "reference_profiles",
    "references.json"
)

REFERENCE_CATEGORIES = [
    "Audio",
    "Captions",
    "Cinematic",
    "Gaming",
    "Long_Form",
    "Motion_Graphics",
    "Shorts"
]


def load_reference_database():
    os.makedirs(
        os.path.dirname(REFERENCE_DATABASE),
        exist_ok=True
    )

    if not os.path.isfile(REFERENCE_DATABASE):
        return {"references": []}

    with open(REFERENCE_DATABASE, "r", encoding="utf-8-sig") as file:
        return json.load(file)


def save_reference_database(database):
    temporary_file = REFERENCE_DATABASE + ".tmp"

    with open(temporary_file, "w", encoding="utf-8") as file:
        json.dump(database, file, indent=4, ensure_ascii=False)

    os.replace(temporary_file, REFERENCE_DATABASE)



def calculate_file_sha256(file_path: str) -> str:
    digest = hashlib.sha256()

    with open(file_path, "rb") as source:
        for chunk in iter(
            lambda: source.read(1024 * 1024),
            b""
        ):
            digest.update(chunk)

    return digest.hexdigest()






@app.post("/references/import")
async def import_reference(
    file: UploadFile = File(...),
    category: str = "Gaming"
):
    if category not in REFERENCE_CATEGORIES:
        raise HTTPException(
            status_code=400,
            detail="Invalid reference category"
        )

    extension = os.path.splitext(file.filename or "")[1].lower()

    allowed_extensions = [
        ".mp4", ".mov", ".mkv", ".avi", ".webm"
    ]

    if extension not in allowed_extensions:
        raise HTTPException(
            status_code=400,
            detail="Unsupported reference video format"
        )

    category_dir = os.path.join(
        REFERENCE_LIBRARY_DIR,
        category
    )

    os.makedirs(category_dir, exist_ok=True)

    reference_id = str(uuid.uuid4())
    filename = reference_id + extension
    reference_path = os.path.join(category_dir, filename)

    try:
        with open(reference_path, "wb") as output:
            while chunk := await file.read(1024 * 1024):
                output.write(chunk)

        result = subprocess.run(
            [
                "ffprobe",
                "-v", "error",
                "-show_format",
                "-show_streams",
                "-of", "json",
                reference_path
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

        if not video_stream:
            raise ValueError("No video stream found")

        format_data = metadata.get("format", {})

        reference = {
            "reference_id": reference_id,
            "original_name": file.filename,
            "filename": filename,
            "category": category,
            "path": os.path.relpath(
                reference_path,
                BASE_DIR
            ),
            "duration": float(format_data.get("duration", 0)),
            "size_bytes": os.path.getsize(reference_path),
            "file_hash": calculate_file_sha256(reference_path),
            "width": video_stream.get("width"),
            "height": video_stream.get("height"),
            "frame_rate": video_stream.get("avg_frame_rate"),
            "metadata": metadata,
            "analysis_status": "pending",
            "style_profile": None
        }

        database = load_reference_database()

        uploaded_hash = reference["file_hash"]

        for existing in database.get("references", []):

            existing_path = os.path.join(
                BASE_DIR,
                existing.get("path", "")
            )

            if not os.path.isfile(existing_path):
                continue

            existing_hash = existing.get("file_hash")

            if not existing_hash:
                existing_hash = calculate_file_sha256(existing_path)

            if existing_hash == uploaded_hash:
                raise HTTPException(
                    status_code=409,
                    detail="This video is already saved in this category."
                )

        database.setdefault("references", []).append(reference)
        save_reference_database(database)
        return {
            "message": "Reference video imported successfully",
            "reference": reference
        }

    except Exception as error:
        if os.path.exists(reference_path):
            os.remove(reference_path)

        if isinstance(error, HTTPException):
            raise error

        raise HTTPException(
            status_code=422,
            detail=f"Reference import failed: {str(error)}"
        )

    finally:
        await file.close()


@app.get("/references")
def list_references():
    try:
        database = load_reference_database()

        return {
            "references": database.get("references", [])
        }

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Could not read reference database: {str(error)}"
        )


# ==========================================
# REFERENCE VIDEO ANALYZER
# ==========================================
def analyze_visual_frames(frames_dir):
    from PIL import Image, ImageStat
    import glob

    frame_files = sorted(
        glob.glob(os.path.join(frames_dir, "*.jpg"))
    )

    results = []

    for frame_path in frame_files:
        with Image.open(frame_path) as image:
            image = image.convert("RGB")
            image.thumbnail((320, 320))

            stats = ImageStat.Stat(image)

            brightness = round(sum(stats.mean) / 3, 2)
            contrast = round(sum(stats.stddev) / 3, 2)

            average_rgb = image.resize((1, 1)).getpixel((0, 0))

            results.append({
                "frame": os.path.basename(frame_path),
                "brightness": brightness,
                "contrast": contrast,
                "average_rgb": list(average_rgb)
            })

    if not results:
        return {
            "frame_count": 0,
            "frames": [],
            "summary": None
        }

    return {
        "frame_count": len(results),
        "frames": results,
        "summary": {
            "average_brightness": round(
                sum(item["brightness"] for item in results) / len(results), 2
            ),
            "average_contrast": round(
                sum(item["contrast"] for item in results) / len(results), 2
            )
        }
    }



def analyze_frame_captions(frames_dir):
    import glob
    import pytesseract
    from PIL import Image

    pytesseract.pytesseract.tesseract_cmd = (
        r"C:\Program Files\Tesseract-OCR\tesseract.exe"
    )

    results = []

    frame_files = sorted(
        glob.glob(os.path.join(frames_dir, "*.jpg"))
    )

    for frame_path in frame_files:
        with Image.open(frame_path) as image:
            image = image.convert("RGB")
            image_width, image_height = image.size

            data = pytesseract.image_to_data(
                image,
                output_type=pytesseract.Output.DICT
            )

            detected_items = []

            for index, text_value in enumerate(data["text"]):
                text_value = text_value.strip()

                if not text_value:
                    continue

                try:
                    confidence = float(data["conf"][index])
                except (ValueError, TypeError):
                    confidence = -1

                if confidence < 40:
                    continue

                x = data["left"][index]
                y = data["top"][index]
                width = data["width"][index]
                height = data["height"][index]

                center_y = y + (height / 2)
                vertical_position = center_y / image_height

                if vertical_position < 0.33:
                    screen_location = "top"
                elif vertical_position < 0.67:
                    screen_location = "middle"
                else:
                    screen_location = "bottom"

                detected_items.append({
                    "text": text_value,
                    "confidence": round(confidence, 2),
                    "position": {
                        "x": x,
                        "y": y,
                        "width": width,
                        "height": height
                    },
                    "screen_location": screen_location,
                    "estimated_font_size_px": height,
                    "text_height_percent": round(
                        (height / image_height) * 100, 2
                    )
                })

            results.append({
                "frame": os.path.basename(frame_path),
                "detected_text": detected_items
            })


    text_frequency = {}

    for frame_result in results:
        for detected_item in frame_result["detected_text"]:
            text_value = detected_item["text"].strip().lower()

            if text_value not in text_frequency:
                text_frequency[text_value] = {
                    "text": detected_item["text"],
                    "frame_count": 0,
                    "screen_locations": []
                }

            text_frequency[text_value]["frame_count"] += 1
            text_frequency[text_value]["screen_locations"].append(
                detected_item["screen_location"]
            )

        repeated_text = []

    for text_value, details in text_frequency.items():
        if details["frame_count"] >= 2:
            repeated_text.append({
                "text": details["text"],
                "frame_count": details["frame_count"],
                "screen_locations": details["screen_locations"],
                "likely_persistent_overlay": (
                    details["frame_count"] / len(results) >= 0.5
                )
            })

    watermark_text_values = {
        item["text"].strip().lower()
        for item in repeated_text
        if (
            item["likely_persistent_overlay"]
            and len(set(item["screen_locations"])) == 1
            and item["screen_locations"][0] in ("top", "bottom")
        )
    }

    persistent_text_values = {
        item["text"].strip().lower()
        for item in repeated_text
        if item["likely_persistent_overlay"]
    }

    header_text_values = {
        item["text"].strip().lower()
        for item in repeated_text
        if (
            item["likely_persistent_overlay"]
            and len(item["text"].strip()) >= 3
            and item["screen_locations"]
            and all(location == "top" for location in item["screen_locations"])
        )
    }

    for frame_result in results:
        for detected_item in frame_result["detected_text"]:
            text_value = detected_item["text"].strip().lower()

            if text_value in header_text_values:
                detected_item["text_type"] = "possible_title_or_header"
            elif text_value in watermark_text_values:
                detected_item["text_type"] = "possible_persistent_overlay"
            elif text_value in persistent_text_values:
                detected_item["text_type"] = "likely_persistent_overlay"
            elif detected_item["screen_location"] == "bottom":
                detected_item["text_type"] = "possible_subtitle_or_lower_third"
            else:
                detected_item["text_type"] = "other_on_screen_text"


    total_items = sum(
        len(item["detected_text"]) for item in results
    )

    return {
        "frame_count": len(results),
        "detected_text_count": total_items,
        "repeated_text": repeated_text,
        "frames": results
    }


def analyze_motion_graphics(frames_dir, caption_analysis):
    import glob
    from PIL import Image, ImageChops, ImageStat

    frame_files = sorted(
        glob.glob(os.path.join(frames_dir, "*.jpg"))
    )

    caption_frames = {
        item["frame"]: item["detected_text"]
        for item in caption_analysis.get("frames", [])
    }

    results = []

    for index in range(1, len(frame_files)):
        previous_path = frame_files[index - 1]
        current_path = frame_files[index]

        with Image.open(previous_path) as previous_image:
            previous_image = previous_image.convert("L")
            previous_image = previous_image.resize((160, 160))

        with Image.open(current_path) as current_image:
            current_image = current_image.convert("L")
            current_image = current_image.resize((160, 160))

        difference = ImageChops.difference(
            previous_image,
            current_image
        )

        difference_pixels = list(difference.getdata())

        changed_pixels = sum(
            1 for pixel in difference_pixels if pixel > 25
        )

        changed_percent = round(
            (changed_pixels / len(difference_pixels)) * 100,
            2
        )

        average_difference = round(
            ImageStat.Stat(difference).mean[0],
            2
        )

        previous_name = os.path.basename(previous_path)
        current_name = os.path.basename(current_path)


        previous_items = [
            item
            for item in caption_frames.get(previous_name, [])
            if (
                len(item["text"].strip()) >= 3
                and item.get("confidence", 0) >= 60
                and item.get("text_type") in (
                    "possible_title_or_header",
                    "possible_subtitle_or_lower_third",
                    "possible_persistent_overlay",
                    "likely_persistent_overlay"
                )
            )
        ]

        current_items = [
            item
            for item in caption_frames.get(current_name, [])
            if (
                len(item["text"].strip()) >= 3
                and item.get("confidence", 0) >= 60
                and item.get("text_type") in (
                    "possible_title_or_header",
                    "possible_subtitle_or_lower_third",
                    "possible_persistent_overlay",
                    "likely_persistent_overlay"
                )
            )
        ]

        previous_text = {
            item["text"].strip().lower()
            for item in previous_items
        }

        current_text = {
            item["text"].strip().lower()
            for item in current_items
        }

        added_text = sorted(current_text - previous_text)
        removed_text = sorted(previous_text - current_text)

        moved_text = []

        for current_item in current_items:
            current_label = current_item["text"].strip().lower()

            for previous_item in previous_items:
                previous_label = previous_item["text"].strip().lower()

                if current_label == previous_label:
                    old_position = previous_item["position"]
                    new_position = current_item["position"]

                    old_x = old_position["x"]
                    old_y = old_position["y"]
                    new_x = new_position["x"]
                    new_y = new_position["y"]

                    distance = (
                        (new_x - old_x) ** 2
                        + (new_y - old_y) ** 2
                    ) ** 0.5

                    if distance >= 12:
                        moved_text.append({
                            "text": current_label,
                            "previous_x": old_x,
                            "previous_y": old_y,
                            "current_x": new_x,
                            "current_y": new_y,
                            "movement_distance_px": round(distance, 2)
                        })

                    break
        if changed_percent >= 35:
            activity = "high_visual_change"
        elif changed_percent >= 12:
            activity = "moderate_visual_change"
        else:
            activity = "low_visual_change"

        results.append({
            "previous_frame": previous_name,
            "current_frame": current_name,
            "changed_pixels_percent": changed_percent,
            "average_pixel_difference": average_difference,
            "visual_activity": activity,
            "added_text": added_text,
            "removed_text": removed_text,
            "moved_text": moved_text
        })

    return {
        "frames_compared": len(results),
        "results": results,
        "analysis_note": (
            "Visual changes and text-overlay changes detected. "
            "These measurements do not prove that a change is "
            "a motion graphic or animation."
        )
    }



def analyze_fades(video_path):
    import subprocess
    import re

    try:
        result = subprocess.run(
            [
                "ffmpeg",
                "-hide_banner",
                "-i", video_path,
                "-vf", "blackdetect=d=0.15:pix_th=0.10",
                "-an",
                "-f", "null",
                "NUL"
            ],
            capture_output=True,
            text=True,
            check=False
        )

        output = result.stderr + "\n" + result.stdout

        black_regions = []

        matches = re.findall(
            r"black_start:([0-9.]+)\s+"
            r"black_end:([0-9.]+)\s+"
            r"black_duration:([0-9.]+)",
            output
        )

        for start, end, duration in matches:
            black_regions.append({
                "start_seconds": round(float(start), 3),
                "end_seconds": round(float(end), 3),
                "duration_seconds": round(float(duration), 3),
                "classification": "candidate_black_interval",
                "confidence": "low"
            })

        return {
            "detected_black_region_count": len(black_regions),
            "black_regions": black_regions,
            "analysis_note": (
                "Black intervals are detected using FFmpeg. "
                "They may indicate fades, dark scenes, or intentional "
                "black screens. They are not confirmed fades."
            )
        }

    except Exception as error:
        return {
            "detected_black_region_count": 0,
            "black_regions": [],
            "error": str(error)
        }




def analyze_brightness_fades(video_path, sample_interval=0.25):
    import subprocess
    import re

    try:
        result = subprocess.run(
            [
                "ffmpeg",
                "-hide_banner",
                "-i", video_path,
                "-vf",
                f"fps=1/{sample_interval},signalstats,metadata=print",
                "-an",
                "-f", "null",
                "NUL"
            ],
            capture_output=True,
            text=True,
            check=False
        )

        output = result.stderr + "\n" + result.stdout

        samples = []
        current_time = None

        for line in output.splitlines():
            pts_match = re.search(r"pts_time:([0-9.]+)", line)

            if pts_match:
                current_time = float(pts_match.group(1))

            y_match = re.search(
                r"lavfi.signalstats.YAVG=([0-9.]+)",
                line
            )

            if y_match and current_time is not None:
                samples.append({
                    "time_seconds": round(current_time, 3),
                    "brightness": round(float(y_match.group(1)), 2)
                })

        candidates = []
        window_size = 5
        minimum_total_change = 8
        allowed_fluctuation = 2

        for index in range(len(samples) - window_size + 1):
            window = samples[index:index + window_size]

            values = [
                item["brightness"] for item in window
            ]

            total_change = values[-1] - values[0]

            if total_change <= -minimum_total_change:
                classification = "possible_fade_out"
            elif total_change >= minimum_total_change:
                classification = "possible_fade_in"
            else:
                continue

            # Check whether brightness moves toward a dark or bright endpoint.
            dark_endpoint = values[-1] <= 35
            bright_endpoint = values[-1] >= 210
            dark_endpoint: dark_endpoint
            bright_endpoint: bright_endpoint
            direction = -1 if total_change < 0 else 1

            consistent_steps = sum(
                1 for i in range(len(values) - 1)
                if direction * (values[i + 1] - values[i])
                >= -allowed_fluctuation
            )

            if consistent_steps < 3:
                continue

            duration = round(
                window[-1]["time_seconds"]
                - window[0]["time_seconds"],
                3
            )

            consistency = consistent_steps / (window_size - 1)

            if consistency >= 0.75 and abs(total_change) >= 18:
                confidence = "medium"
            else:
                confidence = "low"

            candidates.append({
                "start_seconds": window[0]["time_seconds"],
                "end_seconds": window[-1]["time_seconds"],
                "estimated_duration_seconds": duration,
                "classification": classification,
                "brightness_start": values[0],
                "brightness_end": values[-1],
                "dark_endpoint": dark_endpoint,
                "bright_endpoint": bright_endpoint,
                "total_brightness_change": round(total_change, 2),
                "consistency_score": round(consistency, 2),
                "confidence": confidence
            })


                    # Merge overlapping brightness candidates into single events.
        grouped_candidates = []

        for candidate in candidates:
            if (
                grouped_candidates
                and candidate["classification"]
                == grouped_candidates[-1]["classification"]
                and candidate["start_seconds"]
                <= grouped_candidates[-1]["end_seconds"]
            ):
                current_group = grouped_candidates[-1]

                current_group["end_seconds"] = max(
                    current_group["end_seconds"],
                    candidate["end_seconds"]
                )

                if abs(candidate["total_brightness_change"]) > abs(
                    current_group["total_brightness_change"]
                ):
                    current_group["total_brightness_change"] = (
                        candidate["total_brightness_change"]
                    )
                    current_group["brightness_start"] = (
                        candidate["brightness_start"]
                    )
                    current_group["brightness_end"] = (
                        candidate["brightness_end"]
                    )
                    current_group["confidence"] = candidate["confidence"]

            else:
                grouped_candidates.append(candidate.copy())

        for event in grouped_candidates:
            event["estimated_duration_seconds"] = round(
                event["end_seconds"] - event["start_seconds"],
                3
            )







        return {
            "sample_count": len(samples),
            "candidate_count": len(grouped_candidates),
            "candidates": grouped_candidates,
            "sampling_interval_seconds": sample_interval,
            "analysis_note": (
                "Candidates are based on gradual brightness trends. "
                "Overlapping candidate windows are merged into grouped events. "
                "Lighting changes and scene changes can resemble fades. "
                "Confidence is heuristic, not visual confirmation."
            )
        }

    except Exception as error:
        return {
            "sample_count": 0,
            "candidate_count": 0,
            "candidates": [],
            "error": str(error)
        }




def verify_transition_candidates(scene_changes, brightness_analysis):
    verified_results = []

    fade_candidates = brightness_analysis.get("candidates", [])

    # Group scene-change timestamps occurring within 0.5 seconds.
    sorted_changes = sorted(scene_changes)
    grouped_changes = []

    for timestamp in sorted_changes:
        if not grouped_changes:
            grouped_changes.append([timestamp])
            continue

        previous_group = grouped_changes[-1]

        if timestamp - previous_group[-1] <= 0.5:
            previous_group.append(timestamp)
        else:
            grouped_changes.append([timestamp])

    # Compare each grouped scene change with brightness events.
    for group in grouped_changes:
        representative_timestamp = sum(group) / len(group)

        matching_fades = []

        for fade in fade_candidates:
            start = fade.get("start_seconds", 0)
            end = fade.get("end_seconds", 0)

            if start - 1.0 <= representative_timestamp <= end + 1.0:
                matching_fades.append(fade)

        evidence = sorted(set(
            fade.get("classification", "unknown")
            for fade in matching_fades
        ))

        if matching_fades:
            classification = "possible_fade_or_complex_transition"
        else:
            classification = "candidate_hard_cut"

        verified_results.append({
            "timestamp_seconds": round(representative_timestamp, 3),
            "raw_timestamps": [
                round(value, 3) for value in group
            ],
            "grouped_detection_count": len(group),
            "classification": classification,
            "confidence": "low",
            "matching_brightness_events": evidence,
            "note": (
                "Grouped scene-change detections are compared "
                "with nearby brightness events. Classification "
                "is heuristic and requires visual confirmation."
            )
        })

    return {
        "candidate_count": len(verified_results),
        "raw_detection_count": len(scene_changes),
        "candidates": verified_results,
        "analysis_note": (
            "Scene-change timestamps within 0.5 seconds are grouped. "
            "Groups are compared with nearby brightness events. "
            "These are heuristic candidates, not confirmed transitions."
        )
    }










def analyze_transitions(
    scene_changes,
    video_duration,
    brightness_analysis=None
):
    results = []
    grouped_changes = []

    brightness_analysis = brightness_analysis or {}
    fade_candidates = brightness_analysis.get("candidates", [])

    # Sort and group nearby scene-change detections.
    sorted_changes = sorted(scene_changes)

    for timestamp in sorted_changes:
        if (
            not grouped_changes
            or timestamp - grouped_changes[-1][-1] > 0.5
        ):
            grouped_changes.append([timestamp])
        else:
            grouped_changes[-1].append(timestamp)

    # Classify each grouped candidate using brightness evidence.
    for group in grouped_changes:
        representative_timestamp = round(
            sum(group) / len(group), 3
        )

        matching_fades = []

        for fade in fade_candidates:
            start = fade.get("start_seconds", 0)
            end = fade.get("end_seconds", 0)

            if start - 1.0 <= representative_timestamp <= end + 1.0:
                matching_fades.append(fade)

        evidence = sorted(set(
            fade.get("classification", "unknown")
            for fade in matching_fades
        ))

        if (
            "possible_fade_in" in evidence
            and "possible_fade_out" in evidence
        ):
            classification = "possible_complex_transition"
        elif "possible_fade_in" in evidence:
            classification = "possible_fade_in"
        elif "possible_fade_out" in evidence:
            classification = "possible_fade_out"
        elif matching_fades:
            classification = "possible_complex_transition"
        else:
            classification = "candidate_hard_cut"

        # Calculate evidence-based confidence score.
        consistency_scores = [
            fade.get("consistency_score", 0)
            for fade in matching_fades
        ]

        brightness_changes = [
            abs(fade.get("total_brightness_change", 0))
            for fade in matching_fades
        ]

        average_consistency = (
            sum(consistency_scores) / len(consistency_scores)
            if consistency_scores else 0
        )

        average_brightness_change = (
            sum(brightness_changes) / len(brightness_changes)
            if brightness_changes else 0
        )

        confidence_score = 0

        if matching_fades:
            # Brightness trends are indirect evidence,
            # so keep the score conservative.
            confidence_score += 20

            confidence_score += min(
                average_consistency * 20, 15
            )

            confidence_score += min(
                average_brightness_change / 4, 10
            )

            if len(matching_fades) >= 2:
                confidence_score += 5

        elif len(group) >= 2:
            confidence_score = 10

        confidence_score = round(
            min(confidence_score, 50), 2
        )

        if confidence_score >= 40:
            confidence = "medium"
        else:
            confidence = "low"

                # Validate supporting evidence conservatively.
        validation_warnings = []

        if not matching_fades:
            validation_warnings.append(
                "No matching brightness evidence"
            )

        if average_consistency < 0.75:
            validation_warnings.append(
                "Low brightness consistency"
            )

        if average_brightness_change < 12:
            validation_warnings.append(
                "Weak brightness change"
            )

        if classification == "candidate_hard_cut":
            validation_warnings.append(
                "Hard cut is not visually confirmed"
            )

        validation_status = (
            "needs_review"
            if validation_warnings
            else "evidence_supported"
        )

        results.append({
            "timestamp_seconds": representative_timestamp,
            "original_detections": group,
            "grouped_detection_count": len(group),
            "classification": classification,
            "confidence": confidence,
            "confidence_score": confidence_score,
            "matching_brightness_events": evidence,
            "evidence_count": len(matching_fades),
            "average_consistency": round(
                average_consistency, 2
            ),
            "average_brightness_change": round(
                average_brightness_change, 2
            ),
            "validation_status": validation_status,
            "validation_warnings": validation_warnings,
            "visually_verified": False,
            "visual_verification_status": "not_inspected",
            "visual_verification_reason": (
                "No automated frame inspection has been performed."
            ),
            "note": (
                "Validation evaluates supporting heuristic "
                "evidence only. Visual confirmation is required."
            )
        })

        # Calculate transition classification summary.

    classification_counts = {}

    for transition in results:
        classification = transition.get(
            "classification",
            "unknown"
        )

        classification_counts[classification] = (
            classification_counts.get(classification, 0) + 1
        )


    confidence_counts = {
        "high": 0,
        "medium": 0,
        "low": 0
    }

    validation_counts = {
        "evidence_supported": 0,
        "needs_review": 0,
        "visually_verified": 0
    }

    for transition in results:
        confidence = transition.get("confidence", "low")

        if confidence in confidence_counts:
            confidence_counts[confidence] += 1

        validation_status = transition.get(
            "validation_status",
            "needs_review"
        )

        if validation_status in validation_counts:
            validation_counts[validation_status] += 1

        if transition.get("visually_verified") is True:
            validation_counts["visually_verified"] += 1

    total_transitions = len(results)

    validation_quality_metrics = {
        "evidence_supported_percent": round(
            validation_counts["evidence_supported"]
            / total_transitions * 100,
            2
        ) if total_transitions else 0,

        "needs_review_percent": round(
            validation_counts["needs_review"]
            / total_transitions * 100,
            2
        ) if total_transitions else 0,

        "visually_verified_percent": round(
            validation_counts["visually_verified"]
            / total_transitions * 100,
            2
        ) if total_transitions else 0
    }
    return {
        "detected_change_count": len(results),
        "raw_detection_count": len(scene_changes),
        "video_duration_seconds": video_duration,
        "classification_summary": classification_counts,
        "confidence_summary": confidence_counts,
        "validation_summary": validation_counts,
        "validation_quality_metrics": validation_quality_metrics,
        "transitions": results,
        "analysis_note": (
            "Transition confidence uses brightness evidence, "
            "consistency and grouped scene detections. Scores "
            "are heuristic and require visual confirmation. "
            "Validation summaries distinguish supporting "
            "evidence from visual verification."
        )
    }







def analyze_reference_video(reference_id):
    database = load_reference_database()

    reference = next(
        (
            item for item in database.get("references", [])
            if item.get("reference_id") == reference_id
        ),
        None
    )

    if not reference:
        raise HTTPException(
            status_code=404,
            detail="Reference video not found"
        )

    video_path = os.path.join(BASE_DIR, reference["path"])

    if not os.path.isfile(video_path):
        raise HTTPException(
            status_code=404,
            detail="Reference video file not found"
        )

    profile_dir = os.path.join(
        PROJECTS_DIR,
        "reference_profiles",
        reference_id
    )

    frames_dir = os.path.join(profile_dir, "frames")
    os.makedirs(frames_dir, exist_ok=True)

    reference["analysis_status"] = "processing"
    save_reference_database(database)

    try:
        # Extract one frame approximately every two seconds.
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-i", video_path,
                "-vf", "fps=0.5,scale=480:-1",
                "-q:v", "3",
                os.path.join(frames_dir, "frame_%03d.jpg")
            ],
            capture_output=True,
            text=True,
            check=True
        )

        frame_count = len([
            name for name in os.listdir(frames_dir)
            if name.lower().endswith(".jpg")
        ])

        # Analyze visual properties using the module-level helper.
        visual_analysis = analyze_visual_frames(frames_dir)

        caption_analysis = analyze_frame_captions(frames_dir)
        motion_graphics_analysis = analyze_motion_graphics(
           frames_dir,
           caption_analysis
        )

        # Detect significant visual changes.
        scene_result = subprocess.run(
            [
                "ffmpeg",
                "-hide_banner",
                "-i", video_path,
                "-vf", "select='gt(scene,0.15)',showinfo",
                "-an",
                "-f", "null",
                "NUL"
            ],
            capture_output=True,
            text=True,
            check=True
        )

        scene_text = (
            scene_result.stderr + "\n" + scene_result.stdout
        )

        import re

        scene_changes = [
            round(float(value), 3)
            for value in re.findall(
                r"pts_time:([0-9.]+)",
                scene_text
            )
        ]

        # Measure audio volume.
        audio_result = subprocess.run(
            [
                "ffmpeg",
                "-hide_banner",
                "-i", video_path,
                "-vn",
                "-af", "volumedetect",
                "-f", "null",
                "NUL"
            ],
            capture_output=True,
            text=True
        )

        audio_text = (
            audio_result.stderr + "\n" + audio_result.stdout
        )

        mean_match = re.search(
            r"mean_volume:\s*(-?[\d.]+)\s*dB",
            audio_text
        )

        peak_match = re.search(
            r"max_volume:\s*(-?[\d.]+)\s*dB",
            audio_text
        )

        video_metadata = reference.get("metadata", {})
        streams = video_metadata.get("streams", [])

        audio_stream = next(
            (
                stream for stream in streams
                if stream.get("codec_type") == "audio"
            ),
            None
        )

        brightness_analysis = analyze_brightness_fades(video_path)

        transition_verification = verify_transition_candidates(
            scene_changes,
            brightness_analysis
        )
        style_profile = {
            "category": reference.get("category"),

            "video": {
                "duration_seconds": reference.get("duration"),
                "width": reference.get("width"),
                "height": reference.get("height"),
                "frame_rate": reference.get("frame_rate"),
                "aspect_ratio": (
                    "9:16"
                    if reference.get("height", 0) >
                    reference.get("width", 0)
                    else "16:9"
                ),
                "sampled_frame_count": frame_count,
                "scene_change_count": len(scene_changes),
                "scene_change_timestamps": scene_changes
            },

            "audio": {
                "codec": (
                    audio_stream.get("codec_name")
                    if audio_stream else None
                ),
                "sample_rate": (
                    audio_stream.get("sample_rate")
                    if audio_stream else None
                ),
                "channels": (
                    audio_stream.get("channels")
                    if audio_stream else None
                ),
                "mean_volume_db": (
                    float(mean_match.group(1))
                    if mean_match else None
                ),
                "max_volume_db": (
                    float(peak_match.group(1))
                    if peak_match else None
                )
            },

            "visual_observations": {
                "frame_analysis": "Basic visual measurements completed",
                "frame_metrics": visual_analysis,
                "caption_analysis": caption_analysis,
                "motion_graphics_analysis": motion_graphics_analysis,
                "transition_analysis": analyze_transitions(
                    scene_changes,
                    reference.get("duration"),
                    brightness_analysis
                ),
                "transition_verification": transition_verification,
                "fade_analysis": analyze_fades(video_path),
                "brightness_fade_analysis": brightness_analysis,
            },

            "analysis_method": "FFmpeg and Pillow local analysis",
            "analysis_version": 2
        }

        reference["style_profile"] = style_profile
        reference["analysis_status"] = "completed"
        reference["analysis_error"] = None

        save_reference_database(database)

        return {
            "message": "Reference analysis completed",
            "reference_id": reference_id,
            "style_profile": style_profile
        }

    except Exception as error:
        reference["analysis_status"] = "failed"
        reference["analysis_error"] = str(error)
        save_reference_database(database)

        raise HTTPException(
            status_code=500,
            detail=f"Reference analysis failed: {str(error)}"
        )



@app.post("/references/{reference_id}/analyze")
def analyze_reference_endpoint(reference_id: str):
    return analyze_reference_video(reference_id)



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

    job = get_or_restore_job(job_id)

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


STUDIO_PROJECTS_DIR = os.path.join(PROJECTS_DIR, "studio_projects")
PREMIERE_HISTORY_DIR = os.path.join(PROJECTS_DIR, "premiere_execution_history")
os.makedirs(PREMIERE_HISTORY_DIR, exist_ok=True)
premiere_history_lock = threading.Lock()
os.makedirs(STUDIO_PROJECTS_DIR, exist_ok=True)
studio_projects_lock = threading.Lock()


def _studio_project_path(project_id: str) -> str:
    try:
        normalized = str(uuid.UUID(project_id))
    except (ValueError, TypeError, AttributeError):
        raise HTTPException(status_code=400, detail="Invalid project ID")
    if normalized != project_id:
        raise HTTPException(status_code=400, detail="Invalid project ID")
    return os.path.join(STUDIO_PROJECTS_DIR, f"{normalized}.json")


@app.get("/projects")
def list_studio_projects():
    projects = []
    with studio_projects_lock:
        for filename in os.listdir(STUDIO_PROJECTS_DIR):
            if not filename.endswith(".json"):
                continue
            project_id = filename[:-5]
            try:
                path = _studio_project_path(project_id)
                with open(path, "r", encoding="utf-8") as handle:
                    record = json.load(handle)
                snapshot = record.get("snapshot", {})
                projects.append({
                    "project_id": project_id,
                    "name": record.get("name", "Untitled Project"),
                    "saved_at": record.get("saved_at"),
                    "source_name": (snapshot.get("source_video") or {}).get("original_name"),
                })
            except (OSError, json.JSONDecodeError, HTTPException, AttributeError):
                continue
    projects.sort(key=lambda item: item.get("saved_at") or "", reverse=True)
    return {"projects": projects}


@app.post("/projects")
def save_studio_project(request: StudioProjectSaveRequest):
    name = request.name.strip()
    if not name or len(name) > 120:
        raise HTTPException(status_code=422, detail="Project name must be 1–120 characters")
    snapshot = request.snapshot
    if snapshot.get("format") != "creatorstudio-project-snapshot" or snapshot.get("schema_version") != 1:
        raise HTTPException(status_code=422, detail="Unsupported CreatorStudio project snapshot")
    try:
        snapshot_size = len(json.dumps(snapshot, ensure_ascii=False).encode("utf-8"))
    except (TypeError, ValueError):
        raise HTTPException(status_code=422, detail="Project snapshot contains unsupported data")
    if snapshot_size > 2 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Project snapshot exceeds the 2 MB limit")
    project_id = str(uuid.uuid4())
    record = {
        "project_id": project_id,
        "name": name,
        "saved_at": datetime.now(timezone.utc).isoformat(),
        "snapshot": snapshot,
    }
    path = _studio_project_path(project_id)
    temporary_path = path + ".tmp"
    try:
        with studio_projects_lock:
            with open(temporary_path, "w", encoding="utf-8") as handle:
                json.dump(record, handle, ensure_ascii=False, indent=2)
            os.replace(temporary_path, path)
    except OSError as error:
        try:
            if os.path.exists(temporary_path):
                os.remove(temporary_path)
        except OSError:
            pass
        raise HTTPException(status_code=500, detail=f"Could not save project: {error}")
    return {"project_id": project_id, "name": name, "saved_at": record["saved_at"]}


@app.get("/projects/{project_id}")
def get_studio_project(project_id: str):
    path = _studio_project_path(project_id)
    try:
        with studio_projects_lock:
            with open(path, "r", encoding="utf-8") as handle:
                record = json.load(handle)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Project not found")
    except (OSError, json.JSONDecodeError):
        raise HTTPException(status_code=500, detail="Saved project could not be read")
    return record


@app.delete("/projects/{project_id}")
def delete_studio_project(project_id: str):
    path = _studio_project_path(project_id)
    try:
        with studio_projects_lock:
            os.remove(path)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Project not found")
    except OSError as error:
        raise HTTPException(status_code=500, detail=f"Could not delete project: {error}")
    return {"deleted": True, "project_id": project_id}


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.get("/diagnostics")
def local_diagnostics():
    """Report local prerequisites without launching or modifying external applications."""
    ffmpeg_path = shutil.which("ffmpeg")
    ffprobe_path = shutil.which("ffprobe")
    premiere_candidates = [
        os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "Adobe", "Adobe Premiere Pro 2023", "Adobe Premiere Pro.exe"),
        os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "Adobe", "Adobe Premiere Pro 2024", "Adobe Premiere Pro.exe"),
        os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "Adobe", "Adobe Premiere Pro 2025", "Adobe Premiere Pro.exe"),
    ]
    premiere_path = next((candidate for candidate in premiere_candidates if os.path.isfile(candidate)), None)
    appdata = os.environ.get("APPDATA")
    cep_path = os.path.join(appdata, "Adobe", "CEP", "extensions", "CreatorStudioAI") if appdata else None
    return {
        "backend": {"available": True, "detail": "CreatorStudio AI backend is responding."},
        "ffmpeg": {"available": bool(ffmpeg_path), "path": ffmpeg_path},
        "ffprobe": {"available": bool(ffprobe_path), "path": ffprobe_path},
        "premiere_pro": {"available": bool(premiere_path), "path": premiere_path},
        "cep_panel": {"available": bool(cep_path and os.path.isdir(cep_path)), "path": cep_path if cep_path and os.path.isdir(cep_path) else None},
        "note": "Presence checks only. This does not verify Premiere connectivity, active project state, or timeline execution.",
    }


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

def extract_edit_visual_evidence(video_path, work_path, suggestions, max_suggestions=20):
    """
    Extract small before/during/after frames for proposed edits.
    Extraction is technical evidence only, not semantic visual verification.
    """

    evidence_dir = os.path.join(work_path, "visual_evidence")
    os.makedirs(evidence_dir, exist_ok=True)

    ffmpeg_available = shutil.which("ffmpeg") is not None
    results = []

    for index, suggestion in enumerate(suggestions):
        if index >= max_suggestions:
            suggestion["frame_evidence"] = {
                "status": "not_attempted_limit",
                "frames": [],
                "note": "The per-plan extraction limit was reached."
            }
            results.append(suggestion["frame_evidence"])
            continue

        if not ffmpeg_available or not os.path.isfile(video_path):
            suggestion["frame_evidence"] = {
                "status": "unavailable",
                "frames": [],
                "note": "FFmpeg or the original source video is unavailable."
            }
            results.append(suggestion["frame_evidence"])
            continue

        start = float(suggestion["from_s"])
        end = float(suggestion["to_s"])

        sample_points = [
            ("before", max(0.0, start - 0.5)),
            ("during", (start + end) / 2.0),
            ("after", end + 0.5),
        ]

        extracted = []

        for label, timestamp in sample_points:
            filename = "edit_{:03d}_{}.jpg".format(
                int(suggestion["id"]), label
            )
            output_path = os.path.join(evidence_dir, filename)

            command = [
                "ffmpeg",
                "-hide_banner",
                "-loglevel", "error",
                "-ss", "{:.3f}".format(timestamp),
                "-i", video_path,
                "-frames:v", "1",
                "-vf", "scale=480:-2",
                "-q:v", "4",
                "-y",
                output_path,
            ]

            try:
                result = subprocess.run(
                    command,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=25,
                )

                if (
                    result.returncode == 0
                    and os.path.isfile(output_path)
                    and os.path.getsize(output_path) > 0
                ):
                    extracted.append({
                        "label": label,
                        "timestamp_seconds": round(timestamp, 3),
                        "file": os.path.relpath(
                            output_path, work_path
                        ).replace("\\", "/"),
                        "status": "extracted",
                    })
                else:
                    extracted.append({
                        "label": label,
                        "timestamp_seconds": round(timestamp, 3),
                        "status": "failed",
                        "reason": (result.stderr or "Frame unavailable")[-400:],
                    })

            except (subprocess.TimeoutExpired, OSError) as error:
                extracted.append({
                    "label": label,
                    "timestamp_seconds": round(timestamp, 3),
                    "status": "failed",
                    "reason": str(error)[:400],
                })

        successful = sum(
            1 for frame in extracted
            if frame.get("status") == "extracted"
        )

        if successful == 3:
            status = "extracted"
        elif successful > 0:
            status = "partial"
        else:
            status = "failed"

        suggestion["frame_evidence"] = {
            "status": status,
            "frames": extracted,
            "note": (
                "Frames were extracted for review. "
                "Their visual meaning has not been interpreted."
            ),
        }

        results.append(suggestion["frame_evidence"])

    evidence_path = os.path.join(
        work_path, "visual_evidence.json"
    )

    with open(evidence_path, "w", encoding="utf-8") as file:
        json.dump(
            {
                "status": "frame_extraction_completed",
                "visual_verification_performed": False,
                "suggestion_count": len(suggestions),
                "processed_count": min(len(suggestions), max_suggestions),
                "suggestions": [
                    {
                        "id": item.get("id"),
                        "from_s": item.get("from_s"),
                        "to_s": item.get("to_s"),
                        "frame_evidence": item.get("frame_evidence"),
                    }
                    for item in suggestions
                ],
            },
            file,
            indent=4,
            ensure_ascii=False,
        )

    return {
        "evidence_file": "visual_evidence.json",
        "suggestions_with_frames": sum(
            1 for item in suggestions
            if (item.get("frame_evidence") or {}).get("status")
            in ("extracted", "partial")
        ),
        "suggestion_count": len(suggestions),
        "visual_verification_performed": False,
    }



def analyze_scene_boundaries(
    video_path,
    work_path,
    threshold=10.0,
    max_candidates=30,
):
    """
    Detect scene-boundary candidates with FFmpeg.
    Extracted frames are evidence only, not semantic verification.
    """

    result_data = {
        "status": "not_started",
        "threshold": threshold,
        "candidate_count": 0,
        "candidates": [],
        "visual_verification_performed": False,
    }

    evidence_path = os.path.join(work_path, "scene_analysis.json")

    def save_result():
        os.makedirs(work_path, exist_ok=True)
        with open(evidence_path, "w", encoding="utf-8") as file:
            json.dump(result_data, file, indent=4, ensure_ascii=False)

    if shutil.which("ffmpeg") is None or not os.path.isfile(video_path):
        result_data["status"] = "unavailable"
        result_data["reason"] = "FFmpeg or source video is unavailable."
        save_result()
        return result_data

    evidence_dir = os.path.join(work_path, "scene_evidence")
    os.makedirs(evidence_dir, exist_ok=True)

    metadata_path = os.path.join(work_path, "scene_detection_metadata.txt")

    command = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel", "error",
        "-i", video_path,
        "-vf",
        "scdet=threshold={:.3f},metadata=print:file={}".format(
            threshold, os.path.basename(metadata_path)
        ),
        "-an",
        "-f", "null",
        "NUL" if os.name == "nt" else os.devnull,
    ]

    try:
        process = subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=600,
            cwd=work_path,
        )
    except (subprocess.TimeoutExpired, OSError) as error:
        result_data["status"] = "failed"
        result_data["reason"] = str(error)[:500]
        save_result()
        return result_data

    if process.returncode != 0 or not os.path.isfile(metadata_path):
        result_data["status"] = "failed"
        result_data["reason"] = (
            process.stderr or "FFmpeg scene detection did not produce metadata."
        )[-1000:]
        save_result()
        return result_data

    records = []
    current = None

    with open(metadata_path, "r", encoding="utf-8", errors="replace") as file:
        for line in file:
            line = line.strip()

            frame_match = re.match(
                r"frame:\s*(\d+).*?pts_time:([0-9.]+)", line
            )

            if frame_match:
                if current is not None:
                    records.append(current)

                current = {
                    "frame": int(frame_match.group(1)),
                    "timestamp_seconds": float(frame_match.group(2)),
                    "score": 0.0,
                }
                continue

            score_match = re.match(
                r"lavfi\.scd\.score=([0-9.eE+-]+)", line
            )
            if score_match and current is not None:
                current["score"] = float(score_match.group(1))
                continue

            time_match = re.match(
                r"lavfi\.scd\.time=([0-9.eE+-]+)", line
            )
            if time_match and current is not None:
                current["timestamp_seconds"] = float(time_match.group(1))

    if current is not None:
        records.append(current)

    detected = [
        item for item in records
        if item["score"] >= threshold
    ]

    video_duration = max(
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

    for index, item in enumerate(detected):
        timestamp = item["timestamp_seconds"]
        score = item["score"]

        if score >= 30:
            change_strength = "high"
        elif score >= 15:
            change_strength = "moderate"
        else:
            change_strength = "low"

        if timestamp <= 5:
            boundary_position = "opening"
        elif video_duration > 0 and timestamp >= video_duration - 10:
            boundary_position = "ending"
        else:
            boundary_position = "middle"

        candidate = {
            "id": index,
            "frame": item["frame"],
            "timestamp_seconds": round(
                timestamp, 3
            ),
            "score": round(score, 3),
            "classification": "unclassified",
            "change_strength": change_strength,
            "boundary_position": boundary_position,
            "classification_basis": "FFmpeg scene-change score and timestamp",
            "classification_confidence": "technical_only",
            "semantic_review_status": "pending",
            "review_status": "pending",
            "visually_verified": False,
            "selection_status": (
                "selected_for_evidence"
                if index in selected_indices
                else "not_selected"
            ),
            "selection_reason": selection_reasons.get(
                index, "not_selected_by_time_distributed_sampling"
            ),
            "frame_evidence": {
                "status": "not_attempted",
                "frames": [],
            },
        }

        if index in selected_indices:
            extracted = []

            for label, offset in (
                ("before", -0.5),
                ("after", 0.5),
            ):
                requested_timestamp = max(
                    0.0,
                    item["timestamp_seconds"] + offset
                )

                filename = "scene_{:03d}_{}.jpg".format(
                    index, label
                )
                output_path = os.path.join(
                    evidence_dir, filename
                )

                boundary_timestamp = float(
                    item["timestamp_seconds"]
                )

                if label == "before":
                    retry_offsets = (
                        0.0, -0.25, -0.5, -0.75, -1.0, -1.5,
                    )
                else:
                    retry_offsets = (
                        0.0, 0.25, 0.5, 0.75, 1.0, 1.5,
                    )

                last_error = "No usable frame found"
                black_detected = False
                last_black_metrics = None
                extracted_frame = None

                for retry_offset in retry_offsets:
                    actual_timestamp = (
                        requested_timestamp + retry_offset
                    )

                    # Never allow a before frame to cross the boundary.
                    if (
                        label == "before"
                        and actual_timestamp >= boundary_timestamp
                    ):
                        continue

                    # Never allow an after frame to cross the boundary.
                    if (
                        label == "after"
                        and actual_timestamp <= boundary_timestamp
                    ):
                        continue

                    actual_timestamp = max(0.0, actual_timestamp)

                    if video_duration > 0:
                        actual_timestamp = min(
                            actual_timestamp,
                            max(0.0, video_duration - 0.05)
                        )

                    # Recheck after duration clamping.
                    if (
                        label == "before"
                        and actual_timestamp >= boundary_timestamp
                    ):
                        continue

                    if (
                        label == "after"
                        and actual_timestamp <= boundary_timestamp
                    ):
                        continue

                    try:
                        if os.path.exists(output_path):
                            os.remove(output_path)

                        frame_command = [
                            "ffmpeg",
                            "-hide_banner",
                            "-loglevel", "error",
                            "-ss", "{:.3f}".format(actual_timestamp),
                            "-i", video_path,
                            "-frames:v", "1",
                            "-vf", "scale=480:-2",
                            "-q:v", "4",
                            "-y",
                            output_path,
                        ]

                        frame_result = subprocess.run(
                            frame_command,
                            capture_output=True,
                            text=True,
                            encoding="utf-8",
                            errors="replace",
                            timeout=25,
                        )

                        if (
                            frame_result.returncode != 0
                            or not os.path.isfile(output_path)
                            or os.path.getsize(output_path) == 0
                        ):
                            last_error = (
                                frame_result.stderr
                                or "Frame unavailable"
                            )[-300:]
                            continue

                        with Image.open(output_path) as image:
                            grayscale = image.convert("L")
                            statistics = ImageStat.Stat(grayscale)
                            brightness = round(
                                statistics.mean[0], 2
                            )
                            contrast = round(
                                statistics.stddev[0], 2
                            )
                            image_width, image_height = image.size

                        is_black = (
                            brightness <= 3.0
                            and contrast <= 3.0
                        )

                        if is_black:
                            black_detected = True
                            last_black_metrics = {
                                "brightness": brightness,
                                "contrast": contrast,
                            }
                            continue

                        extracted_frame = {
                            "label": label,
                            "timestamp_seconds": round(
                                actual_timestamp, 3
                            ),
                            "requested_timestamp_seconds": round(
                                requested_timestamp, 3
                            ),
                            "retry_offset_seconds": round(
                                actual_timestamp - requested_timestamp, 3
                            ),
                            "file": os.path.relpath(
                                output_path, work_path
                            ).replace("\\", "/"),
                            "status": (
                                "extracted"
                                if retry_offset == 0.0
                                else "extracted_retry"
                            ),
                            "image_width": image_width,
                            "image_height": image_height,
                            "brightness": brightness,
                            "contrast": contrast,
                        }
                        break

                    except (
                        subprocess.TimeoutExpired,
                        OSError,
                        ValueError
                    ) as error:
                        last_error = str(error)[:300]

                if extracted_frame is not None:
                    extracted.append(extracted_frame)

                elif black_detected:
                    black_frame = {
                        "label": label,
                        "timestamp_seconds": round(
                            requested_timestamp, 3
                        ),
                        "requested_timestamp_seconds": round(
                            requested_timestamp, 3
                        ),
                        "status": "unusable_black",
                        "reason": (
                            "Original and nearby frames were effectively black"
                        ),
                        "file": (
                            os.path.relpath(
                                output_path, work_path
                            ).replace("\\", "/")
                            if os.path.isfile(output_path)
                            else None
                        ),
                    }
                    if last_black_metrics:
                        black_frame.update(last_black_metrics)
                    extracted.append(black_frame)

                else:
                    extracted.append({
                        "label": label,
                        "timestamp_seconds": round(
                            requested_timestamp, 3
                        ),
                        "status": "failed",
                        "reason": last_error,
                    })

            successful = sum(
                1 for frame in extracted
                if frame["status"] in (
                    "extracted",
                    "extracted_retry",
                )
            )

            candidate["frame_evidence"] = {
                "status": (
                    "extracted" if successful == 2
                    else "partial" if successful == 1
                    else "failed"
                ),
                "frames": extracted,
            }
        else:
            candidate["frame_evidence"] = {
                "status": "not_attempted_sampling",
                "frames": [],
            }

        candidates.append(candidate)

    result_data.update({
        "status": "completed",
        "total_frames_analyzed": len(records),
        "candidate_count": len(candidates),
        "candidates": candidates,
        "evidence_sampling": {
            "limit": sampling_limit,
            "selected_count": len(selected_indices),
            "minimum_separation_seconds": minimum_sampling_gap,
            "selected_candidate_ids": sorted(selected_indices),
        },
        "visual_verification_performed": False,
        "note": (
            "Scene changes are candidates only. "
            "They are not automatically editing cuts."
        ),
    })

    evidence_path = os.path.join(
        work_path, "scene_analysis.json"
    )

    with open(evidence_path, "w", encoding="utf-8") as file:
        json.dump(
            result_data,
            file,
            indent=4,
            ensure_ascii=False,
        )

    result_data["evidence_file"] = "scene_analysis.json"
    return result_data




def analyze_prompt_intent(prompt: str) -> dict:
    """Identify explicit editing topics without claiming to execute them."""
    rules = [
        ("pause_removal", r"\b(pause|pauses|silence|silent gaps)\b"),
        ("mistake_cleanup", r"\b(mistake|mistakes|retake|retakes|stutter|repetition|repeated words)\b"),
        ("captions", r"\b(caption|captions|subtitles)\b"),
        ("short_clips", r"\b(shorts|short clips|reels|tiktok clips)\b"),
        ("b_roll", r"\b(b.?roll|cutaway|cutaways)\b"),
        ("motion_graphics", r"\b(motion graphics|animation|animated text|lower thirds)\b"),
        ("transitions", r"\b(transition|transitions)\b"),
        ("audio", r"\b(audio|voice|music|sound effects|volume)\b"),
        ("color", r"\b(color grade|colour grade|color correction|colour correction|grading)\b"),
        ("reframing", r"\b(vertical|9:16|reframe|reframing|crop)\b"),
        ("pacing", r"\b(pacing|faster|slower|dynamic|rhythm)\b"),
    ]
    lowered = prompt.casefold()
    implementation_status = {
        "pause_removal": "planner_signal_only",
        "mistake_cleanup": "not_supported_yet",
        "captions": "not_supported_yet",
        "short_clips": "not_supported_yet",
        "b_roll": "not_supported_yet",
        "motion_graphics": "not_supported_yet",
        "transitions": "not_supported_yet",
        "audio": "not_supported_yet",
        "color": "not_supported_yet",
        "reframing": "not_supported_yet",
        "pacing": "not_supported_yet",
    }
    detected = [
        {
            "intent": name,
            "matched_terms": sorted(set(
                match.group(0) for match in re.finditer(pattern, lowered)
            )),
            "implementation_status": implementation_status[name],
        }
        for name, pattern in rules
        if re.search(pattern, lowered)
    ]
    not_supported = [
        item["intent"] for item in detected
        if item["implementation_status"] == "not_supported_yet"
    ]
    return {
        "status": "intent_tags_only" if detected else ("empty" if not prompt else "unclassified"),
        "detected_intents": detected,
        "not_supported_yet": not_supported,
        "execution_status": "not_executed",
        "recognized_count": len(detected),
        "note": (
            "Keyword matching only. A detected topic is not a parsed instruction. "
            "No prompt topic is executed automatically. Pause removal still follows "
            "the separate user-selected planner setting and review workflow."
        ),
    }


@app.post("/jobs/{job_id}/editing-plan")
def create_editing_plan(job_id: str, request: EditingPlanRequest):

    job = get_or_restore_job(job_id)

    if not job:
        raise HTTPException(status_code=404, detail="Transcription job not found")

    if job.get("status") != "completed":
        raise HTTPException(status_code=400, detail="Transcription is not completed")

    work_path = job.get("work_path")

    if not work_path or not os.path.isdir(work_path):
        raise HTTPException(status_code=404, detail="Project folder not found")

    database = load_reference_database()
    selected_references = []

    for reference_id in request.reference_ids:
        reference = next(
            (
                item for item in database.get("references", [])
                if item.get("reference_id") == reference_id
            ),
            None
        )

        if not reference:
            raise HTTPException(
                status_code=404,
                detail=f"Reference video not found: {reference_id}"
            )

        if reference.get("analysis_status") != "completed":
            raise HTTPException(
                status_code=400,
                detail=f"Reference analysis is not completed: {reference_id}"
            )

        if not reference.get("style_profile"):
            raise HTTPException(
                status_code=400,
                detail=f"Reference profile is missing: {reference_id}"
            )

        selected_references.append({
            "reference_id": reference_id,
            "category": reference.get("category"),
            "original_name": reference.get("original_name"),
            "style_profile": reference["style_profile"],
        })

    prompt = (request.prompt or "").strip()
    if len(prompt) > 4000:
        raise HTTPException(
            status_code=422,
            detail="Creative instructions must be 4,000 characters or fewer"
        )

    allowed_preference_keys = {
        "videoType", "platform", "style", "intensity",
        "removePauses", "removeMistakes", "captions",
        "createClips", "targetDuration"
    }
    director_preferences = {
        key: value
        for key, value in request.director_preferences.items()
        if key in allowed_preference_keys
        and isinstance(value, (str, bool))
    }

    # Persist the exact user brief alongside the generated plan. This makes
    # the request auditable without pretending the current heuristic cut
    # planner understands or executes every natural-language instruction.
    creative_brief = {
        "prompt": prompt,
        "director_preferences": director_preferences,
        "reference_ids": request.reference_ids,
        "intensity": request.intensity,
        "remove_pauses": request.remove_pauses,
    }
    brief_path = os.path.join(work_path, "director_brief.json")
    try:
        with open(brief_path, "w", encoding="utf-8") as file:
            json.dump(creative_brief, file, indent=2, ensure_ascii=False)
    except OSError:
        raise HTTPException(
            status_code=500,
            detail="Could not save the creative editing brief"
        )

    reference_guidance_path = os.path.join(
        work_path,
        "reference_guidance.json"
    )

    with open(reference_guidance_path, "w", encoding="utf-8") as file:
        json.dump(
            {"references": selected_references},
            file,
            indent=4,
            ensure_ascii=False
        )


    transcript_path = os.path.join(work_path, "transcript.json")
    plan_path = os.path.join(work_path, "cut_plan.json")

    if not os.path.isfile(transcript_path):
        raise HTTPException(status_code=404, detail="Transcript file not found")

    if not os.path.isfile(CUT_SCRIPT):
        raise HTTPException(status_code=500, detail="Cut script not found")

    if not os.path.isfile(VIDEO_PYTHON):
        raise HTTPException(status_code=500, detail="Video Python environment not found")

    min_gap_by_intensity = {
        "Light": "0.9",
        "Balanced": "0.6",
        "Aggressive": "0.4",
    }

    command = [
        VIDEO_PYTHON,
        CUT_SCRIPT,
        work_path,
        "--pause", "0.3",
        "--min-gap", min_gap_by_intensity[request.intensity],
        "--dry-run",
    ]

    if request.remove_pauses:
        command.append("--silence")
    else:
        command.append("--no-silence")

    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=300,
        )
    except subprocess.TimeoutExpired:
        raise HTTPException(status_code=504, detail="Editing plan took too long")

    if result.returncode != 0:
        raise HTTPException(
            status_code=500,
            detail="Could not create editing plan: " + result.stderr[-1500:],
        )

    if not os.path.isfile(plan_path):
        raise HTTPException(status_code=500, detail="Editing plan file was not created")

    try:
        with open(plan_path, "r", encoding="utf-8") as file:
            plan = json.load(file)
    except (OSError, json.JSONDecodeError):
        raise HTTPException(status_code=500, detail="Could not read editing plan")


    suggestions = []

    for index, item in enumerate(plan.get("removed", [])):
        if not isinstance(item, (list, tuple)) or len(item) < 3:
            continue

        from_s = float(item[0])
        to_s = float(item[1])
        reason = str(item[2]).strip()
        transcript_text = str(item[3]) if len(item) > 3 else ""

        normalized_reason = reason.lower()

        if normalized_reason in ("pause", "silence"):
            category = "pause"
            evidence_type = "pause_detection"
        else:
            category = "other"
            evidence_type = "cut_script_reason"

        suggestions.append({
            # Keep the original ID compatible with cut_plan.json.
            "id": index,

            "from_s": from_s,
            "to_s": to_s,
            "reason": reason,
            "text": transcript_text,
            "approved": False,

            # Structured editing decision.
            "action": "remove_segment",
            "category": category,
            "duration_seconds": round(
                max(0.0, to_s - from_s), 3
            ),

            # Explain the evidence without inventing analysis.
            "evidence": {
                "source": "local_cut_analysis",
                "type": evidence_type,
                "reason": reason,
                "transcript_text": transcript_text,
            },

            # Conservative confidence: a detected pause
            # does not prove that removing it preserves context.
            "confidence": "low",

            "review_status": "pending",

            "validation_warnings": [
                "Review surrounding context before approving this cut.",
                "Check that speech meaning and natural pacing are preserved."
            ],

            "visually_verified": False,
            "visual_verification_status": "not_inspected",
            "visual_verification_reason": (
                "The suggested segment has not been inspected visually. "
                "Review the surrounding footage before approval."
            ),
        })


    source_filename = job.get("filename", "")
    if os.path.basename(source_filename) != source_filename:
        raise HTTPException(
            status_code=400,
            detail="Invalid source filename for visual evidence"
        )

    source_video_path = os.path.join(MEDIA_DIR, source_filename)

    visual_evidence_summary = extract_edit_visual_evidence(
        source_video_path,
        work_path,
        suggestions,
        max_suggestions=20,
    )

    scene_analysis_summary = analyze_scene_boundaries(
        source_video_path,
        work_path,
        threshold=10.0,
        max_candidates=30,
    )

    # Local Florence-2 visual analysis. Failure does not stop plan creation.
    visual_analysis_summary = {
        "status": "unavailable",
        "frame_count": 0,
        "results": [],
        "note": "Visual analysis has not completed."
    }

    vision_python = os.path.join(BASE_DIR, "vision_env", "Scripts", "python.exe")
    vision_worker = os.path.join(BASE_DIR, "tools", "florence2_worker.py")
    visual_analysis_file = os.path.join(work_path, "visual_analysis.json")

    if os.path.isfile(vision_python) and os.path.isfile(vision_worker):
        try:
            # Preserve previous output and prevent stale results from being reused.
            if os.path.isfile(visual_analysis_file):
                stale_backup = visual_analysis_file + ".previous"
                if os.path.isfile(stale_backup):
                    os.remove(stale_backup)
                os.replace(visual_analysis_file, stale_backup)

            vision_process = subprocess.run(
                [vision_python, vision_worker, "--work-path", work_path, "--max-frames", "6"],
                capture_output=True,
                text=True,
                timeout=240,
                check=False,
                cwd=BASE_DIR,
            )

            if vision_process.returncode == 0 and os.path.isfile(visual_analysis_file):
                with open(visual_analysis_file, "r", encoding="utf-8") as visual_file:
                    candidate_summary = json.load(visual_file)

                if candidate_summary.get("status") in ("completed", "partial"):
                    visual_analysis_summary = candidate_summary
                else:
                    visual_analysis_summary["status"] = "failed"
                    visual_analysis_summary["note"] = "Florence-2 output did not report a successful status."
            else:
                visual_analysis_summary["status"] = "failed"
                visual_analysis_summary["worker_warning"] = (
                    vision_process.stderr[-2000:]
                    if vision_process.stderr
                    else "Florence-2 worker failed or produced no output file."
                )

        except subprocess.TimeoutExpired:
            visual_analysis_summary["status"] = "timeout"
            visual_analysis_summary["note"] = "Visual analysis exceeded its time limit."

        except Exception as vision_error:
            visual_analysis_summary["status"] = "failed"
            visual_analysis_summary["error"] = str(vision_error)

    else:
        visual_analysis_summary["note"] = "Florence-2 Python environment or worker script is missing."


    # Local scene classification from Florence-2 captions.
    # Classification failure does not stop editing-plan creation.
    scene_classification_summary = {
        "status": "unavailable",
        "frame_count": 0,
        "classified_frames": 0,
        "results": [],
        "note": "Scene classification has not completed."
    }

    classifier_python = os.path.join(BASE_DIR, "vision_env", "Scripts", "python.exe")
    classifier_worker = os.path.join(BASE_DIR, "tools", "scene_classifier.py")
    classification_file = os.path.join(work_path, "scene_classification.json")

    if (
        os.path.isfile(classifier_python)
        and os.path.isfile(classifier_worker)
        and visual_analysis_summary.get("status") in ("completed", "partial")
    ):
        try:
            # Preserve previous classification output before a fresh run.
            if os.path.isfile(classification_file):
                stale_classification_backup = classification_file + ".previous"
                if os.path.isfile(stale_classification_backup):
                    os.remove(stale_classification_backup)
                os.replace(classification_file, stale_classification_backup)

            classifier_process = subprocess.run(
                [
                    classifier_python,
                    classifier_worker,
                    "--work-path",
                    work_path,
                ],
                capture_output=True,
                text=True,
                timeout=60,
                check=False,
                cwd=BASE_DIR,
            )

            if classifier_process.returncode == 0 and os.path.isfile(classification_file):
                with open(classification_file, "r", encoding="utf-8") as classification_file_handle:
                    scene_classification_summary = json.load(classification_file_handle)
            else:
                scene_classification_summary["status"] = "failed"
                scene_classification_summary["note"] = (
                    "Classifier did not complete successfully."
                )
                scene_classification_summary["worker_warning"] = (
                    classifier_process.stderr[-2000:]
                    if classifier_process.stderr
                    else "No classifier error details were provided."
                )

        except subprocess.TimeoutExpired:
            scene_classification_summary["status"] = "timeout"
            scene_classification_summary["note"] = (
                "Scene classification exceeded its time limit."
            )

        except Exception as classification_error:
            scene_classification_summary["status"] = "failed"
            scene_classification_summary["error"] = str(classification_error)

    elif not os.path.isfile(classifier_worker):
        scene_classification_summary["note"] = (
            "Scene classifier script is missing."
        )

    elif visual_analysis_summary.get("status") not in ("completed", "partial"):
        scene_classification_summary["note"] = (
            "Scene classification skipped because visual captions are unavailable."
        )

    # Attach nearby visual observations as unverified context only.
    # This must never change edit timestamps, confidence, or approval.
    visual_context_window_seconds = 2.0
    visual_frames = visual_analysis_summary.get("results", [])
    classified_frames = scene_classification_summary.get("results", [])

    classification_lookup = {
        (
            item.get("candidate_id"),
            item.get("frame_label"),
            item.get("timestamp_seconds"),
        ): item
        for item in classified_frames
        if isinstance(item, dict)
    }

    for suggestion in suggestions:
        start = suggestion["from_s"]
        end = suggestion["to_s"]
        matched_frames = []

        for frame in visual_frames:
            if not isinstance(frame, dict):
                continue

            timestamp = frame.get("timestamp_seconds")
            if not isinstance(timestamp, (int, float)):
                continue

            distance = (
                0.0 if start <= timestamp <= end
                else start - timestamp if timestamp < start
                else timestamp - end
            )

            if distance > visual_context_window_seconds:
                continue

            key = (
                frame.get("candidate_id"),
                frame.get("frame_label"),
                timestamp,
            )
            classification = classification_lookup.get(key, {})

            matched_frames.append({
                "candidate_id": frame.get("candidate_id"),
                "frame_label": frame.get("frame_label"),
                "timestamp_seconds": timestamp,
                "distance_from_edit_seconds": round(distance, 3),
                "caption": frame.get("caption", ""),
                "primary_category": classification.get(
                    "primary_category", "unknown"
                ),
                "scene_tags": classification.get("scene_tags", []),
                "classification_confidence": classification.get(
                    "classification_confidence", "none"
                ),
                "review_status": "pending",
                "visually_verified": False,
            })

        matched_frames.sort(
            key=lambda item: (
                item["distance_from_edit_seconds"],
                item["timestamp_seconds"],
            )
        )

        suggestion["visual_context"] = {
            "status": "context_only" if matched_frames else "unavailable",
            "matching_window_seconds": visual_context_window_seconds,
            "frames": matched_frames,
            "visually_verified": False,
            "note": (
                "Nearby machine-generated captions and heuristic labels "
                "are unverified context, not proof that this edit is safe."
            ),
        }

    prompt_analysis = analyze_prompt_intent(prompt)

    reference_recommendations = []

    for reference in selected_references:
        profile = reference.get("style_profile") or {}
        video = profile.get("video") or {}
        observations = profile.get("visual_observations") or {}
        caption = observations.get("caption_analysis") or {}

        name = reference.get("original_name", "Reference video")

        width = video.get("width")
        height = video.get("height")
        fps = video.get("frame_rate")
        aspect_ratio = video.get("aspect_ratio")

        if aspect_ratio or width or height or fps:
            reference_recommendations.append({
                "reference": name,
                "title": "Video format",
                "detail": (
                    f"Reference format: {aspect_ratio or 'unknown'}, "
                    f"{width or '?'}x{height or '?'}, "
                    f"{fps or 'unknown'} FPS. "
                    "Consider this format when choosing the intended output."
                ),
            })

        frame_count = caption.get("frame_count", 0)
        detected_count = caption.get("detected_text_count", 0)
        repeated_text = caption.get("repeated_text") or []

        if frame_count and frame_count < 20:
            text_detail = (
                f"Only {detected_count} on-screen text detections were "
                f"found across {frame_count} sampled frames. "
                "There is too little evidence to infer a reliable text style."
            )
        elif frame_count:
            text_detail = (
                f"{detected_count} on-screen text detections were found "
                f"across {frame_count} sampled frames, with "
                f"{len(repeated_text)} repeated-text groups. "
                "Consider readable on-screen text, but these detections "
                "do not prove that the text is subtitles."
            )
        else:
            text_detail = "No usable on-screen text measurements were found."

        reference_recommendations.append({
            "reference": name,
            "title": "On-screen text observations",
            "detail": text_detail,
        })

    return {
        "job_id": job_id,
        "summary": plan.get("summary", {}),
        "suggestions": suggestions,
        "scene_analysis": scene_analysis_summary,
        "visual_analysis": visual_analysis_summary,
        "scene_classification": scene_classification_summary,
        "reference_recommendations": reference_recommendations,
        "creative_brief": creative_brief,
        "prompt_analysis": prompt_analysis,
        "message": (
            "Preview plan created. The creative brief and selected references "
            "were saved with this project. Suggested cuts remain review-only; "
            "natural-language instructions are recorded but are not yet "
            "automatically translated into timeline operations. No video was rendered."
        ),
    }






@app.post("/jobs/{job_id}/editing-plan/approve")
def save_approved_edits(job_id: str, request: ApprovedEditsRequest):
    job = get_or_restore_job(job_id)

    if not job:
        raise HTTPException(status_code=404, detail="Transcription job not found")

    if job.get("status") != "completed":
        raise HTTPException(status_code=400, detail="Transcription is not completed")

    work_path = job.get("work_path")

    if not work_path or not os.path.isdir(work_path):
        raise HTTPException(status_code=404, detail="Project folder not found")

    plan_path = os.path.join(work_path, "cut_plan.json")

    if not os.path.isfile(plan_path):
        raise HTTPException(status_code=404, detail="Editing plan not found")

    try:
        with open(plan_path, "r", encoding="utf-8") as file:
            plan = json.load(file)
    except (OSError, json.JSONDecodeError):
        raise HTTPException(status_code=500, detail="Could not read editing plan")

    removed = plan.get("removed", [])

    if not isinstance(removed, list):
        raise HTTPException(status_code=500, detail="Invalid editing plan format")

    # Use the source duration recorded by the dry-run plan when available.
    # Older plans without this field remain backward compatible.
    source_duration = None
    plan_summary = plan.get("summary", {})
    if isinstance(plan_summary, dict):
        raw_duration = plan_summary.get("original_seconds")
        try:
            parsed_duration = float(raw_duration)
            if math.isfinite(parsed_duration) and parsed_duration > 0:
                source_duration = parsed_duration
        except (TypeError, ValueError, OverflowError):
            source_duration = None

    decisions_by_id = {}

    # Backward compatibility with the existing frontend.
    for item_id in request.approved_ids:
        if item_id in decisions_by_id:
            continue

        decisions_by_id[item_id] = {
            "id": item_id,
            "status": "approved",
            "from_s": None,
            "to_s": None,
        }

    # New individual decisions take precedence over legacy approvals.
    for decision in request.decisions:
        decisions_by_id[decision.id] = decision.model_dump()

    decisions = []
    approved = []

    for item_id, decision in sorted(decisions_by_id.items()):
        if item_id < 0 or item_id >= len(removed):
            raise HTTPException(status_code=400, detail="Invalid suggestion ID")

        original = removed[item_id]

        if not isinstance(original, (list, tuple)) or len(original) < 3:
            raise HTTPException(status_code=400, detail="Invalid suggestion data")

        status = decision["status"]

        try:
            original_start = float(original[0])
            original_end = float(original[1])
        except (TypeError, ValueError, IndexError, OverflowError):
            raise HTTPException(status_code=400, detail="Invalid original timestamps")

        if not math.isfinite(original_start) or not math.isfinite(original_end):
            raise HTTPException(status_code=400, detail="Original timestamps must be finite")

        if original_start < 0 or original_end <= original_start:
            raise HTTPException(status_code=400, detail="Invalid original timestamp range")
        if source_duration is not None and original_end > source_duration + 0.05:
            raise HTTPException(
                status_code=400,
                detail="Original suggestion extends beyond the source video duration"
            )

        start = original_start
        end = original_end

        if status == "modified":
            if decision["from_s"] is None or decision["to_s"] is None:
                raise HTTPException(
                    status_code=400,
                    detail="Modified decisions require both timestamps"
                )

            try:
                start = float(decision["from_s"])
                end = float(decision["to_s"])
            except (TypeError, ValueError, OverflowError):
                raise HTTPException(status_code=400, detail="Modified timestamps must be numbers")

        if status in ("approved", "modified"):
            if (
                not math.isfinite(start)
                or not math.isfinite(end)
                or start < 0
                or end <= start
                or (source_duration is not None and end > source_duration + 0.05)
            ):
                raise HTTPException(
                    status_code=400,
                    detail="Invalid editing decision timestamps"
                )

            approved.append({
                "id": item_id,
                "from_s": start,
                "to_s": end,
                "reason": str(original[2]),
                "text": str(original[3]) if len(original) > 3 else "",
                "decision_status": status,
            })

        decisions.append({
            "id": item_id,
            "status": status,
            "from_s": start,
            "to_s": end,
            "original_from_s": original_start,
            "original_to_s": original_end,
        })

    save_path = os.path.join(work_path, "approved_edits.json")

    data = {
        "job_id": job_id,
        "approved_count": len(approved),
        "approved_edits": approved,
        "decisions": decisions,
        "rendered": False,
    }

    try:
        with open(save_path, "w", encoding="utf-8") as file:
            json.dump(data, file, indent=2, ensure_ascii=False)
    except OSError:
        raise HTTPException(status_code=500, detail="Could not save approved edits")

    return {
        "message": "Editing decisions saved successfully.",
        "approved_count": len(approved),
        "decision_count": len(decisions),
        "rendered": False,
    }



PREMIERE_TICKS_PER_SECOND = 254016000000
PREMIERE_MAX_TIMELINE_SEGMENTS = 500


def _load_premiere_review(job_id):
    """Load a completed job and its saved review decisions; never infer approvals."""
    try:
        normalized_id = str(uuid.UUID(job_id))
    except (ValueError, TypeError, AttributeError):
        raise HTTPException(status_code=400, detail="Invalid job ID")

    if normalized_id != job_id:
        raise HTTPException(status_code=400, detail="Job ID must be a normalized UUID")

    job = get_or_restore_job(job_id)
    if not job or job.get("status") != "completed":
        raise HTTPException(status_code=404, detail="Completed transcription job not found")

    work_path = os.path.realpath(job.get("work_path") or "")
    expected_root = os.path.realpath(os.path.join(PROJECTS_DIR, "transcriptions"))
    try:
        if os.path.normcase(os.path.commonpath([work_path, expected_root])) != os.path.normcase(expected_root):
            raise HTTPException(status_code=400, detail="Job workspace is outside the transcription directory")
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid job workspace")

    approved_path = os.path.join(work_path, "approved_edits.json")
    plan_path = os.path.join(work_path, "cut_plan.json")
    if not os.path.isfile(approved_path):
        raise HTTPException(status_code=409, detail="Save your editing decisions in CreatorStudio AI first")
    if not os.path.isfile(plan_path):
        raise HTTPException(status_code=404, detail="Editing plan file not found")

    try:
        with open(approved_path, "r", encoding="utf-8") as handle:
            approved_data = json.load(handle)
        with open(plan_path, "r", encoding="utf-8") as handle:
            plan_data = json.load(handle)
    except (OSError, json.JSONDecodeError, TypeError):
        raise HTTPException(status_code=500, detail="Could not read saved editing decisions")

    if not isinstance(approved_data, dict) or not isinstance(plan_data, dict):
        raise HTTPException(status_code=500, detail="Saved editing plan has an invalid format")

    removed = plan_data.get("removed", [])
    decisions = approved_data.get("decisions", [])
    approved_edits = approved_data.get("approved_edits", [])
    if not isinstance(removed, list) or not isinstance(decisions, list) or not isinstance(approved_edits, list):
        raise HTTPException(status_code=500, detail="Saved editing plan has an invalid format")

    total_suggestions = len(removed)
    decisions_by_id = {}
    for decision in decisions:
        if not isinstance(decision, dict):
            raise HTTPException(status_code=500, detail="Invalid saved review decision")
        decision_id = decision.get("id")
        if not isinstance(decision_id, int) or decision_id < 0 or decision_id >= total_suggestions:
            raise HTTPException(status_code=500, detail="Saved review contains an invalid suggestion ID")
        if decision_id in decisions_by_id:
            raise HTTPException(status_code=500, detail="Saved review contains duplicate suggestion decisions")
        if decision.get("status") not in ("approved", "rejected", "modified"):
            raise HTTPException(status_code=500, detail="Saved review contains an invalid decision status")
        decisions_by_id[decision_id] = decision

    pending_count = total_suggestions - len(decisions_by_id)
    for edit in approved_edits:
        if not isinstance(edit, dict):
            raise HTTPException(status_code=500, detail="Invalid approved edit entry")
        edit_id = edit.get("id")
        if edit_id not in decisions_by_id or decisions_by_id[edit_id].get("status") not in ("approved", "modified"):
            raise HTTPException(status_code=500, detail="An edit is present without an approved review decision")

    filename = job.get("filename", "")
    if not filename or os.path.basename(filename) != filename:
        raise HTTPException(status_code=400, detail="Invalid source filename")

    source_path = os.path.realpath(os.path.join(MEDIA_DIR, filename))
    media_root = os.path.realpath(MEDIA_DIR)
    try:
        if os.path.normcase(os.path.commonpath([source_path, media_root])) != os.path.normcase(media_root):
            raise HTTPException(status_code=400, detail="Source media path is outside the media directory")
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid source media path")
    if not os.path.isfile(source_path):
        raise HTTPException(status_code=404, detail="Original source media is missing")

    return {
        "job": job,
        "work_path": work_path,
        "source_path": source_path,
        "source_filename": filename,
        "approved_edits": approved_edits,
        "total_suggestions": total_suggestions,
        "reviewed_count": len(decisions_by_id),
        "pending_count": pending_count,
    }


@app.get("/premiere/approved-jobs")
def list_premiere_approved_jobs():
    """Expose completed local jobs with saved review decisions to the CEP panel."""
    transcriptions_dir = os.path.join(PROJECTS_DIR, "transcriptions")
    if not os.path.isdir(transcriptions_dir):
        return {"jobs": []}

    results = []
    try:
        entries = list(os.scandir(transcriptions_dir))
    except OSError:
        raise HTTPException(status_code=500, detail="Could not inspect transcription projects")

    for entry in entries:
        if not entry.is_dir():
            continue
        job_id = entry.name
        try:
            if str(uuid.UUID(job_id)) != job_id:
                continue
        except (ValueError, TypeError, AttributeError):
            continue

        try:
            job = get_or_restore_job(job_id)
            if not job or job.get("status") != "completed":
                continue

            approval_path = os.path.join(entry.path, "approved_edits.json")
            plan_path = os.path.join(entry.path, "cut_plan.json")
            if not os.path.isfile(approval_path) or not os.path.isfile(plan_path):
                continue

            with open(approval_path, "r", encoding="utf-8") as handle:
                approval = json.load(handle)
            with open(plan_path, "r", encoding="utf-8") as handle:
                plan = json.load(handle)
            if not isinstance(approval, dict) or not isinstance(plan, dict):
                continue

            decisions = approval.get("decisions", [])
            suggestions = plan.get("removed", [])
            approved = approval.get("approved_edits", [])
            if not isinstance(decisions, list) or not isinstance(suggestions, list) or not isinstance(approved, list):
                continue

            filename = job.get("filename", "")
            source_path = os.path.join(MEDIA_DIR, filename)
            if not filename or os.path.basename(filename) != filename or not os.path.isfile(source_path):
                continue

            results.append({
                "job_id": job_id,
                "source_filename": filename,
                "approved_count": len(approved),
                "reviewed_count": len(decisions),
                "total_suggestions": len(suggestions),
                "pending_count": max(0, len(suggestions) - len(decisions)),
                "saved_at": os.path.getmtime(approval_path),
            })
        except (OSError, json.JSONDecodeError, TypeError, ValueError):
            continue

    results.sort(key=lambda item: item["saved_at"], reverse=True)
    return {"jobs": results}


@app.post("/premiere/execution-history")
def append_premiere_execution_history(request: PremiereExecutionHistoryRequest):
    """Append a bounded local audit event for a Premiere timeline build attempt."""
    try:
        job_id = str(uuid.UUID(request.job_id))
        run_id = str(uuid.UUID(request.run_id))
    except (ValueError, TypeError, AttributeError):
        raise HTTPException(status_code=400, detail="Invalid job or execution run identifier")
    if job_id != request.job_id or run_id != request.run_id:
        raise HTTPException(status_code=400, detail="Identifiers must be canonical UUIDs")
    if request.created_segments < 0 or request.created_segments > 500:
        raise HTTPException(status_code=400, detail="Created segment count is outside the supported range")
    event = {
        "job_id": job_id, "run_id": run_id, "status": request.status,
        "sequence_name": request.sequence_name[:240],
        "created_segments": request.created_segments,
        "track_summary": request.track_summary[:500],
        "message": request.message[:2000],
        "recorded_at": datetime.now(timezone.utc).isoformat(),
    }
    path = os.path.join(PREMIERE_HISTORY_DIR, job_id + ".json")
    with premiere_history_lock:
        try:
            if os.path.isfile(path):
                with open(path, "r", encoding="utf-8") as handle:
                    events = json.load(handle)
                if not isinstance(events, list):
                    events = []
            else:
                events = []
            events = (events + [event])[-200:]
            temporary = path + "." + str(uuid.uuid4()) + ".tmp"
            with open(temporary, "w", encoding="utf-8") as handle:
                json.dump(events, handle, ensure_ascii=False, indent=2)
            os.replace(temporary, path)
        except (OSError, json.JSONDecodeError, TypeError) as error:
            raise HTTPException(status_code=500, detail="Could not persist Premiere execution history") from error
    return {"saved": True, "event": event}


@app.get("/premiere/execution-history/{job_id}")
def get_premiere_execution_history(job_id: str):
    """Return recent execution events for one validated editing job."""
    try:
        normalized = str(uuid.UUID(job_id))
    except (ValueError, TypeError, AttributeError):
        raise HTTPException(status_code=400, detail="Invalid job identifier")
    if normalized != job_id:
        raise HTTPException(status_code=400, detail="Job identifier must be canonical")
    path = os.path.join(PREMIERE_HISTORY_DIR, job_id + ".json")
    with premiere_history_lock:
        if not os.path.isfile(path):
            return {"job_id": job_id, "events": []}
        try:
            with open(path, "r", encoding="utf-8") as handle:
                events = json.load(handle)
        except (OSError, json.JSONDecodeError):
            raise HTTPException(status_code=500, detail="Could not read Premiere execution history")
    if not isinstance(events, list):
        raise HTTPException(status_code=500, detail="Execution history has an invalid format")
    return {"job_id": job_id, "events": events[-200:]}


@app.get("/premiere/jobs/{job_id}/manifest")
def get_premiere_timeline_manifest(job_id: str):
    """Return frame-aligned kept ranges from a fully reviewed saved approval file."""
    review = _load_premiere_review(job_id)

    if review["pending_count"] > 0:
        raise HTTPException(
            status_code=409,
            detail=f"{review['pending_count']} editing suggestions are still awaiting a decision. Review every suggestion before building a Premiere timeline.",
        )

    try:
        probe = subprocess.run(
            [
                "ffprobe", "-v", "error",
                "-show_format", "-show_streams",
                "-of", "json",
                review["source_path"],
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
        )
    except subprocess.TimeoutExpired:
        raise HTTPException(status_code=504, detail="Source-video inspection timed out")

    if probe.returncode != 0:
        raise HTTPException(status_code=422, detail="Could not inspect source video for Premiere timeline")

    try:
        metadata = json.loads(probe.stdout)
        video_stream = next(
            stream for stream in metadata.get("streams", [])
            if stream.get("codec_type") == "video"
        )
        duration_seconds = float(metadata["format"]["duration"])
        rate_text = video_stream.get("avg_frame_rate") or video_stream.get("r_frame_rate")
        frame_rate = Fraction(rate_text)
        if duration_seconds <= 0 or frame_rate <= 0:
            raise ValueError("Invalid duration or frame rate")
        duration_frames = int(round(duration_seconds * float(frame_rate)))
        width = int(video_stream["width"])
        height = int(video_stream["height"])
        has_audio = any(
            stream.get("codec_type") == "audio"
            for stream in metadata.get("streams", [])
        )
    except (KeyError, ValueError, TypeError, StopIteration, ZeroDivisionError, OverflowError):
        raise HTTPException(status_code=422, detail="Source video metadata is incomplete or invalid")

    merged_cuts = []
    for edit in review["approved_edits"]:
        try:
            start = float(edit["from_s"])
            end = float(edit["to_s"])
        except (KeyError, TypeError, ValueError, OverflowError):
            raise HTTPException(status_code=422, detail="Invalid approved edit timestamps")

        if not math.isfinite(start) or not math.isfinite(end):
            raise HTTPException(status_code=422, detail="Approved edit timestamps must be finite")
        if start < 0 or end <= start or end > duration_seconds + (1.0 / float(frame_rate)):
            raise HTTPException(status_code=422, detail="Approved edit range is outside the source duration")

        start_frame = max(0, int(round(start * float(frame_rate))))
        end_frame = min(duration_frames, int(round(end * float(frame_rate))))
        if end_frame > start_frame:
            merged_cuts.append((start_frame, end_frame))

    merged_cuts.sort(key=lambda item: (item[0], item[1]))
    union_cuts = []
    for start_frame, end_frame in merged_cuts:
        if union_cuts and start_frame <= union_cuts[-1][1]:
            union_cuts[-1] = (union_cuts[-1][0], max(union_cuts[-1][1], end_frame))
        else:
            union_cuts.append((start_frame, end_frame))

    kept_frame_ranges = []
    cursor = 0
    for start_frame, end_frame in union_cuts:
        if start_frame > cursor:
            kept_frame_ranges.append((cursor, start_frame))
        cursor = max(cursor, end_frame)
    if cursor < duration_frames:
        kept_frame_ranges.append((cursor, duration_frames))

    kept_frame_ranges = [
        (start_frame, end_frame)
        for start_frame, end_frame in kept_frame_ranges
        if end_frame > start_frame
    ]
    if not kept_frame_ranges:
        raise HTTPException(status_code=422, detail="Approved decisions would remove all source footage")
    if len(kept_frame_ranges) > PREMIERE_MAX_TIMELINE_SEGMENTS:
        raise HTTPException(
            status_code=422,
            detail=f"The approved edit creates more than {PREMIERE_MAX_TIMELINE_SEGMENTS} timeline segments. Reduce the number of cuts before sending it to Premiere.",
        )

    ranges = []
    for index, (start_frame, end_frame) in enumerate(kept_frame_ranges, start=1):
        start_ticks = round(Fraction(
            start_frame * PREMIERE_TICKS_PER_SECOND * frame_rate.denominator,
            frame_rate.numerator,
        ))
        end_ticks = round(Fraction(
            end_frame * PREMIERE_TICKS_PER_SECOND * frame_rate.denominator,
            frame_rate.numerator,
        ))
        ranges.append({
            "index": index,
            "start_frame": start_frame,
            "end_frame": end_frame,
            "start_seconds": round(start_frame / float(frame_rate), 6),
            "end_seconds": round(end_frame / float(frame_rate), 6),
            "start_ticks": str(start_ticks),
            "end_ticks": str(end_ticks),
        })

    kept_duration = sum(
        end_frame - start_frame
        for start_frame, end_frame in kept_frame_ranges
    ) / float(frame_rate)

    return {
        "job_id": job_id,
        "source_filename": review["source_filename"],
        "source_path": review["source_path"],
        "source_duration_seconds": duration_seconds,
        "width": width,
        "height": height,
        "frame_rate": float(frame_rate),
        "frame_rate_num": frame_rate.numerator,
        "frame_rate_den": frame_rate.denominator,
        "has_audio": has_audio,
        "approved_count": len(review["approved_edits"]),
        "reviewed_count": review["reviewed_count"],
        "total_suggestions": review["total_suggestions"],
        "pending_count": review["pending_count"],
        "kept_duration_seconds": round(kept_duration, 3),
        "sequence_name": "CreatorStudio AI - " + job_id[:8],
        "kept_ranges": ranges,
        "rendered": False,
    }


@app.post("/jobs/{job_id}/premiere-export")
def export_premiere_xml(job_id: str, request: PremiereExportRequest):

    with jobs_lock:
        job = jobs.get(job_id)

    if not job:
        raise HTTPException(status_code=404, detail="Transcription job not found")

    if job.get("status") != "completed":
        raise HTTPException(status_code=400, detail="Transcription is not completed")

    filename = job.get("filename")

    if not filename or os.path.basename(filename) != filename:
        raise HTTPException(status_code=400, detail="Invalid video filename")

    video_path = os.path.join(MEDIA_DIR, filename)

    if not os.path.isfile(video_path):
        raise HTTPException(status_code=404, detail="Original video not found")

    work_path = job.get("work_path")

    if not work_path or not os.path.isdir(work_path):
        raise HTTPException(status_code=404, detail="Project folder not found")

    approved_path = os.path.join(work_path, "approved_edits.json")

    if not os.path.isfile(approved_path):
        raise HTTPException(status_code=404, detail="Save approved edits first")

    try:
        with open(approved_path, "r", encoding="utf-8") as file:
            approved_data = json.load(file)
    except (OSError, json.JSONDecodeError):
        raise HTTPException(status_code=500, detail="Could not read approved edits")

    probe = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-show_format", "-show_streams",
            "-of", "json", video_path
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )

    if probe.returncode != 0:
        raise HTTPException(
            status_code=500,
            detail="Could not inspect original video"
        )

    try:
        metadata = json.loads(probe.stdout)

        video_stream = next(
            stream for stream in metadata["streams"]
            if stream.get("codec_type") == "video"
        )

        audio_stream = next(
            (
                stream for stream in metadata["streams"]
                if stream.get("codec_type") == "audio"
            ),
            None
        )

        duration = float(metadata["format"]["duration"])

        width = int(video_stream["width"])
        height = int(video_stream["height"])

        sequence_sizes = {
            "source": (width, height),
            "vertical": (1080, 1920),
            "landscape": (1920, 1080),
            "square": (1080, 1080),
        }

        sequence_width, sequence_height = sequence_sizes[
            request.sequence_format
        ]
        rate_text = (
            video_stream.get("avg_frame_rate")
            or video_stream.get("r_frame_rate")
        )
        numerator, denominator = map(int, rate_text.split("/"))
        if denominator == 0:
            raise ValueError("Invalid video frame rate")
        fps = numerator / denominator

        audio_channels = (
            int(audio_stream.get("channels", 2))
            if audio_stream else 0
        )

        audio_sample_rate = (
            int(audio_stream.get("sample_rate", 48000))
            if audio_stream else 0
        )

        audio_depth_text = (
            (audio_stream.get("bits_per_raw_sample") or
             audio_stream.get("bits_per_sample") or "16")
            if audio_stream else "16"
        )
        audio_depth = (
            int(audio_depth_text)
            if str(audio_depth_text).isdigit()
            else 16
        )

        if duration <= 0 or fps <= 0:
            raise ValueError("Invalid video timing")

    except (KeyError, ValueError, TypeError, StopIteration, ZeroDivisionError):
        raise HTTPException(
            status_code=422,
            detail="Invalid video metadata"
        )

    approved = approved_data.get("approved_edits", [])

    cuts = []

    for item in approved:
        start = float(item["from_s"])
        end = float(item["to_s"])

        if start < 0 or end <= start or end > duration:
            raise HTTPException(status_code=422, detail="Invalid approved cut range")

        cuts.append((start, end))

    cuts.sort()

    merged_cuts = []

    for start, end in cuts:
        if merged_cuts and start <= merged_cuts[-1][1]:
            merged_cuts[-1] = (
                merged_cuts[-1][0],
                max(merged_cuts[-1][1], end),
            )
        else:
            merged_cuts.append((start, end))

    kept_ranges = []
    cursor = 0.0

    for start, end in merged_cuts:
        if start > cursor:
            kept_ranges.append((cursor, start))
        cursor = max(cursor, end)

    if cursor < duration:
        kept_ranges.append((cursor, duration))

    # Remove segments that are shorter than one video frame.
    kept_ranges = [
        (start, end)
        for start, end in kept_ranges
        if round((end - start) * fps) > 0
    ]

    if not kept_ranges:
        raise HTTPException(status_code=422, detail="No footage remains")

    root = ET.Element("xmeml", {"version": "5"})
    sequence = ET.SubElement(root, "sequence", {"id": "sequence-1"})

    ET.SubElement(sequence, "name").text = "CreatorStudio AI - Approved Edit"

    rate = ET.SubElement(sequence, "rate")
    ET.SubElement(rate, "timebase").text = str(round(fps))
    ET.SubElement(rate, "ntsc").text = "FALSE"

    total_frames = round(sum(end - start for start, end in kept_ranges) * fps)

    ET.SubElement(sequence, "duration").text = str(total_frames)

    media = ET.SubElement(sequence, "media")
    video = ET.SubElement(media, "video")

    sequence_format = ET.SubElement(video, "format")
    sequence_sample = ET.SubElement(
        sequence_format, "samplecharacteristics"
    )

    sequence_rate = ET.SubElement(sequence_sample, "rate")
    ET.SubElement(sequence_rate, "timebase").text = str(round(fps))
    ET.SubElement(sequence_rate, "ntsc").text = "FALSE"

    ET.SubElement(sequence_sample, "width").text = str(sequence_width)
    ET.SubElement(sequence_sample, "height").text = str(sequence_height)
    ET.SubElement(sequence_sample, "pixelaspectratio").text = "square"
    ET.SubElement(sequence_sample, "fielddominance").text = "none"

    track = ET.SubElement(video, "track")

    source_url = "file:///" + video_path.replace("\\", "/")

    timeline_cursor = 0

    for index, (start, end) in enumerate(kept_ranges):
        clip_frames = round((end - start) * fps)

        clip = ET.SubElement(track, "clipitem", {"id": f"clip-{index + 1}"})
        ET.SubElement(clip, "name").text = filename
        ET.SubElement(clip, "duration").text = str(clip_frames)
        ET.SubElement(clip, "start").text = str(timeline_cursor)
        ET.SubElement(clip, "end").text = str(timeline_cursor + clip_frames)
        ET.SubElement(clip, "in").text = str(round(start * fps))
        ET.SubElement(clip, "out").text = str(round(end * fps))

        clip_rate = ET.SubElement(clip, "rate")
        ET.SubElement(clip_rate, "timebase").text = str(round(fps))
        ET.SubElement(clip_rate, "ntsc").text = "FALSE"

        file_element = ET.SubElement(clip, "file", {"id": "source-1"})
        ET.SubElement(file_element, "name").text = filename
        ET.SubElement(file_element, "pathurl").text = source_url

        file_rate = ET.SubElement(file_element, "rate")
        ET.SubElement(file_rate, "timebase").text = str(round(fps))
        ET.SubElement(file_rate, "ntsc").text = "FALSE"

        file_media = ET.SubElement(file_element, "media")
        file_video = ET.SubElement(file_media, "video")
        sample = ET.SubElement(file_video, "samplecharacteristics")
        ET.SubElement(sample, "width").text = str(width)
        ET.SubElement(sample, "height").text = str(height)

        ET.SubElement(clip, "enabled").text = "TRUE"
        ET.SubElement(clip, "anamorphic").text = "FALSE"
        ET.SubElement(clip, "pixelaspectratio").text = "square"
        ET.SubElement(clip, "fielddominance").text = "none"

        # Automatically scale video using the selected Fit or Fill mode.
        if request.scale_mode == "fill":
            scale = max(
                sequence_width / width,
                sequence_height / height
            ) * 100.0
        else:
            scale = min(
                sequence_width / width,
                sequence_height / height
            ) * 100.0

        filter_element = ET.SubElement(clip, "filter")
        effect = ET.SubElement(filter_element, "effect")
        ET.SubElement(effect, "name").text = "Basic Motion"
        ET.SubElement(effect, "effectid").text = "basic"
        ET.SubElement(effect, "effectcategory").text = "motion"

        parameter = ET.SubElement(effect, "parameter")
        ET.SubElement(parameter, "parameterid").text = "scale"
        ET.SubElement(parameter, "name").text = "Scale"
        ET.SubElement(parameter, "value").text = f"{scale:.4f}"

        timeline_cursor += clip_frames

    # Add a synchronized audio track when the source contains audio.
    if audio_stream and audio_channels > 0:
        audio = ET.SubElement(media, "audio")
        ET.SubElement(audio, "numOutputChannels").text = str(audio_channels)
        audio_track = ET.SubElement(audio, "track")
        audio_timeline_cursor = 0

        for index, (start, end) in enumerate(kept_ranges):
            clip_frames = round((end - start) * fps)
            audio_clip = ET.SubElement(
                audio_track,
                "clipitem",
                {"id": f"audio-clip-{index + 1}"}
            )
            ET.SubElement(audio_clip, "name").text = filename
            ET.SubElement(audio_clip, "duration").text = str(clip_frames)
            ET.SubElement(audio_clip, "start").text = str(audio_timeline_cursor)
            ET.SubElement(audio_clip, "end").text = str(
                audio_timeline_cursor + clip_frames
            )
            ET.SubElement(audio_clip, "in").text = str(round(start * fps))
            ET.SubElement(audio_clip, "out").text = str(round(end * fps))

            audio_clip_rate = ET.SubElement(audio_clip, "rate")
            ET.SubElement(audio_clip_rate, "timebase").text = str(round(fps))
            ET.SubElement(audio_clip_rate, "ntsc").text = "FALSE"

            source_track = ET.SubElement(audio_clip, "sourcetrack")
            ET.SubElement(source_track, "mediatype").text = "audio"
            ET.SubElement(source_track, "trackindex").text = "1"

            audio_file = ET.SubElement(
                audio_clip, "file", {"id": "source-audio-1"}
            )
            ET.SubElement(audio_file, "name").text = filename
            ET.SubElement(audio_file, "pathurl").text = source_url

            audio_file_rate = ET.SubElement(audio_file, "rate")
            ET.SubElement(audio_file_rate, "timebase").text = str(round(fps))
            ET.SubElement(audio_file_rate, "ntsc").text = "FALSE"

            audio_file_media = ET.SubElement(audio_file, "media")
            file_audio = ET.SubElement(audio_file_media, "audio")
            audio_sample = ET.SubElement(
                file_audio, "samplecharacteristics"
            )
            ET.SubElement(audio_sample, "depth").text = str(audio_depth)
            ET.SubElement(audio_sample, "samplerate").text = str(
                audio_sample_rate
            )
            ET.SubElement(file_audio, "channelcount").text = str(
                audio_channels
            )

            ET.SubElement(audio_clip, "enabled").text = "TRUE"
            audio_timeline_cursor += clip_frames

    xml_path = os.path.join(work_path, "premiere_edit.xml")

    try:
        tree = ET.ElementTree(root)
        ET.indent(tree, space="  ")
        tree.write(xml_path, encoding="utf-8", xml_declaration=True)
    except OSError:
        raise HTTPException(status_code=500, detail="Could not create Premiere XML")

    return {
        "message": "Premiere XML timeline created.",
        "filename": "premiere_edit.xml",
        "clip_count": len(kept_ranges),
        "duration_seconds": round(total_frames / fps, 3),
        "width": width,
        "height": height,
        "frame_rate": fps,
        "rendered": False,
    }



@app.post("/jobs/{job_id}/restore")
def restore_job(job_id: str):

    if not job_id.replace("-", "").isalnum():
        raise HTTPException(status_code=400, detail="Invalid job ID")

    work_path = os.path.join(PROJECTS_DIR, "transcriptions", job_id)

    edit_path = os.path.join(work_path, "edit.json")
    approved_path = os.path.join(work_path, "approved_edits.json")
    transcript_path = os.path.join(work_path, "transcript.json")

    if not os.path.isfile(edit_path):
        raise HTTPException(status_code=404, detail="Saved project not found")

    if not os.path.isfile(approved_path):
        raise HTTPException(status_code=404, detail="Approved edits not found")

    if not os.path.isfile(transcript_path):
        raise HTTPException(status_code=404, detail="Transcript not found")

    try:
        with open(edit_path, "r", encoding="utf-8") as file:
            edit_data = json.load(file)

        with open(approved_path, "r", encoding="utf-8") as file:
            approved_data = json.load(file)

    except (OSError, json.JSONDecodeError):
        raise HTTPException(status_code=500, detail="Could not read saved project")

    if approved_data.get("job_id") != job_id:
        raise HTTPException(status_code=400, detail="Project ID mismatch")

    source_path = edit_data.get("source")

    if not source_path or not os.path.isfile(source_path):
        raise HTTPException(status_code=404, detail="Original video not found")

    filename = os.path.basename(source_path)

    with jobs_lock:
        jobs[job_id] = {
            "job_id": job_id,
            "filename": filename,
            "status": "completed",
            "message": "Saved project restored",
            "language": edit_data.get("language", "en"),
            "model": edit_data.get("whisper_model", "small.en"),
            "transcript_available": True,
            "work_path": work_path,
        }

    return {
        "message": "Saved project restored successfully",
        "job_id": job_id,
        "filename": filename,
        "approved_count": approved_data.get("approved_count", 0),
    }


@app.post("/jobs/{job_id}/render")
def render_approved_video(job_id: str):
    job = get_or_restore_job(job_id)

    if not job:
        raise HTTPException(status_code=404, detail="Transcription job not found")

    if job.get("status") != "completed":
        raise HTTPException(status_code=400, detail="Transcription is not completed")

    filename = job.get("filename")

    if not filename or os.path.basename(filename) != filename:
        raise HTTPException(status_code=400, detail="Invalid video filename")

    video_path = os.path.join(MEDIA_DIR, filename)

    if not os.path.isfile(video_path):
        raise HTTPException(status_code=404, detail="Original video not found")

    work_path = job.get("work_path")

    if not work_path or not os.path.isdir(work_path):
        raise HTTPException(status_code=404, detail="Project folder not found")

    approved_path = os.path.join(work_path, "approved_edits.json")

    if not os.path.isfile(approved_path):
        raise HTTPException(status_code=404, detail="Approve editing decisions first")

    try:
        with open(approved_path, "r", encoding="utf-8") as file:
            approved_data = json.load(file)
    except (OSError, json.JSONDecodeError):
        raise HTTPException(status_code=500, detail="Could not read approved edits")

    if approved_data.get("job_id") != job_id:
        raise HTTPException(status_code=400, detail="Approved edits do not match this job")

    approved_edits = approved_data.get("approved_edits")

    if not isinstance(approved_edits, list):
        raise HTTPException(status_code=400, detail="Invalid approved edits format")

    if not approved_edits:
        raise HTTPException(status_code=400, detail="No approved edits to render")

    probe = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-show_format", "-show_streams",
            "-of", "json", video_path
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
    )

    if probe.returncode != 0:
        raise HTTPException(status_code=500, detail="Could not inspect original video")

    try:
        metadata = json.loads(probe.stdout)
        video_stream = next(
            stream for stream in metadata["streams"]
            if stream.get("codec_type") == "video"
        )
        duration = float(metadata["format"]["duration"])
        width = int(video_stream["width"])
        height = int(video_stream["height"])
    except (ValueError, KeyError, StopIteration, TypeError):
        raise HTTPException(status_code=500, detail="Invalid video metadata")

    if duration <= 0 or width <= 0 or height <= 0:
        raise HTTPException(status_code=422, detail="Invalid source video dimensions or duration")

    cuts = []

    for item in approved_data.get("approved_edits", []):
        try:
            start = float(item["from_s"])
            end = float(item["to_s"])
        except (KeyError, TypeError, ValueError):
            raise HTTPException(status_code=400, detail="Invalid approved edit range")

        if (
            not math.isfinite(start)
            or not math.isfinite(end)
            or start < 0
            or end <= start
            or end > duration
        ):
            raise HTTPException(status_code=400, detail="Approved edit range is outside the video")

        cuts.append((start, end))

    cuts.sort()

    merged_cuts = []

    for start, end in cuts:
        if merged_cuts and start <= merged_cuts[-1][1]:
            merged_cuts[-1] = (
                merged_cuts[-1][0],
                max(merged_cuts[-1][1], end)
            )
        else:
            merged_cuts.append((start, end))

    kept_ranges = []
    cursor = 0.0

    for start, end in merged_cuts:
        if start > cursor:
            kept_ranges.append((cursor, start))
        cursor = max(cursor, end)

    if cursor < duration:
        kept_ranges.append((cursor, duration))

    kept_ranges = [
        (start, end)
        for start, end in kept_ranges
        if end - start > 0.04
    ]

    if not kept_ranges:
        raise HTTPException(status_code=422, detail="No footage remains after approved cuts")

    has_audio = any(
        stream.get("codec_type") == "audio"
        for stream in metadata["streams"]
    )

    output_name = f"edited_{job_id}_{uuid.uuid4().hex[:8]}.mp4"
    output_path = os.path.join(EDITED_VIDEOS_DIR, output_name)

    command = ["ffmpeg", "-n", "-i", video_path]

    filters = []

    for index, (start, end) in enumerate(kept_ranges):
        filters.append(
            f"[0:v:0]trim=start={start:.6f}:end={end:.6f},"
            f"setpts=PTS-STARTPTS[v{index}]"
        )

        if has_audio:
            filters.append(
                f"[0:a:0]atrim=start={start:.6f}:end={end:.6f},"
                f"asetpts=PTS-STARTPTS[a{index}]"
            )

    if has_audio:
        inputs = "".join(
            f"[v{i}][a{i}]" for i in range(len(kept_ranges))
        )
        filters.append(
            f"{inputs}concat=n={len(kept_ranges)}:v=1:a=1[outv][outa]"
        )
    else:
        inputs = "".join(
            f"[v{i}]" for i in range(len(kept_ranges))
        )
        filters.append(
            f"{inputs}concat=n={len(kept_ranges)}:v=1:a=0[outv]"
        )

    command.extend([
        "-filter_complex", ";".join(filters),
        "-map", "[outv]",
    ])

    if has_audio:
        command.extend(["-map", "[outa]"])
    else:
        command.append("-an")

    command.extend([
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", "20",
        "-pix_fmt", "yuv420p",
        "-movflags", "+faststart",
    ])

    if has_audio:
        command.extend(["-c:a", "aac", "-b:a", "192k"])

    command.extend([
        "-threads", "2",
        output_path,
    ])

    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=1800,
        )
    except subprocess.TimeoutExpired:
        if os.path.exists(output_path):
            os.remove(output_path)
        raise HTTPException(status_code=408, detail="Rendering timed out")

    if result.returncode != 0 or not os.path.isfile(output_path):
        if os.path.exists(output_path):
            os.remove(output_path)
        raise HTTPException(
            status_code=500,
            detail="FFmpeg rendering failed: " + result.stderr[-1500:]
        )

    output_size = os.path.getsize(output_path)

    if output_size == 0:
        os.remove(output_path)
        raise HTTPException(status_code=500, detail="Rendered video is empty")

    return {
        "message": "Video rendered successfully",
        "filename": output_name,
        "download_url": f"/edited-videos/{output_name}",
        "width": width,
        "height": height,
        "original_duration_seconds": round(duration, 2),
        "rendered_duration_seconds": round(
            sum(end - start for start, end in kept_ranges), 2
        ),
        "approved_cuts": len(merged_cuts),
        "file_size_bytes": output_size,
        "rendered": True,
    }





@app.get("/edited-videos/{filename}")
def download_edited_video(filename: str):
    safe_name = os.path.basename(filename)

    if safe_name != filename:
        raise HTTPException(status_code=400, detail="Invalid filename")

    path = os.path.join(EDITED_VIDEOS_DIR, safe_name)

    if not os.path.isfile(path):
        raise HTTPException(status_code=404, detail="Edited video not found")

    return FileResponse(
        path,
        media_type="video/mp4",
        filename=safe_name,
    )
