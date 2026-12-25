import logging
import shutil
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from typing import BinaryIO
from uuid import uuid4

from redis import Redis
from redis.exceptions import RedisError
from rq import Queue
from rq.exceptions import InvalidJobOperation, NoSuchJobError
from rq.job import Job
from rq.serializers import JSONSerializer

from app import __version__
from app.config import MODEL_FILENAME, MODEL_REPOSITORY, MODEL_REVISION, MODEL_SHA256, Settings
from app.database import Database
from app.errors import AnalysisError
from app.media import sha256_file
from app.schemas import AnalysisState, ErrorDetail
from app.services.analysis_service import ServiceError
from app.video import video_metadata

logger = logging.getLogger(__name__)
VIDEO_JOB_TIMEOUT_SECONDS = 1200
JOB_RECOVERY_GRACE_SECONDS = 60


def enqueue_video(
    settings: Settings,
    database: Database,
    filename: str | None,
    mime_type: str | None,
    source: BinaryIO,
) -> dict:
    name = (filename or "").replace("\\", "/").rsplit("/", 1)[-1]
    if not name or len(name) > 255 or any(ord(char) < 32 for char in name):
        raise ServiceError(400, "invalid_filename", "Provide a valid MP4 filename.")
    if Path(name).suffix.lower() != ".mp4" or mime_type != "video/mp4":
        raise ServiceError(415, "unsupported_media", "Use MP4 with video/mp4 MIME type.")
    connection = Redis.from_url(settings.redis_url, socket_connect_timeout=2, socket_timeout=5)
    try:
        connection.ping()
    except RedisError as exc:
        raise ServiceError(
            503, "queue_unavailable", "Redis unavailable. Start Redis and the RQ worker."
        ) from exc
    identifier = str(uuid4())
    limit = int(settings.max_video_mb * 1024 * 1024)
    with tempfile.TemporaryDirectory(prefix="video-", dir=settings.upload_dir) as temporary:
        path = Path(temporary) / "original.mp4"
        count = 0
        with path.open("wb") as target:
            while chunk := source.read(1024 * 1024):
                count += len(chunk)
                if count > limit:
                    raise ServiceError(
                        413, "upload_too_large", "Video exceeds configured upload limit."
                    )
                target.write(chunk)
        try:
            metadata = video_metadata(path, settings)
        except AnalysisError as exc:
            raise ServiceError(400, "invalid_video", str(exc)) from exc
        state = AnalysisState(
            id=identifier,
            status="pending",
            created_at=datetime.now(UTC).isoformat(),
            application_version=__version__,
            input={
                "filename": name,
                "sha256": sha256_file(path),
                "size_bytes": count,
                "media_type": "video",
                "mime_type": mime_type,
                "original_artifact": "original.mp4",
                **metadata,
            },
            model={
                "repository": MODEL_REPOSITORY,
                "revision": MODEL_REVISION,
                "checkpoint": MODEL_FILENAME,
                "expected_checkpoint_sha256": MODEL_SHA256,
                "inference_status": "not_completed",
            },
            configuration=settings.public_dict(),
        )
        directory = settings.output_dir / identifier
        directory.mkdir(parents=True, exist_ok=False)
        shutil.copyfile(path, directory / "original.mp4")
        database.create(state)
        database.create_job(identifier, metadata["planned_samples"])
        try:
            queue = Queue(settings.rq_queue, connection=connection, serializer=JSONSerializer)
            queue.enqueue(
                "app.workers.tasks.analyze_video_job",
                identifier,
                settings.model_dump(mode="json", exclude={"redis_url"}),
                job_id=identifier,
                job_timeout=VIDEO_JOB_TIMEOUT_SECONDS,
                result_ttl=86400,
                failure_ttl=86400,
            )
        except RedisError as exc:
            logger.exception("Could not queue analysis %s", identifier)
            state.status, state.completed_at = "failed", datetime.now(UTC).isoformat()
            state.error = ErrorDetail(
                code="queue_unavailable",
                message="Video could not be queued.",
                analysis_id=identifier,
            )
            database.update(state)
            database.update_job(identifier, "failed", 0, metadata["planned_samples"])
            raise ServiceError(503, state.error.code, state.error.message, identifier) from exc
    return {"job_id": identifier, "analysis_id": identifier, "status": "queued"}


def job_state(database: Database, identifier: str, settings: Settings | None = None) -> dict:
    progress = database.get_job(identifier)
    record = database.get(identifier)
    if progress is None or record is None:
        raise ServiceError(404, "job_not_found", "Video job does not exist.")
    if settings and isinstance(record, AnalysisState) and record.status != "failed":
        connection = Redis.from_url(settings.redis_url, socket_connect_timeout=2, socket_timeout=5)
        try:
            job = Job.fetch(identifier, connection=connection, serializer=JSONSerializer)
            queue_status = job.get_status(refresh=True)
            abandoned = (
                job.started_at is not None
                and (datetime.now(UTC) - job.started_at).total_seconds()
                > VIDEO_JOB_TIMEOUT_SECONDS + JOB_RECOVERY_GRACE_SECONDS
            )
            failed = queue_status in {"failed", "stopped", "canceled"} or abandoned
        except (NoSuchJobError, InvalidJobOperation):
            failed = True
        except RedisError as exc:
            raise ServiceError(
                503, "queue_unavailable", "Cannot retrieve job state from Redis."
            ) from exc
        if failed:
            record.status, record.completed_at = "failed", datetime.now(UTC).isoformat()
            record.error = ErrorDetail(
                code="worker_interrupted",
                message="RQ job stopped, expired or exceeded its time limit. "
                "Upload again to retry.",
                analysis_id=identifier,
            )
            database.fail_unfinished_job(record)
        # The worker may have completed while Redis was consulted. SQLite is authoritative.
        record = database.get(identifier)
        progress = database.get_job(identifier)
    status = {"pending": "queued", "processing": "processing", "failed": "failed"}.get(
        record.status,
        "completed",
    )
    return {
        "job_id": identifier,
        "analysis_id": identifier,
        "status": status,
        "analysis_status": record.status,
        "stage": progress["stage"],
        "processed_frames": progress["processed_frames"],
        "total_frames": progress["total_frames"],
        "error": record.error.model_dump()
        if isinstance(record, AnalysisState) and record.error
        else None,
    }
