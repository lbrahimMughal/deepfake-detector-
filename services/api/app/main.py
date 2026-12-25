import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated
from uuid import UUID

from fastapi import FastAPI, Query, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from starlette.exceptions import HTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app import __version__
from app.config import MODEL_REPOSITORY, MODEL_SHA256, ROOT, Settings
from app.media import sha256_file
from app.schemas import AnalysisResult, AnalysisState, AnalysisSummary, ErrorResponse
from app.services.analysis_service import AnalysisService, ServiceError
from app.services.report_service import ReportService
from app.services.video_service import enqueue_video, job_state

logger = logging.getLogger(__name__)


class UploadBodyLimit:
    """Bound multipart bytes even without a trustworthy Content-Length header."""

    def __init__(self, app: ASGIApp, maximum: int, video_maximum: int) -> None:
        self.app, self.maximum, self.video_maximum = app, maximum, video_maximum

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["method"] != "POST":
            await self.app(scope, receive, send)
            return
        consumed = 0
        maximum = self.video_maximum if scope["path"] == "/api/v1/analyze/video" else self.maximum

        async def bounded_receive() -> Message:
            nonlocal consumed
            message = await receive()
            consumed += len(message.get("body", b""))
            if consumed > maximum:
                raise HTTPException(413, "Request exceeds upload size limit.")
            return message

        await self.app(scope, bounded_receive, send)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_environment()

    @asynccontextmanager
    async def lifespan(api: FastAPI) -> AsyncIterator[None]:
        api.state.service = AnalysisService(settings)
        api.state.reports = ReportService(settings, api.state.service.database)
        yield

    api = FastAPI(
        title="Deepfake Media Analyzer",
        version=__version__,
        lifespan=lifespan,
        description="Facial manipulation model scores for human review; not forensic proof.",
    )
    api.add_middleware(
        UploadBodyLimit,
        maximum=int(settings.max_image_mb * 1024 * 1024) + 65536,
        video_maximum=int(settings.max_video_mb * 1024 * 1024) + 65536,
    )
    api.add_middleware(
        CORSMiddleware,
        allow_origins=[
            origin.strip() for origin in settings.cors_origins.split(",") if origin.strip()
        ],
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )

    @api.exception_handler(ServiceError)
    async def service_error(request: Request, exc: ServiceError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=ErrorResponse(error=exc.detail).model_dump(mode="json"),
        )

    @api.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": "upload_too_large" if exc.status_code == 413 else "http_error",
                    "message": str(exc.detail),
                    "analysis_id": None,
                }
            },
        )

    @api.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={
                "error": {
                    "code": "invalid_request",
                    "message": "Provide multipart field 'file' and valid "
                    "analysis ID/query parameters.",
                    "analysis_id": None,
                }
            },
        )

    @api.exception_handler(Exception)
    async def unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled API error", exc_info=exc)
        return JSONResponse(
            status_code=500,
            content={
                "error": {
                    "code": "internal_error",
                    "message": "Request failed. Check API logs.",
                    "analysis_id": None,
                }
            },
        )

    @api.get("/health")
    def health(request: Request) -> dict:
        service = request.app.state.service
        try:
            verified = (
                settings.model_path.is_file() and sha256_file(settings.model_path) == MODEL_SHA256
            )
        except OSError:
            verified = False
        return {
            "status": "ok" if verified else "degraded",
            "version": __version__,
            "model": MODEL_REPOSITORY,
            "checkpoint_verified": verified,
            "model_loaded": service.analyzer._runner is not None,
            "device": settings.device,
        }

    @api.get("/api/v1/capabilities")
    def capabilities() -> dict:
        return {
            "image": {
                "max_upload_bytes": int(settings.max_image_mb * 1024 * 1024),
                "max_dimension": settings.max_image_dimension,
                "max_pixels": settings.max_image_pixels,
            },
            "video": {
                "max_upload_bytes": int(settings.max_video_mb * 1024 * 1024),
                "max_duration_seconds": settings.max_video_seconds,
                "sample_fps": settings.video_sample_fps,
            },
            "demos": {
                "portrait": (ROOT / "data/demo/astronaut.png").is_file(),
                "video": (ROOT / "data/demo/portrait_control.mp4").is_file(),
                "edited_portrait": (ROOT / "data/demo/ai_edited_portrait.png").is_file(),
                "edited_video": (ROOT / "data/demo/ai_edited_static.mp4").is_file(),
            },
        }

    @api.get("/api/v1/demo/portrait")
    def demo_portrait() -> FileResponse:
        path = ROOT / "data" / "demo" / "astronaut.png"
        if not path.is_file():
            raise ServiceError(404, "demo_unavailable", "Run python scripts/prepare_demo.py first.")
        return FileResponse(path, media_type="image/png", filename="astronaut.png")

    @api.get("/api/v1/demo/video")
    def demo_video() -> FileResponse:
        path = ROOT / "data" / "demo" / "portrait_control.mp4"
        if not path.is_file():
            raise ServiceError(404, "demo_unavailable", "Run scripts/prepare_video_demo.py first.")
        return FileResponse(path, media_type="video/mp4", filename="portrait_control.mp4")

    @api.get("/api/v1/demo/edited-portrait")
    def edited_portrait() -> FileResponse:
        path = ROOT / "data/demo/ai_edited_portrait.png"
        if not path.is_file():
            raise ServiceError(
                404, "demo_unavailable", "Edited demo is optional; see docs/demo.md."
            )
        return FileResponse(path, media_type="image/png", filename="ai_edited_portrait.png")

    @api.get("/api/v1/demo/edited-video")
    def edited_video() -> FileResponse:
        path = ROOT / "data/demo/ai_edited_static.mp4"
        if not path.is_file():
            raise ServiceError(
                404, "demo_unavailable", "Edited demo is optional; see docs/demo.md."
            )
        return FileResponse(path, media_type="video/mp4", filename="ai_edited_static.mp4")

    @api.post(
        "/api/v1/analyze/image",
        response_model=AnalysisResult,
        responses={
            400: {"model": ErrorResponse},
            413: {"model": ErrorResponse},
            415: {"model": ErrorResponse},
            503: {"model": ErrorResponse},
        },
    )
    def analyze_image(request: Request, file: UploadFile) -> AnalysisResult:
        try:
            return request.app.state.service.analyze_upload(
                file.filename, file.content_type, file.file
            )
        finally:
            file.file.close()

    @api.get("/api/v1/analysis", response_model=list[AnalysisSummary])
    def history(
        request: Request,
        limit: Annotated[int, Query(ge=1, le=100)] = 20,
        offset: Annotated[int, Query(ge=0)] = 0,
    ) -> list[AnalysisSummary]:
        return request.app.state.service.database.list(limit, offset)

    @api.post("/api/v1/analyze/video", status_code=202)
    def analyze_video(request: Request, file: UploadFile) -> dict:
        try:
            return enqueue_video(
                settings,
                request.app.state.service.database,
                file.filename,
                file.content_type,
                file.file,
            )
        finally:
            file.file.close()

    @api.get("/api/v1/jobs/{job_id}")
    def get_job(job_id: UUID, request: Request) -> dict:
        return job_state(request.app.state.service.database, str(job_id), settings)

    @api.get("/api/v1/analysis/{analysis_id}", response_model=AnalysisResult | AnalysisState)
    def get_analysis(analysis_id: UUID, request: Request) -> AnalysisResult | AnalysisState:
        record = request.app.state.service.database.get(str(analysis_id))
        if record is None:
            raise ServiceError(404, "analysis_not_found", "Analysis does not exist.")
        return record

    @api.get("/api/v1/analysis/{analysis_id}/artifacts/{name}")
    def artifact(analysis_id: UUID, name: str, request: Request) -> FileResponse:
        path, media_type = request.app.state.service.artifact(str(analysis_id), name)
        return FileResponse(path, media_type=media_type, filename=name)

    @api.post("/api/v1/analysis/{analysis_id}/report")
    def generate_report(analysis_id: UUID, request: Request) -> dict:
        return request.app.state.reports.generate(str(analysis_id))

    @api.get("/api/v1/analysis/{analysis_id}/report")
    def download_report(analysis_id: UUID, request: Request) -> FileResponse:
        path = request.app.state.reports.download(str(analysis_id))
        return FileResponse(
            path, media_type="application/pdf", filename=f"analysis-{analysis_id}.pdf"
        )

    return api


app = create_app()
