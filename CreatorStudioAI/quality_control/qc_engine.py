"""Read-only local technical QC using FFmpeg and ffprobe; no media or timeline edits."""
from __future__ import annotations
import argparse, json, re, shutil, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

BLACK_RE = re.compile(r"black_start:([0-9.]+)\s+black_end:([0-9.]+)\s+black_duration:([0-9.]+)")
FREEZE_START_RE = re.compile(r"freeze_start:([0-9.]+)")
FREEZE_END_RE = re.compile(r"freeze_end:([0-9.]+)")
FREEZE_DURATION_RE = re.compile(r"freeze_duration:([0-9.]+)")
SILENCE_START_RE = re.compile(r"silence_start:([0-9.]+)")
SILENCE_END_RE = re.compile(r"silence_end:([0-9.]+)")
SILENCE_DURATION_RE = re.compile(r"silence_duration:([0-9.]+)")

class QCError(RuntimeError):
    pass

def _run(command: list[str], timeout: int | None = None) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(command, capture_output=True, text=True, timeout=timeout, check=False)
    except FileNotFoundError as exc:
        raise QCError(f"Executable not found: {command[0]}") from exc
    except subprocess.TimeoutExpired as exc:
        raise QCError(f"Inspection timed out after {timeout} seconds") from exc

def probe_media(path: Path, ffprobe: str = "ffprobe") -> dict[str, Any]:
    result = _run([ffprobe, "-v", "error", "-show_entries",
        "format=duration:stream=index,codec_type,codec_name,width,height,r_frame_rate,avg_frame_rate,sample_rate,channels",
        "-of", "json", str(path)], timeout=60)
    if result.returncode:
        raise QCError(result.stderr.strip() or "ffprobe failed")
    try:
        data = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise QCError("ffprobe returned invalid JSON") from exc
    streams = data.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    if video is None:
        raise QCError("No video stream found")
    return {"duration_seconds": float(data.get("format", {}).get("duration", 0) or 0),
            "video": video, "audio": audio, "stream_count": len(streams)}

def _pairs(pattern: re.Pattern[str], log: str, names: tuple[str, ...]) -> list[dict[str, float]]:
    return [dict(zip(names, map(float, m))) for m in pattern.findall(log)]

def parse_video_detections(log: str) -> dict[str, list[dict[str, float]]]:
    black = _pairs(BLACK_RE, log, ("start", "end", "duration"))
    starts = [float(x) for x in FREEZE_START_RE.findall(log)]
    ends = [float(x) for x in FREEZE_END_RE.findall(log)]
    durations = [float(x) for x in FREEZE_DURATION_RE.findall(log)]
    freezes = []
    for i, start in enumerate(starts):
        item = {"start": start}
        if i < len(ends): item["end"] = ends[i]
        if i < len(durations): item["duration"] = durations[i]
        elif i < len(ends): item["duration"] = max(0.0, ends[i] - start)
        freezes.append(item)
    return {"black_intervals": black, "freeze_intervals": freezes}

def parse_audio_detections(log: str) -> list[dict[str, float]]:
    starts = [float(x) for x in SILENCE_START_RE.findall(log)]
    ends = [float(x) for x in SILENCE_END_RE.findall(log)]
    durations = [float(x) for x in SILENCE_DURATION_RE.findall(log)]
    intervals = []
    for i, start in enumerate(starts):
        item = {"start": start}
        if i < len(ends): item["end"] = ends[i]
        if i < len(durations): item["duration"] = durations[i]
        elif i < len(ends): item["duration"] = max(0.0, ends[i] - start)
        intervals.append(item)
    return intervals

def inspect_media(input_path: str | Path, *, ffmpeg: str = "ffmpeg", ffprobe: str = "ffprobe",
    black_min_duration: float = 0.02, freeze_min_duration: float = 1.0,
    silence_min_duration: float = 0.5, silence_noise_db: float = -50.0,
    timeout: int = 3600) -> dict[str, Any]:
    path = Path(input_path).expanduser().resolve()
    if not path.is_file(): raise QCError(f"Input file does not exist: {path}")
    if black_min_duration < 0 or freeze_min_duration <= 0 or silence_min_duration <= 0:
        raise QCError("Detection durations must be positive (black duration may be zero)")
    metadata = probe_media(path, ffprobe)
    vf = f"blackdetect=d={black_min_duration}:pix_th=0.10,freezedetect=n=-50dB:d={freeze_min_duration}"
    vr = _run([ffmpeg, "-hide_banner", "-nostats", "-i", str(path), "-vf", vf, "-an", "-f", "null", "-"], timeout)
    if vr.returncode: raise QCError(vr.stderr.strip()[-3000:] or "FFmpeg video inspection failed")
    video = parse_video_detections(vr.stderr)
    audio, audio_status = [], "not_present"
    if metadata["audio"] is not None:
        audio_status = "inspected"
        af = f"silencedetect=noise={silence_noise_db}dB:d={silence_min_duration}"
        ar = _run([ffmpeg, "-hide_banner", "-nostats", "-i", str(path), "-vn", "-af", af, "-f", "null", "-"], timeout)
        if ar.returncode: raise QCError(ar.stderr.strip()[-3000:] or "FFmpeg audio inspection failed")
        audio = parse_audio_detections(ar.stderr)
    findings = []
    for item in video["black_intervals"]:
        findings.append({"type":"black_frame_or_interval", **item, "confidence":"high", "repairable_automatically":False})
    for item in video["freeze_intervals"]:
        findings.append({"type":"possible_frozen_video", **item, "confidence":"medium", "repairable_automatically":False})
    for item in audio:
        findings.append({"type":"audio_silence", **item, "confidence":"medium", "repairable_automatically":False})
    return {
        "schema_version":1, "engine":"CreatorStudio AI Autonomous Quality Intelligence",
        "generated_at":datetime.now(timezone.utc).isoformat(), "input":str(path), "media":metadata,
        "settings":{"black_min_duration_seconds":black_min_duration, "freeze_min_duration_seconds":freeze_min_duration,
                    "silence_min_duration_seconds":silence_min_duration, "silence_noise_db":silence_noise_db},
        "checks":{"video":"passed", "audio":audio_status, "source_modified":False,
                  "timeline_inspected":False, "rendered_output_inspected":False},
        "summary":{"black_intervals":len(video["black_intervals"]), "possible_freezes":len(video["freeze_intervals"]),
                   "silence_intervals":len(audio), "finding_count":len(findings),
                   "status":"findings_detected" if findings else "technical_scan_clean",
                   "editorial_quality":"not_assessed"},
        "findings":findings,
        "limitations":[
            "Black detection is pixel-threshold based; intentional fades and black title cards may also be reported.",
            "Freeze detection can flag intentional still shots; detections require context.",
            "Silence detection cannot determine whether silence is editorially intentional.",
            "This phase scans a media file, not Premiere track gaps, overlaps, or project save state.",
            "No automatic repair is performed; future repairs require a complete independent rescan."
        ]
    }

def main(argv: list[str] | None = None) -> int:
    p=argparse.ArgumentParser(description="Inspect video for black intervals, freezes and audio silence.")
    p.add_argument("input"); p.add_argument("--ffmpeg",default=shutil.which("ffmpeg") or "ffmpeg")
    p.add_argument("--ffprobe",default=shutil.which("ffprobe") or "ffprobe"); p.add_argument("--output")
    p.add_argument("--black-min-duration",type=float,default=0.02)
    p.add_argument("--freeze-min-duration",type=float,default=1.0)
    p.add_argument("--silence-min-duration",type=float,default=0.5)
    p.add_argument("--silence-noise-db",type=float,default=-50.0); p.add_argument("--timeout",type=int,default=3600)
    a=p.parse_args(argv)
    try:
        report=inspect_media(a.input,ffmpeg=a.ffmpeg,ffprobe=a.ffprobe,black_min_duration=a.black_min_duration,
            freeze_min_duration=a.freeze_min_duration,silence_min_duration=a.silence_min_duration,
            silence_noise_db=a.silence_noise_db,timeout=a.timeout)
    except QCError as exc:
        print(f"QC ERROR: {exc}",file=sys.stderr); return 2
    rendered=json.dumps(report,indent=2)
    if a.output:
        target=Path(a.output).expanduser(); target.parent.mkdir(parents=True,exist_ok=True)
        target.write_text(rendered+"\\n",encoding="utf-8")
    print(rendered); return 0

if __name__ == "__main__":
    raise SystemExit(main())
