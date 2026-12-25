import hashlib
import io
from uuid import uuid4

import pytest
from app.config import ROOT, Settings
from app.main import create_app
from fastapi.testclient import TestClient
from PIL import Image
from pypdf import PdfReader


def report_settings(tmp_path):
    return Settings(
        output_dir=tmp_path / "jobs",
        database_path=tmp_path / "db.sqlite3",
        upload_dir=tmp_path / "uploads",
        report_dir=tmp_path / "reports",
    )


def test_inconclusive_report_escaping_hash_and_restart(tmp_path):
    settings = report_settings(tmp_path)
    buffer = io.BytesIO()
    Image.new("RGB", (64, 64), "white").save(buffer, format="PNG")
    with TestClient(create_app(settings)) as client:
        assert client.get(f"/api/v1/analysis/{uuid4()}/report").status_code == 404
        result = client.post(
            "/api/v1/analyze/image",
            files={"file": ("<b>&face.png", buffer.getvalue(), "image/png")},
        ).json()
        base = f"/api/v1/analysis/{result['id']}/report"
        assert client.get(base).status_code == 404
        metadata = client.post(base).json()
        pdf = client.get(base)
        assert pdf.status_code == 200
        assert pdf.headers["content-type"] == "application/pdf"
        assert hashlib.sha256(pdf.content).hexdigest() == metadata["sha256"]
        text = "".join(page.extract_text() for page in PdfReader(io.BytesIO(pdf.content)).pages)
        assert "<b>&face.png" in text
        assert result["input"]["sha256"] in text.replace("\n", "")
        assert "Classifier was not run" in text
        assert "not forensic proof" in text
        assert client.post(base).json() == metadata
    with TestClient(create_app(settings)) as restarted:
        assert restarted.get(base).content == pdf.content
        (settings.report_dir / f"{result['id']}.pdf").write_bytes(b"changed")
        assert restarted.get(base).status_code == 409
        assert restarted.post(base).status_code == 200
        assert restarted.get(base).content.startswith(b"%PDF")


@pytest.mark.integration
def test_actual_video_pdf_retains_model_frame_outputs_and_thumbnails(tmp_path):
    from app.database import Database
    from app.inference.analyzer import Analyzer
    from app.schemas import AnalysisState
    from app.services.report_service import ReportService

    settings = report_settings(tmp_path)
    record = Analyzer(settings).analyze_video(ROOT / "data/demo/portrait_control.mp4")
    database = Database(settings.database_path)
    database.create(
        AnalysisState(
            id=record.id,
            status="pending",
            created_at=record.created_at,
            application_version=record.application_version,
            input=record.input,
            model={},
            configuration=record.configuration,
        )
    )
    database.update(record)
    service = ReportService(settings, database)
    metadata = service.generate(record.id)
    pdf = PdfReader(service.download(record.id))
    text = "".join(page.extract_text() for page in pdf.pages).replace("\n", "")
    assert record.model["checkpoint_sha256"] in text
    assert record.input["sha256"] in text
    assert record.preprocessing["version"] in text
    assert str(record.frames[2].faces[0].raw_logit) in text
    assert "2000.000" in text
    assert "Frame maximum" in text
    assert sum(len(page.images) for page in pdf.pages) >= 1
    assert "analysis_sha256" in metadata
    # Stress pagination with repeated actual inference rows, not fabricated predictions.
    from app.services.report_service import build_report

    record.frames = record.frames * 25
    path = tmp_path / "long.pdf"
    build_report(record, path, settings.output_dir / record.id)
    assert len(PdfReader(path).pages) > 3


def test_report_requires_finished_record(tmp_path):
    from app.schemas import AnalysisState

    settings = report_settings(tmp_path)
    with TestClient(create_app(settings)) as client:
        state = AnalysisState(
            id=str(uuid4()),
            status="pending",
            created_at="2026-10-04T00:00:00Z",
            application_version="test",
            input={"filename": "clip.mp4", "sha256": "0" * 64},
            model={},
            configuration={},
        )
        client.app.state.service.database.create(state)
        assert client.post(f"/api/v1/analysis/{state.id}/report").status_code == 409
