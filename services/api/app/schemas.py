from typing import Any, Literal

from pydantic import BaseModel, Field


class FaceResult(BaseModel):
    face_id: int
    bbox: dict[str, float]
    detector_bbox: list[float]
    detector_confidence: float
    landmarks: list[list[float]]
    status: Literal["completed", "rejected"]
    reason: str | None = None
    quality: dict[str, float]
    raw_logit: float | None = None
    manipulation_score: float | None = Field(default=None, ge=0, le=1)
    inference_time_ms: float | None = None
    crop_artifact: str | None = None


class FrameResult(BaseModel):
    frame_id: int
    frame_number: int
    timestamp_ms: float
    timestamp_estimated: bool = False
    image_artifact: str | None = None
    status: Literal["completed", "no_face", "insufficient_quality", "failed"]
    usable: bool
    faces: list[FaceResult] = Field(default_factory=list)
    frame_score: float | None = None
    error: str | None = None


class AnalysisResult(BaseModel):
    id: str
    status: Literal["completed", "no_face", "insufficient_quality"]
    created_at: str
    completed_at: str | None = None
    application_version: str
    input: dict[str, Any]
    model: dict[str, Any] | None
    detector: dict[str, Any]
    preprocessing: dict[str, Any]
    configuration: dict[str, Any]
    software: dict[str, Any]
    faces: list[FaceResult]
    frames: list[FrameResult] = Field(default_factory=list)
    aggregation: dict[str, Any] | None = None
    highest_scoring_frames: list[dict[str, Any]] = Field(default_factory=list)
    coverage: dict[str, int | float]
    processing_time_ms: float
    notice: str


class ErrorDetail(BaseModel):
    code: str
    message: str
    analysis_id: str | None = None


class ErrorResponse(BaseModel):
    error: ErrorDetail


class AnalysisState(BaseModel):
    id: str
    status: Literal["pending", "processing", "failed"]
    created_at: str
    completed_at: str | None = None
    application_version: str
    input: dict[str, Any]
    model: dict[str, Any]
    configuration: dict[str, Any]
    error: ErrorDetail | None = None


class AnalysisSummary(BaseModel):
    id: str
    status: str
    filename: str
    sha256: str
    created_at: str
    completed_at: str | None = None
