import hashlib
import logging
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from threading import Lock
from typing import BinaryIO
from uuid import uuid4

from app import __version__
from app.config import MODEL_FILENAME, MODEL_REPOSITORY, MODEL_REVISION, MODEL_SHA256, Settings
from app.database import Database
from app.errors import AnalysisError
from app.inference.analyzer import Analyzer
from app.media import read_image
from app.schemas import AnalysisResult, AnalysisState, ErrorDetail

logger = logging.getLogger(__name__)
MIME_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}


class ServiceError(Exception):
    def __init__(
        self, status_code: int, code: str, message: str, analysis_id: str | None = None
    ) -> None:
        self.status_code = status_code
        self.detail = ErrorDetail(code=code, message=message, analysis_id=analysis_id)
        super().__init__(message)


class AnalysisService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.database = Database(settings.database_path)
        recovered = self.database.recover_interrupted()
        if recovered:
            logger.warning("Marked %s interrupted analyses failed", recovered)
        self.analyzer = Analyzer(settings)
        self.inference_lock = Lock()
        settings.upload_dir.mkdir(parents=True, exist_ok=True)

    def analyze_upload(
        self, filename: str | None, mime_type: str | None, source: BinaryIO
    ) -> AnalysisResult:
        # Treat both Windows and POSIX separators as untrusted filename components.
        name = (filename or "").replace("\\", "/").rsplit("/", 1)[-1]
        if not name or len(name) > 255 or any(ord(char) < 32 for char in name):
            raise ServiceError(400, "invalid_filename", "Provide a valid image filename.")
        suffix = Path(name).suffix.lower()
        if suffix not in MIME_TYPES or mime_type != MIME_TYPES[suffix]:
            raise ServiceError(
                415, "unsupported_media", "Use a JPG/JPEG or PNG with matching MIME type."
            )
        maximum = int(self.settings.max_image_mb * 1024 * 1024)
        original = source.read(maximum + 1)
        if len(original) > maximum:
            raise ServiceError(
                413, "upload_too_large", f"Image exceeds {self.settings.max_image_mb:g} MB limit."
            )
        if not original:
            raise ServiceError(400, "empty_upload", "Uploaded image is empty.")
        identifier = uuid4()
        with tempfile.TemporaryDirectory(
            prefix="image-", dir=self.settings.upload_dir
        ) as temporary:
            image_path = Path(temporary) / f"original{suffix}"
            image_path.write_bytes(original)
            try:
                read_image(image_path, self.settings)
            except AnalysisError as exc:
                raise ServiceError(400, "invalid_image", str(exc)) from exc
            configuration = self.settings.public_dict()
            state = AnalysisState(
                id=str(identifier),
                status="pending",
                created_at=datetime.now(UTC).isoformat(),
                application_version=__version__,
                input={
                    "filename": name,
                    "sha256": hashlib.sha256(original).hexdigest(),
                    "size_bytes": len(original),
                    "media_type": "image",
                    "mime_type": mime_type,
                    "original_artifact": f"original{suffix}",
                },
                model={
                    "repository": MODEL_REPOSITORY,
                    "revision": MODEL_REVISION,
                    "checkpoint": MODEL_FILENAME,
                    "expected_checkpoint_sha256": MODEL_SHA256,
                    "inference_status": "not_completed",
                },
                configuration=configuration,
            )
            self.database.create(state)
            try:
                # Serialize model access; FastAPI's thread pool keeps HTTP responsive.
                with self.inference_lock:
                    state.status = "processing"
                    self.database.update(state)
                    result = self.analyzer.analyze_image(
                        image_path,
                        analysis_id=identifier,
                        original_filename=name,
                    )
                    result.created_at = state.created_at
                    result.input["mime_type"] = mime_type
                    self.database.update(result)
                    (self.settings.output_dir / result.id / "analysis.json").write_text(
                        result.model_dump_json(indent=2),
                        encoding="utf-8",
                    )
                logger.info("Analysis %s finished: %s", result.id, result.status)
                return result
            except Exception as exc:
                logger.exception("Analysis %s failed", state.id)
                state.status = "failed"
                state.completed_at = datetime.now(UTC).isoformat()
                state.error = ErrorDetail(
                    code="inference_failed",
                    message="Image analysis did not complete. Check API logs and "
                    "the pretrained checkpoint/storage configuration.",
                    analysis_id=state.id,
                )
                self.database.update(state)
                raise ServiceError(503, state.error.code, state.error.message, state.id) from exc

    def artifact(self, analysis_id: str, name: str) -> tuple[Path, str]:
        record = self.database.get(analysis_id)
        if record is None:
            raise ServiceError(404, "analysis_not_found", "Analysis does not exist.")
        allowed = {record.input.get("original_artifact")}
        if isinstance(record, AnalysisResult):
            allowed.add("analysis.json")
            allowed.update(face.crop_artifact for face in record.faces if face.crop_artifact)
            allowed.update(frame.image_artifact for frame in record.frames if frame.image_artifact)
            allowed.update(
                face.crop_artifact
                for frame in record.frames
                for face in frame.faces
                if face.crop_artifact
            )
        if name not in allowed:
            raise ServiceError(404, "artifact_not_found", "Artifact does not exist.")
        root = self.settings.output_dir.resolve()
        directory = root / record.id
        target = (directory / name).resolve()
        if not target.is_relative_to(root) or not target.is_relative_to(directory.resolve()):
            raise ServiceError(404, "artifact_not_found", "Artifact does not exist.")
        if not target.is_file():
            raise ServiceError(404, "artifact_not_found", "Artifact does not exist.")
        media_type = (
            "application/json"
            if name == "analysis.json"
            else {**MIME_TYPES, ".mp4": "video/mp4"}.get(
                target.suffix.lower(),
                "image/png",
            )
        )
        return target, media_type
