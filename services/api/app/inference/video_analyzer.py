import importlib.metadata
import math
import platform
import shutil
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

import cv2
from PIL import Image

from app import __version__
from app.config import PREPROCESSING_VERSION
from app.errors import AnalysisError
from app.inference.aggregation import aggregate_scores
from app.inference.analyzer import NOTICE
from app.inference.preprocessing import MEAN, STD
from app.media import sha256_file
from app.schemas import AnalysisResult, FrameResult
from app.video import video_metadata

if TYPE_CHECKING:
    from app.inference.analyzer import Analyzer


def analyze_video(
    analyzer: "Analyzer",
    path: Path,
    *,
    save: bool = True,
    analysis_id: UUID | None = None,
    original_filename: str | None = None,
    progress: Callable[[str, int, int], None] | None = None,
) -> AnalysisResult:
    started = perf_counter()
    created = datetime.now(UTC).isoformat()
    metadata = video_metadata(path, analyzer.settings)
    identifier = str(analysis_id or uuid4())
    directory = analyzer.settings.output_dir / identifier
    if save:
        if directory.exists():
            if path.resolve() != (directory / "original.mp4").resolve():
                raise AnalysisError("Analysis directory already exists.")
        else:
            directory.mkdir(parents=True, exist_ok=False)
            shutil.copyfile(path, directory / "original.mp4")
    original_hash = sha256_file(path)
    frames = []
    capture = cv2.VideoCapture(str(path), cv2.CAP_FFMPEG)
    try:
        for sample_id, number in enumerate(
            range(
                0,
                metadata["frame_count"],
                metadata["sample_step_frames"],
            ),
            start=1,
        ):
            if progress:
                progress("extracting_frames", sample_id - 1, metadata["planned_samples"])
            image_name = f"frame_{sample_id:04d}.png"
            frame = FrameResult(
                frame_id=sample_id,
                frame_number=number,
                timestamp_ms=number / metadata["fps"] * 1000,
                timestamp_estimated=True,
                status="failed",
                usable=False,
            )
            capture.set(cv2.CAP_PROP_POS_FRAMES, number)
            success, pixels = capture.read()
            if not success:
                frame.error = "Frame decoding failed; retained as unusable."
                frames.append(frame)
                continue
            timestamp = float(capture.get(cv2.CAP_PROP_POS_MSEC))
            if math.isfinite(timestamp) and (timestamp > 0 or number == 0):
                frame.timestamp_ms, frame.timestamp_estimated = timestamp, False
            image = Image.fromarray(cv2.cvtColor(pixels, cv2.COLOR_BGR2RGB))
            if save:
                image.save(directory / image_name)
                frame.image_artifact = image_name
            if progress:
                progress("detecting_faces", sample_id - 1, metadata["planned_samples"])
            try:
                frame.faces = analyzer.analyze_faces(
                    image,
                    directory,
                    save=save,
                    prefix=f"frame_{sample_id:04d}_",
                )
            except AnalysisError as exc:
                # Detector errors remain visible. Model loading/inference failures stop the job.
                if str(exc).startswith("Face detection failed"):
                    frame.error = "Face detection failed on this sampled frame."
                    frames.append(frame)
                    continue
                raise
            scores = [face.manipulation_score for face in frame.faces if face.status == "completed"]
            frame.usable = bool(scores)
            frame.frame_score = max(scores) if scores else None
            frame.status = (
                "completed" if scores else ("insufficient_quality" if frame.faces else "no_face")
            )
            frames.append(frame)
            if progress:
                progress("running_inference", sample_id, metadata["planned_samples"])
    finally:
        capture.release()
    aggregation = aggregate_scores(
        [frame.frame_score for frame in frames], analyzer.settings.review_threshold
    )
    detected = sum(len(frame.faces) for frame in frames)
    analyzed = sum(face.status == "completed" for frame in frames for face in frame.faces)
    failures = sum(frame.status == "failed" for frame in frames)
    usable = aggregation["usable_frames"]
    configuration = analyzer.settings.public_dict()
    top = sorted(
        (frame for frame in frames if frame.usable),
        key=lambda frame: (-frame.frame_score, frame.timestamp_ms),
    )[:10]
    result = AnalysisResult(
        id=identifier,
        status="completed"
        if usable
        else ("insufficient_quality" if detected or failures else "no_face"),
        created_at=created,
        completed_at=datetime.now(UTC).isoformat(),
        application_version=__version__,
        input={
            "filename": original_filename or path.name,
            "sha256": original_hash,
            "size_bytes": path.stat().st_size,
            "media_type": "video",
            "mime_type": "video/mp4",
            "original_artifact": "original.mp4" if save else None,
            **metadata,
        },
        model=analyzer.model_metadata if usable else None,
        detector=analyzer._detector.metadata()
        if analyzer._detector
        else {"name": "MTCNN", "run": False},
        preprocessing={
            "version": PREPROCESSING_VERSION,
            "size": [224, 224],
            "color": "RGB",
            "normalization": "uint8/255 then ImageNet mean/std",
            "mean": MEAN,
            "std": STD,
            "crop_encoding": "MTCNN standardized -> (x+1)/2*255 -> uint8",
            "jpeg_subsampling": "Pillow default",
            "alignment": "none",
            "jpeg_quality": 75,
            "face_margin": 20,
            "identity_tracking": "not implemented; face IDs are frame-local",
            "sampling": "every rounded(nominal_fps / VIDEO_SAMPLE_FPS) frames",
            "timestamps": "decoder presentation time; explicitly marked estimated if unavailable",
        },
        configuration=configuration,
        software={
            "python": platform.python_version(),
            "platform": platform.platform(),
            **{
                name: importlib.metadata.version(name)
                for name in (
                    "torch",
                    "torchvision",
                    "facenet-pytorch",
                    "numpy",
                    "Pillow",
                    "opencv-python-headless",
                    "imageio-ffmpeg",
                )
            },
        },
        faces=[],
        frames=frames,
        aggregation=aggregation,
        highest_scoring_frames=[
            {
                "frame_id": frame.frame_id,
                "frame_number": frame.frame_number,
                "timestamp_ms": frame.timestamp_ms,
                "score": frame.frame_score,
                "exceeds_threshold": frame.frame_score >= analyzer.settings.review_threshold,
            }
            for frame in top
        ],
        coverage={
            "detected_faces": detected,
            "analyzed_faces": analyzed,
            "rejected_faces": detected - analyzed,
            "sampled_frames": len(frames),
            "usable_frames": usable,
            "failed_frames": failures,
            "usable_frame_fraction": aggregation["usable_frame_fraction"],
            "analyzed_face_fraction": analyzed / detected if detected else 0,
        },
        processing_time_ms=(perf_counter() - started) * 1000,
        notice=NOTICE,
    )
    if save:
        (directory / "analysis.json").write_text(result.model_dump_json(indent=2), encoding="utf-8")
    return result
