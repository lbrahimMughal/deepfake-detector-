import os
import subprocess
import sys
import time
from uuid import uuid4

import pytest
from app.config import ROOT, Settings
from app.main import create_app
from fastapi.testclient import TestClient
from redis import Redis
from rq import Queue
from rq.serializers import JSONSerializer


def isolated_settings(tmp_path):
    return Settings(
        output_dir=tmp_path / "jobs",
        upload_dir=tmp_path / "uploads",
        database_path=tmp_path / "test.sqlite3",
        rq_queue="test-video-" + uuid4().hex,
    )


def test_queue_unavailable_and_invalid_type(tmp_path):
    settings = isolated_settings(tmp_path)
    settings.redis_url = "redis://127.0.0.1:1/0"
    with TestClient(create_app(settings)) as client:
        unsupported = client.post(
            "/api/v1/analyze/video", files={"file": ("x.exe", b"x", "video/mp4")}
        )
        assert unsupported.status_code == 415
        unavailable = client.post(
            "/api/v1/analyze/video", files={"file": ("x.mp4", b"x", "video/mp4")}
        )
        assert unavailable.status_code == 503
        assert unavailable.json()["error"]["code"] == "queue_unavailable"
        assert client.get("/api/v1/analysis").json() == []
        assert client.get(f"/api/v1/jobs/{uuid4()}").status_code == 404


@pytest.mark.queue_integration
@pytest.mark.parametrize("missing_checkpoint", [False, True])
def test_real_rq_video_transition_and_restart(tmp_path, missing_checkpoint):
    settings = isolated_settings(tmp_path)
    connection = Redis.from_url(settings.redis_url)
    connection.ping()  # This test requires a real server, never a simulated queue.
    if missing_checkpoint:
        settings.model_path = tmp_path / "missing.pt"
    queue = Queue(settings.rq_queue, connection=connection, serializer=JSONSerializer)
    original = (ROOT / "data/demo/portrait_control.mp4").read_bytes()
    try:
        with TestClient(create_app(settings)) as client:
            invalid = client.post(
                "/api/v1/analyze/video", files={"file": ("bad.mp4", b"corrupt", "video/mp4")}
            )
            assert invalid.status_code == 400
            response = client.post(
                "/api/v1/analyze/video", files={"file": ("../clip.mp4", original, "video/mp4")}
            )
            assert response.status_code == 202
            identifier = response.json()["job_id"]
            assert client.get(f"/api/v1/jobs/{identifier}").json()["status"] == "queued"
        # Restarting the API must not mark an independently queued video interrupted.
        with TestClient(create_app(settings)) as client:
            assert client.get(f"/api/v1/analysis/{identifier}").json()["status"] == "pending"
            environment = {
                **os.environ,
                "RQ_QUEUE": settings.rq_queue,
                "REDIS_URL": settings.redis_url,
            }
            with subprocess.Popen(
                [sys.executable, "scripts/run_worker.py", "--burst"],
                cwd=ROOT,
                env=environment,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            ) as worker:
                seen = set()
                deadline = time.monotonic() + 60
                while time.monotonic() < deadline:
                    state = client.get(f"/api/v1/jobs/{identifier}").json()
                    seen.add(state["status"])
                    if state["status"] in {"completed", "failed"}:
                        break
                    time.sleep(0.1)
                else:
                    worker.kill()
                    pytest.fail("Real RQ job did not finish within 60 seconds.")
                assert worker.wait(timeout=10) == 0
            assert "processing" in seen
            assert state["status"] == ("failed" if missing_checkpoint else "completed")
            result = client.get(f"/api/v1/analysis/{identifier}").json()
            assert result["input"]["filename"] == "clip.mp4"
            assert (
                client.get(f"/api/v1/analysis/{identifier}/artifacts/original.mp4").content
                == original
            )
            if not missing_checkpoint:
                assert result["coverage"]["usable_frames"] == 3
                assert all(frame["faces"][0]["raw_logit"] is not None for frame in result["frames"])
                assert state["processed_frames"] == state["total_frames"] == 3
                assert "redis_url" not in result["configuration"]
            else:
                assert result["error"]["code"] == "video_processing_failed"
                assert str(settings.model_path) not in str(result)
            job = queue.fetch_job(identifier)
            assert job is not None
            job.delete()
    finally:
        queue.delete(delete_jobs=True)
