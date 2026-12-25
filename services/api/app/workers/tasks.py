import logging
from datetime import UTC, datetime
from uuid import UUID

from app.config import Settings
from app.database import Database
from app.inference.analyzer import Analyzer
from app.media import sha256_file
from app.schemas import AnalysisState, ErrorDetail

logger = logging.getLogger(__name__)


def analyze_video_job(identifier: str, configuration: dict) -> str:
    settings = Settings.model_validate(configuration)
    database = Database(settings.database_path)
    state = database.get(identifier)
    if not isinstance(state, AnalysisState) or state.status != "pending":
        raise ValueError("Video job requires a pending analysis record.")
    total = state.input["planned_samples"]

    def progress(stage: str, done: int, planned: int) -> None:
        database.update_job(identifier, stage, done, planned)

    try:
        state.status = "processing"
        database.update(state)
        progress("decoding", 0, total)
        path = settings.output_dir / identifier / "original.mp4"
        if sha256_file(path) != state.input["sha256"]:
            raise ValueError("Original media hash changed; refusing analysis.")
        result = Analyzer(settings).analyze_video(
            path,
            analysis_id=UUID(identifier),
            original_filename=state.input["filename"],
            progress=progress,
        )
        result.created_at = state.created_at
        (settings.output_dir / identifier / "analysis.json").write_text(
            result.model_dump_json(indent=2),
            encoding="utf-8",
        )
        database.update(result)
        progress("completed", total, total)
        return identifier
    except Exception:
        logger.exception("Video analysis %s failed", identifier)
        state.status, state.completed_at = "failed", datetime.now(UTC).isoformat()
        state.error = ErrorDetail(
            code="video_processing_failed",
            message="Video processing failed. Check worker logs and model/storage configuration.",
            analysis_id=identifier,
        )
        database.update(state)
        progress("failed", 0, total)
        raise
