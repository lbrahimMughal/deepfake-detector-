from uuid import uuid4

from app.database import Database
from app.schemas import AnalysisResult, AnalysisState, ErrorDetail


def make_record(status="pending") -> AnalysisState:
    return AnalysisState(
        id=str(uuid4()),
        status=status,
        created_at="2026-10-04T00:00:00+00:00",
        application_version="0.2.0",
        input={"filename": "input.png", "sha256": "test-hash"},
        model={"inference_status": "not_completed"},
        configuration={},
    )


def test_pending_processing_failure_recovery_and_restart(tmp_path):
    path = tmp_path / "analysis.sqlite3"
    database = Database(path)
    record = make_record()
    database.create(record)
    assert database.get(record.id).status == "pending"
    record.status = "processing"
    database.update(record)
    assert database.get(record.id).status == "processing"
    restarted = Database(path)
    assert restarted.recover_interrupted() == 1
    failed = restarted.get(record.id)
    assert failed.status == "failed"
    assert failed.error.code == "processing_interrupted"
    assert failed.completed_at is not None
    assert restarted.recover_interrupted() == 0
    assert Database(path).get(record.id).model_dump() == failed.model_dump()


def test_parameterized_identifier_lookup_and_pagination(tmp_path):
    database = Database(tmp_path / "analysis.sqlite3")
    records = [make_record() for _ in range(3)]
    for record in records:
        database.create(record)
    assert database.get("' OR 1=1 --") is None
    first = database.list(2, 0)
    second = database.list(2, 2)
    assert len(first) == 2 and len(second) == 1
    assert len({record.id for record in first + second}) == 3


def completed_without_faces(state):
    return AnalysisResult(
        id=state.id,
        status="no_face",
        created_at=state.created_at,
        application_version=state.application_version,
        input=state.input,
        model=None,
        detector={},
        preprocessing={},
        configuration={},
        software={},
        faces=[],
        coverage={"detected_faces": 0, "analyzed_faces": 0},
        processing_time_ms=0,
        notice="Unit-test no-face record; no classifier output.",
    )


def test_reconciliation_cannot_overwrite_a_concurrently_finished_result(tmp_path):
    database = Database(tmp_path / "db.sqlite3")
    snapshot = make_record("processing")
    database.create(snapshot)
    database.create_job(snapshot.id, 3)
    database.update_job(snapshot.id, "detecting_faces", 2, 3)
    finished = completed_without_faces(snapshot)
    Database(database.path).update(finished)
    database.update_job(snapshot.id, "completed", 3, 3)
    snapshot.status = "failed"
    assert database.fail_unfinished_job(snapshot) is False
    assert database.get(snapshot.id).model_dump() == finished.model_dump()
    assert database.get_job(snapshot.id)["stage"] == "completed"


def test_unfinished_job_failure_updates_status_and_stage_atomically(tmp_path):
    database = Database(tmp_path / "db.sqlite3")
    state = make_record("processing")
    database.create(state)
    database.create_job(state.id, 5)
    database.update_job(state.id, "extracting_frames", 2, 5)
    state.status = "failed"
    state.error = ErrorDetail(code="worker_interrupted", message="Test interruption")
    assert database.fail_unfinished_job(state) is True
    assert database.get(state.id).status == "failed"
    progress = database.get_job(state.id)
    assert progress["stage"] == "failed"
    assert progress["processed_frames"] == 2
    assert database.fail_unfinished_job(state) is False
