from pathlib import Path
from typing import Literal

from dotenv import dotenv_values
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[3]
MODEL_REPOSITORY = "honi05/deepfake-detection"
MODEL_REVISION = "a64cf6f9e166fb166db322b6729a6b5788ec80b2"
MODEL_FILENAME = "best_model.pt"
MODEL_SHA256 = "c5ee7e80ee76709c5553171dd70d2b6ca74f31abf42f862532fbf37fead3f700"
MODEL_SOURCE_REVISION = "d3d1585073033042da21c4b9cbb23a2a3bee9f60"
PREPROCESSING_VERSION = "celebdf-upstream-jpeg-v1"


class Settings(BaseModel):
    model_path: Path = ROOT / "models" / MODEL_FILENAME
    device: Literal["cpu", "cuda"] = "cpu"
    torch_threads: int = Field(default=4, ge=1, le=64)
    max_image_mb: float = Field(default=20, gt=0, le=1024)
    max_image_dimension: int = Field(default=4096, ge=32, le=16384)
    max_image_pixels: int = Field(default=16_000_000, ge=1024, le=100_000_000)
    max_faces: int = Field(default=10, ge=1, le=100)
    min_face_pixels: int = Field(default=40, ge=12)
    min_face_confidence: float = Field(default=0.90, ge=0, le=1)
    min_blur_variance: float = Field(default=0, ge=0)
    output_dir: Path = ROOT / "data" / "jobs"
    database_path: Path = ROOT / "data" / "analyses.sqlite3"
    upload_dir: Path = ROOT / "data" / "uploads"
    report_dir: Path = ROOT / "data" / "reports"
    api_port: int = Field(default=8000, ge=1, le=65535)
    web_port: int = Field(default=3000, ge=1, le=65535)
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    max_video_mb: float = Field(default=100, gt=0, le=1024)
    max_video_seconds: float = Field(default=60, gt=0, le=600)
    video_sample_fps: float = Field(default=1, ge=0.1, le=10)
    max_video_samples: int = Field(default=300, ge=1, le=3000)
    review_threshold: float = Field(default=0.5, ge=0, le=1)
    redis_url: str = "redis://127.0.0.1:6379/0"
    rq_queue: str = "deepfake-video"

    def public_dict(self) -> dict:
        return self.model_dump(
            mode="json",
            exclude={
                "model_path",
                "output_dir",
                "database_path",
                "upload_dir",
                "redis_url",
                "report_dir",
            },
        )

    @classmethod
    def from_environment(cls) -> "Settings":
        import os

        values = {**dotenv_values(ROOT / ".env"), **os.environ}
        settings = cls.model_validate(
            {name: values[name.upper()] for name in cls.model_fields if name.upper() in values}
        )
        for name in ("model_path", "output_dir", "database_path", "upload_dir", "report_dir"):
            path = getattr(settings, name)
            if not path.is_absolute():
                setattr(settings, name, ROOT / path)
        return settings
