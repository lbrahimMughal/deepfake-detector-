import os

from app.config import Settings
from app.runtime import api_status, process_alive, queue_status, web_status


def test_process_liveness_does_not_signal_or_stop_current_process():
    assert process_alive(os.getpid()) is True
    assert process_alive(-1) is False
    assert process_alive(0) is False


def test_missing_services_have_explicit_unavailable_states():
    settings = Settings(api_port=1, web_port=1, redis_url="redis://127.0.0.1:1/0")
    assert api_status(settings)["ready"] is False
    assert web_status(settings)["ready"] is False
    queue = queue_status(settings)
    assert queue["reachable"] is False
    assert queue["queued_jobs"] is None
    assert queue["workers"] == []
