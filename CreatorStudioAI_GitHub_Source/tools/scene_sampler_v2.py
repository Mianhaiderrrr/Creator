import json
import subprocess
from pathlib import Path
from PIL import Image, ImageStat

ROOT = Path(r"C:\CreatorStudioAI")
VIDEO = ROOT / "media" / "c871935c-da62-4c41-ad2d-3667394d5839.mp4"
PROJECT = ROOT / "projects" / "transcriptions" / "c6955aba-1096-44e7-906d-51636e081b62"

FFMPEG = ROOT / "tools" / "unused"
FFMPEG = Path(r"C:\ffmpeg\bin\ffmpeg.exe")
FFPROBE = Path(r"C:\ffmpeg\bin\ffprobe.exe")

SCENE_FILE = PROJECT / "scene_analysis.json"
OUTPUT_DIR = PROJECT / "scene_evidence" / "interior_samples_v2"
OUTPUT_JSON = PROJECT / "interior_samples_v2.json"

def stop(message):
    raise SystemExit("STOP: " + message)

for path in (VIDEO, FFMPEG, FFPROBE, SCENE_FILE):
    if not path.is_file():
        stop(f"Required file missing: {path}")

if OUTPUT_DIR.exists() or OUTPUT_JSON.exists():
    stop("V2 output already exists. Refusing to overwrite.")

data = json.loads(SCENE_FILE.read_text(encoding="utf-8"))
candidates = data.get("candidates", [])

if len(candidates) != 6:
    stop(f"Expected 6 candidates; found {len(candidates)}")

probe = subprocess.run(
    [
        str(FFPROBE), "-v", "error",
        "-show_entries", "format=duration",
        "-of", "json", str(VIDEO)
    ],
    capture_output=True, text=True
)

if probe.returncode != 0:
    stop("FFprobe failed: " + probe.stderr[-500:])

duration = float(json.loads(probe.stdout)["format"]["duration"])

boundaries = [0.0]
for item in candidates:
    t = float(item["timestamp_seconds"])
    if 0 < t < duration:
        boundaries.append(t)
boundaries.append(duration)
boundaries = sorted(set(boundaries))

if len(boundaries) != 8:
    stop(f"Expected 8 boundary positions (7 intervals); found {len(boundaries)}")

OUTPUT_DIR.mkdir(parents=True, exist_ok=False)
results = []

for interval_index, (start, end) in enumerate(zip(boundaries, boundaries[1:])):
    length = end - start
    if length < 1:
        print(f"SKIP short interval {interval_index}: {start:.3f}-{end:.3f}")
        continue

    times = (
        [start + length / 3, start + 2 * length / 3]
        if length >= 12 else [start + length / 2]
    )

    for sample_index, timestamp in enumerate(times):
        filename = f"interval_{interval_index:02d}_sample_{sample_index + 1}.jpg"
        output = OUTPUT_DIR / filename

        command = [
            str(FFMPEG), "-hide_banner", "-loglevel", "error",
            "-ss", f"{timestamp:.3f}", "-i", str(VIDEO),
            "-frames:v", "1", "-vf", "scale='min(640,iw)':-2",
            "-q:v", "3", str(output)
        ]

        run = subprocess.run(command, capture_output=True, text=True)
        if run.returncode != 0 or not output.is_file():
            print(f"FAILED {timestamp:.2f}s:", run.stderr[-300:])
            continue

        try:
            with Image.open(output) as image:
                image.verify()
            with Image.open(output) as image:
                gray = image.convert("L")
                brightness = round(ImageStat.Stat(gray).mean[0], 2)
                contrast = round(ImageStat.Stat(gray).stddev[0], 2)
                width, height = image.size
        except Exception as exc:
            output.unlink(missing_ok=True)
            print(f"INVALID {filename}: {exc}")
            continue

        results.append({
            "interval": interval_index,
            "interval_start": round(start, 3),
            "interval_end": round(end, 3),
            "timestamp": round(timestamp, 3),
            "filename": filename,
            "width": width,
            "height": height,
            "brightness": brightness,
            "contrast": contrast
        })
        print(f"OK {timestamp:.2f}s | {filename} | {width}x{height}")

payload = {
    "source_video": str(VIDEO),
    "duration": duration,
    "boundary_count": len(candidates),
    "interval_count": len(boundaries) - 1,
    "sample_count": len(results),
    "samples": results
}

OUTPUT_JSON.write_text(json.dumps(payload, indent=2), encoding="utf-8")

print("\n===== V2 SAMPLING SUMMARY =====")
print("Video duration:", round(duration, 3))
print("Boundary candidates:", len(candidates))
print("Intervals:", len(boundaries) - 1)
print("Frames extracted:", len(results))
print("Output folder:", OUTPUT_DIR)
print("Metadata:", OUTPUT_JSON)
