import math
import re
import subprocess
from pathlib import Path

import cv2
import imageio_ffmpeg

from app.config import Settings
from app.errors import AnalysisError


def video_metadata(path: Path, settings: Settings) -> dict:
    if path.suffix.lower() != ".mp4" or not path.is_file():
        raise AnalysisError("Use an existing MP4 file.")
    if path.stat().st_size > settings.max_video_mb * 1024 * 1024:
        raise AnalysisError("Video exceeds configured upload size limit.")
    with path.open("rb") as source:
        if source.read(12)[4:8] != b"ftyp":
            raise AnalysisError("File does not have a supported MP4 container signature.")
    # FFmpeg validates that an actual video stream can be decoded. No shell or URL input.
    try:
        probe = subprocess.run(
            [
                imageio_ffmpeg.get_ffmpeg_exe(),
                "-nostdin",
                "-hide_banner",
                "-protocol_whitelist",
                "file,pipe",
                "-i",
                str(path.resolve()),
                "-map",
                "0:v:0",
                "-frames:v",
                "1",
                "-an",
                "-f",
                "null",
                "-",
            ],
            capture_output=True,
            text=True,
            errors="replace",
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise AnalysisError("FFmpeg validation failed or timed out.") from exc
    duration_match = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", probe.stderr)
    if probe.returncode != 0 or duration_match is None:
        raise AnalysisError("Cannot decode a supported video stream from this MP4.")
    hours, minutes, seconds = map(float, duration_match.groups())
    duration = hours * 3600 + minutes * 60 + seconds
    if duration <= 0 or duration > settings.max_video_seconds:
        raise AnalysisError(
            f"Video duration must be within {settings.max_video_seconds:g} seconds."
        )
    capture = cv2.VideoCapture(str(path), cv2.CAP_FFMPEG)
    try:
        fps = float(capture.get(cv2.CAP_PROP_FPS))
        frames = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
        width, height = (
            int(capture.get(cv2.CAP_PROP_FRAME_WIDTH)),
            int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT)),
        )
        if not capture.isOpened() or not math.isfinite(fps) or fps <= 0 or frames <= 0:
            raise AnalysisError("OpenCV cannot read video frame metadata.")
        if (
            max(width, height) > settings.max_image_dimension
            or width * height > settings.max_image_pixels
        ):
            raise AnalysisError("Video frame dimensions exceed configured limits.")
        if width <= 0 or height <= 0:
            raise AnalysisError("Video has invalid dimensions.")
        step = max(1, round(fps / settings.video_sample_fps))
        samples = len(range(0, frames, step))
        if samples > settings.max_video_samples:
            raise AnalysisError("Sampling would exceed MAX_VIDEO_SAMPLES. Lower VIDEO_SAMPLE_FPS.")
        return {
            "duration_seconds": duration,
            "duration_source": "FFmpeg container metadata",
            "fps": fps,
            "frame_count": frames,
            "width": width,
            "height": height,
            "sample_step_frames": step,
            "planned_samples": samples,
            "ffmpeg_version": imageio_ffmpeg.get_ffmpeg_version(),
            "decoder": "OpenCV CAP_FFMPEG",
        }
    finally:
        capture.release()
