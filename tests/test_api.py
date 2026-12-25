import io
from pathlib import Path
from uuid import uuid4

import pytest
from app.config import Settings
from app.main import create_app
from fastapi.testclient import TestClient
from PIL import Image


@pytest.fixture
def api_settings(tmp_path: Path) -> Settings:
    return Settings(
        output_dir=tmp_path / "jobs",
        database_path=tmp_path / "analyses.sqlite3",
        upload_dir=tmp_path / "staging",
    )


@pytest.fixture
def client(api_settings):
    with TestClient(create_app(api_settings)) as client:
        yield client


def png_bytes(size=(64, 64)) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", size, "white").save(buffer, format="PNG")
    return buffer.getvalue()


def test_health_and_documented_upload(client):
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["checkpoint_verified"] is True
    assert health.json()["model_loaded"] is False
    assert "model_path" not in health.text
    assert client.get("/docs").status_code == 200
    assert "/api/v1/analyze/image" in client.get("/openapi.json").json()["paths"]


def test_capabilities_reflect_custom_limits_without_exposing_storage_or_credentials(api_settings):
    api_settings.max_image_mb = 2.5
    api_settings.max_video_mb = 3
    api_settings.max_video_seconds = 7
    api_settings.redis_url = "redis://user:private-password@127.0.0.1:1/0"
    with TestClient(create_app(api_settings)) as client:
        response = client.get("/api/v1/capabilities")
        assert response.status_code == 200
        limits = response.json()
        assert limits["image"]["max_upload_bytes"] == 2.5 * 1024 * 1024
        assert limits["video"]["max_upload_bytes"] == 3 * 1024 * 1024
        assert limits["video"]["max_duration_seconds"] == 7
        assert all(isinstance(value, bool) for value in limits["demos"].values())
        assert "private-password" not in response.text
        assert str(api_settings.output_dir) not in response.text


@pytest.mark.parametrize(
    "name,mime",
    [
        ("test.mp4", "video/mp4"),
        ("test.png", "image/jpeg"),
        ("test.jpg", "application/octet-stream"),
        ("test.exe", "image/png"),
    ],
)
def test_unsupported_extension_or_mime(client, name, mime):
    response = client.post("/api/v1/analyze/image", files={"file": (name, png_bytes(), mime)})
    assert response.status_code == 415
    assert response.json()["error"]["code"] == "unsupported_media"
    assert client.get("/api/v1/analysis").json() == []


@pytest.mark.parametrize("data", [b"", b"invalid image bytes"])
def test_empty_or_corrupt_image(client, api_settings, data):
    response = client.post("/api/v1/analyze/image", files={"file": ("bad.png", data, "image/png")})
    assert response.status_code == 400
    assert response.json()["error"]["code"] in {"empty_upload", "invalid_image"}
    assert client.get("/api/v1/analysis").json() == []
    assert list(api_settings.upload_dir.iterdir()) == []


def test_file_signature_must_match_extension(client):
    response = client.post(
        "/api/v1/analyze/image",
        files={"file": ("not-jpeg.jpg", png_bytes(), "image/jpeg")},
    )
    assert response.status_code == 400
    assert "contents do not match" in response.json()["error"]["message"]


def test_dimension_limit(api_settings):
    api_settings.max_image_dimension = 64
    with TestClient(create_app(api_settings)) as client:
        response = client.post(
            "/api/v1/analyze/image",
            files={"file": ("large.png", png_bytes((128, 128)), "image/png")},
        )
        assert response.status_code == 400
        assert "dimension limit" in response.json()["error"]["message"]


def test_file_size_limit(api_settings):
    api_settings.max_image_mb = 0.001
    with TestClient(create_app(api_settings)) as client:
        response = client.post(
            "/api/v1/analyze/image",
            files={"file": ("huge.png", b"x" * 2048, "image/png")},
        )
        assert response.status_code == 413
        assert client.get("/api/v1/analysis").json() == []


def test_chunked_body_limit_without_content_length(api_settings):
    api_settings.max_image_mb = 0.001

    def chunks():
        yield b'--example\r\nContent-Disposition: form-data; name="file"; filename="big.png"\r\n'
        yield b"Content-Type: image/png\r\n\r\n"
        for _ in range(80):
            yield b"x" * 1024
        yield b"\r\n--example--\r\n"

    with TestClient(create_app(api_settings)) as client:
        response = client.post(
            "/api/v1/analyze/image",
            content=chunks(),
            headers={"Content-Type": "multipart/form-data; boundary=example"},
        )
        assert response.status_code == 413
        assert response.json()["error"]["code"] == "upload_too_large"
        assert client.get("/api/v1/analysis").json() == []


def test_required_file_and_identifiers(client):
    assert client.post("/api/v1/analyze/image").status_code == 422
    assert client.get("/api/v1/analysis/not-a-uuid").status_code == 422
    response = client.get(f"/api/v1/analysis/{uuid4()}")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "analysis_not_found"
    assert client.get("/api/v1/analysis?limit=1000").status_code == 422


def test_cors_origin_allowlist(client):
    allowed = client.options(
        "/api/v1/analyze/image",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:3000"
    rejected = client.options(
        "/api/v1/analyze/image",
        headers={
            "Origin": "https://untrusted.example",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert rejected.status_code == 400
    assert "access-control-allow-origin" not in rejected.headers


def test_no_face_persists_without_model_and_cleans_staging(api_settings):
    api_settings.model_path = api_settings.output_dir / "missing.pt"
    with TestClient(create_app(api_settings)) as client:
        assert client.get("/health").json()["status"] == "degraded"
        original = png_bytes()
        response = client.post(
            "/api/v1/analyze/image",
            files={"file": ("../../blank.png", original, "image/png")},
        )
        assert response.status_code == 200
        result = response.json()
        assert result["status"] == "no_face"
        assert result["faces"] == []
        assert result["model"] is None
        assert result["input"]["filename"] == "blank.png"
        assert result["completed_at"] is not None
        artifact = client.get(f"/api/v1/analysis/{result['id']}/artifacts/original.png")
        assert artifact.content == original
        assert client.get(f"/api/v1/analysis/{result['id']}").json() == result
        assert list(api_settings.upload_dir.iterdir()) == []
        assert (
            client.get(f"/api/v1/analysis/{result['id']}/artifacts/not-allowed.txt").status_code
            == 404
        )


@pytest.mark.integration
def test_real_image_api_artifacts_hash_and_restart(api_settings, portrait):
    import hashlib

    with TestClient(create_app(api_settings)) as client:
        original = portrait.read_bytes()
        response = client.post(
            "/api/v1/analyze/image",
            files={"file": (r"C:\unsafe\astronaut.png", original, "image/png")},
        )
        assert response.status_code == 200, response.text
        result = response.json()
        assert result["status"] == "completed"
        assert result["input"]["filename"] == "astronaut.png"
        assert result["input"]["sha256"] == hashlib.sha256(original).hexdigest()
        assert result["coverage"]["analyzed_faces"] == 1
        assert 0 <= result["faces"][0]["manipulation_score"] <= 1
        assert result["faces"][0]["raw_logit"] is not None
        assert str(api_settings.output_dir) not in response.text
        base = f"/api/v1/analysis/{result['id']}/artifacts/"
        assert client.get(base + "original.png").content == original
        crop = client.get(base + result["faces"][0]["crop_artifact"])
        assert Image.open(io.BytesIO(crop.content)).size == (224, 224)
        assert client.get(base + "analysis.json").json() == result
        assert client.get(base + "best_model.pt").status_code == 404
        assert client.get(base + "%2E%2E%2F%2E%2E%2Fpyproject.toml").status_code == 404
        assert client.get("/health").json()["model_loaded"] is True
    with TestClient(create_app(api_settings)) as restarted:
        assert restarted.get(f"/api/v1/analysis/{result['id']}").json() == result
        history = restarted.get("/api/v1/analysis?limit=1").json()
        assert history[0]["id"] == result["id"]
        assert restarted.get(base + "original.png").content == original


@pytest.mark.integration
def test_inference_failure_is_recorded_without_exposing_paths(api_settings, portrait):
    api_settings.model_path = api_settings.upload_dir / "missing.pt"
    with TestClient(create_app(api_settings)) as client:
        response = client.post(
            "/api/v1/analyze/image",
            files={"file": ("face.png", portrait.read_bytes(), "image/png")},
        )
        assert response.status_code == 503
        error = response.json()["error"]
        assert error["code"] == "inference_failed"
        assert str(api_settings.model_path) not in response.text
        persisted = client.get(f"/api/v1/analysis/{error['analysis_id']}").json()
        assert persisted["status"] == "failed"
        assert persisted["error"] == error
        original = client.get(f"/api/v1/analysis/{error['analysis_id']}/artifacts/original.png")
        assert original.content == portrait.read_bytes()
        assert list(api_settings.upload_dir.iterdir()) == []
