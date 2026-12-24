"""Read-only frame-by-frame analysis for a rendered Premiere diagnostic copy."""
from __future__ import annotations
import argparse, hashlib, json, shutil, subprocess, sys, threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Iterator


class FrameInspectionError(RuntimeError):
    pass


def _read_exact(stream: Any, size: int) -> bytes:
    data = bytearray()
    while len(data) < size:
        chunk = stream.read(size - len(data))
        if not chunk:
            break
        data.extend(chunk)
    return bytes(data)


def _group(items: list[dict[str, Any]], fps: float, kind: str) -> list[dict[str, Any]]:
    if not items:
        return []
    groups, current = [], [items[0]]
    for item in items[1:]:
        if item["frame"] == current[-1]["frame"] + 1:
            current.append(item)
        else:
            groups.append(current)
            current = [item]
    groups.append(current)
    result = []
    for group in groups:
        first, last = group[0], group[-1]
        result.append({
            "type": kind, "start_frame": first["frame"],
            "end_frame_inclusive": last["frame"],
            "start_seconds": round(first["frame"] / fps, 6),
            "end_seconds": round((last["frame"] + 1) / fps, 6),
            "duration_seconds": round(len(group) / fps, 6),
            "evidence": {
                "frame_count": len(group),
                "min_mean_luma": round(min(x["mean_luma"] for x in group), 4),
                "max_near_black_fraction": round(max(x["near_black_fraction"] for x in group), 6),
                "first_frame_sha256": first["sha256"],
                "last_frame_sha256": last["sha256"],
            },
            "classification": "candidate_requires_visual_review",
            "automatic_repair": False,
        })
    return result


def inspect_gray_frames(frames: Iterable[bytes], *, width: int, height: int, fps: float,
                        near_black_luma: int = 3, near_black_fraction: float = 0.995,
                        black_mean_luma: float = 2.0, freeze_min_duration: float = 1.0,
                        max_frames: int = 2_000_000) -> dict[str, Any]:
    if width <= 0 or height <= 0 or fps <= 0:
        raise FrameInspectionError("Width, height, and frame rate must be positive.")
    if not 0 <= near_black_luma <= 255 or not 0 < near_black_fraction <= 1:
        raise FrameInspectionError("Invalid near-black thresholds.")
    if black_mean_luma < 0 or freeze_min_duration <= 0 or max_frames < 1:
        raise FrameInspectionError("Invalid detection duration or frame limit.")
    expected = width * height
    black, duplicate, count = [], [], 0
    previous_hash, duplicate_run = None, []
    for frame in frames:
        if len(frame) != expected:
            raise FrameInspectionError(f"Frame {count} has {len(frame)} bytes; expected {expected}.")
        if count >= max_frames:
            raise FrameInspectionError("Frame limit exceeded; refusing a partial inspection.")
        mean = sum(frame) / expected
        near_fraction = sum(value <= near_black_luma for value in frame) / expected
        digest = hashlib.sha256(frame).hexdigest()
        item = {"frame": count, "mean_luma": mean,
                "near_black_fraction": near_fraction, "sha256": digest}
        if mean <= black_mean_luma and near_fraction >= near_black_fraction:
            black.append(item)
        if digest == previous_hash:
            duplicate_run.append(item)
        else:
            if len(duplicate_run) >= max(2, int(freeze_min_duration * fps)):
                duplicate.extend(duplicate_run)
            duplicate_run = [item]
        previous_hash = digest
        count += 1
    if len(duplicate_run) >= max(2, int(freeze_min_duration * fps)):
        duplicate.extend(duplicate_run)
    if count == 0:
        raise FrameInspectionError("No video frames were decoded.")
    black_runs = _group(black, fps, "near_black_run")
    duplicate_runs = _group(duplicate, fps, "exact_duplicate_frame_run")
    return {
        "frame_count": count, "duration_seconds": round(count / fps, 6),
        "frame_rate": fps, "resolution": {"width": width, "height": height},
        "metrics": {"near_black_luma_max": near_black_luma,
                    "near_black_fraction_min": near_black_fraction,
                    "black_mean_luma_max": black_mean_luma,
                    "freeze_min_duration_seconds": freeze_min_duration},
        "findings": black_runs + duplicate_runs,
        "summary": {"near_black_candidate_runs": len(black_runs),
                    "exact_duplicate_frame_runs": len(duplicate_runs),
                    "status": "review_required" if black_runs or duplicate_runs else "no_candidates_detected"},
        "limitations": [
            "Near-black runs are candidates, not proof of a timeline gap or unintended black output.",
            "Dark scenes, fades, black title cards, and intentional holds require visual review.",
            "Exact duplicate detection misses freezes containing encoder noise and may flag intentional stills.",
            "Frame timestamps use average frame rate; variable-frame-rate output needs per-frame timestamps.",
            "This analyzes a rendered file only; it does not render Premiere sequences or inspect project tracks.",
            "No source media, Premiere project, sequence, or rendered file is modified.",
        ],
    }


def inspect_render(input_path: str | Path, *, ffmpeg: str = "ffmpeg",
                   ffprobe: str = "ffprobe", timeout_seconds: int = 3600,
                   max_frames: int = 2_000_000) -> dict[str, Any]:
    path = Path(input_path).expanduser().resolve()
    if not path.is_file():
        raise FrameInspectionError(f"Input render does not exist: {path}")
    probe = subprocess.run(
        [ffprobe, "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=width,height,avg_frame_rate", "-of", "json", str(path)],
        capture_output=True, text=True, timeout=60, check=False)
    if probe.returncode:
        raise FrameInspectionError(probe.stderr.strip() or "ffprobe failed.")
    try:
        stream = json.loads(probe.stdout)["streams"][0]
        width, height = int(stream["width"]), int(stream["height"])
        numerator, denominator = map(int, stream["avg_frame_rate"].split("/"))
        fps = numerator / denominator
    except (KeyError, IndexError, TypeError, ValueError, ZeroDivisionError) as exc:
        raise FrameInspectionError("Could not read video dimensions and frame rate.") from exc

    command = [ffmpeg, "-hide_banner", "-loglevel", "error", "-i", str(path),
               "-map", "0:v:0", "-an", "-sn", "-dn", "-fps_mode", "passthrough",
               "-f", "rawvideo", "-pix_fmt", "gray", "pipe:1"]
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    assert process.stdout is not None and process.stderr is not None
    timed_out = threading.Event()

    def stop_after_timeout() -> None:
        timed_out.set()
        try:
            process.kill()
        except OSError:
            pass

    timer = threading.Timer(timeout_seconds, stop_after_timeout)
    timer.daemon = True
    timer.start()
    frame_size = width * height

    def decoded_frames() -> Iterator[bytes]:
        while True:
            frame = _read_exact(process.stdout, frame_size)
            if not frame:
                break
            if len(frame) != frame_size:
                raise FrameInspectionError("FFmpeg produced a truncated raw video frame.")
            yield frame

    try:
        try:
            report = inspect_gray_frames(decoded_frames(), width=width, height=height,
                                         fps=fps, max_frames=max_frames)
        except FrameInspectionError as exc:
            # Wait for FFmpeg to exit before reading stderr so the actual decoder
            # diagnostic is preserved instead of masking it with "no frames".
            try:
                return_code = process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                return_code = process.wait()
            stderr = process.stderr.read().decode("utf-8", errors="replace")
            if timed_out.is_set():
                raise FrameInspectionError(
                    f"FFmpeg decode timed out after {timeout_seconds} seconds."
                ) from exc
            if return_code:
                detail = stderr.strip()[-3000:] or "No FFmpeg stderr was produced."
                raise FrameInspectionError(
                    f"FFmpeg decode failed with exit code {return_code}: {detail}"
                ) from exc
            raise
        process.stdout.close()
        try:
            return_code = process.wait(timeout=5)
        except subprocess.TimeoutExpired as exc:
            process.kill()
            process.wait()
            raise FrameInspectionError("FFmpeg did not exit after closing its output stream.") from exc
        stderr = process.stderr.read().decode("utf-8", errors="replace")
        if timed_out.is_set():
            raise FrameInspectionError(f"FFmpeg decode timed out after {timeout_seconds} seconds.")
        if return_code:
            raise FrameInspectionError(stderr.strip()[-3000:] or "FFmpeg decode failed.")
    except Exception:
        if process.poll() is None:
            process.kill()
            process.wait()
        raise
    finally:
        timer.cancel()
        for stream_handle in (process.stdout, process.stderr):
            if stream_handle and not stream_handle.closed:
                stream_handle.close()

    report.update({"schema_version": 1,
                   "engine": "CreatorStudio AI Sequence Composite Frame Inspector",
                   "generated_at": datetime.now(timezone.utc).isoformat(),
                   "input": str(path),
                   "decode": {"full_video_decode_completed": True, "ffmpeg_exit_code": 0},
                   "source_modified": False, "premiere_project_modified": False})
    return report

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Inspect every decoded frame of a diagnostic render.")
    parser.add_argument("input")
    parser.add_argument("--ffmpeg", default=shutil.which("ffmpeg") or "ffmpeg")
    parser.add_argument("--ffprobe", default=shutil.which("ffprobe") or "ffprobe")
    parser.add_argument("--output")
    parser.add_argument("--max-frames", type=int, default=2_000_000)
    parser.add_argument("--timeout", type=int, default=3600)
    args = parser.parse_args(argv)
    try:
        report = inspect_render(args.input, ffmpeg=args.ffmpeg, ffprobe=args.ffprobe,
                                timeout_seconds=args.timeout, max_frames=args.max_frames)
    except (FrameInspectionError, OSError, subprocess.TimeoutExpired) as exc:
        print(f"FRAME INSPECTION ERROR: {exc}", file=sys.stderr)
        return 2
    rendered = json.dumps(report, indent=2)
    if args.output:
        target = Path(args.output).expanduser()
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_suffix(target.suffix + ".tmp")
        temporary.write_text(rendered + "\\n", encoding="utf-8")
        temporary.replace(target)
    print(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
