import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from app.schemas import AnalysisResult, AnalysisState, AnalysisSummary, ErrorDetail


class Database:
    """Indexed analysis metadata and complete typed results; no ORM is required."""

    def __init__(self, path: Path) -> None:
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as connection:
            connection.execute("PRAGMA journal_mode=WAL")
            connection.executescript("""
                CREATE TABLE IF NOT EXISTS analyses (
                    id TEXT PRIMARY KEY,
                    status TEXT NOT NULL,
                    filename TEXT NOT NULL,
                    sha256 TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    completed_at TEXT,
                    record_json TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS analyses_created ON analyses(created_at DESC);
                CREATE INDEX IF NOT EXISTS analyses_sha256 ON analyses(sha256);
                CREATE TABLE IF NOT EXISTS video_jobs (
                    analysis_id TEXT PRIMARY KEY REFERENCES analyses(id),
                    stage TEXT NOT NULL,
                    processed_frames INTEGER NOT NULL DEFAULT 0,
                    total_frames INTEGER NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS reports (
                    analysis_id TEXT PRIMARY KEY REFERENCES analyses(id),
                    created_at TEXT NOT NULL,
                    sha256 TEXT NOT NULL,
                    analysis_sha256 TEXT NOT NULL
                );
            """)

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def create(self, record: AnalysisState) -> None:
        with self.connect() as connection:
            connection.execute(
                "INSERT INTO analyses VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    record.id,
                    record.status,
                    record.input["filename"],
                    record.input["sha256"],
                    record.created_at,
                    record.completed_at,
                    record.model_dump_json(),
                ),
            )

    def update(self, record: AnalysisState | AnalysisResult) -> None:
        with self.connect() as connection:
            cursor = connection.execute(
                "UPDATE analyses SET status=?, completed_at=?, record_json=? WHERE id=?",
                (record.status, record.completed_at, record.model_dump_json(), record.id),
            )
            if cursor.rowcount != 1:
                raise KeyError(record.id)

    def get(self, analysis_id: str) -> AnalysisState | AnalysisResult | None:
        with self.connect() as connection:
            row = connection.execute(
                "SELECT record_json FROM analyses WHERE id=?",
                (analysis_id,),
            ).fetchone()
        if row is None:
            return None
        data = json.loads(row["record_json"])
        schema = (
            AnalysisState
            if data["status"] in {"pending", "processing", "failed"}
            else AnalysisResult
        )
        return schema.model_validate(data)

    def list(self, limit: int, offset: int) -> list[AnalysisSummary]:
        with self.connect() as connection:
            rows = connection.execute(
                "SELECT id, status, filename, sha256, created_at, completed_at FROM analyses "
                "ORDER BY created_at DESC, id DESC LIMIT ? OFFSET ?",
                (limit, offset),
            ).fetchall()
        return [AnalysisSummary.model_validate(dict(row)) for row in rows]

    def recover_interrupted(self) -> int:
        """Single API process only: unfinished jobs from a previous run become failures."""
        with self.connect() as connection:
            rows = connection.execute(
                "SELECT record_json FROM analyses WHERE status IN ('pending', 'processing') "
                "AND id NOT IN (SELECT analysis_id FROM video_jobs)"
            ).fetchall()
            for row in rows:
                record = AnalysisState.model_validate_json(row["record_json"])
                record.status = "failed"
                record.completed_at = datetime.now(UTC).isoformat()
                record.error = ErrorDetail(
                    code="processing_interrupted",
                    message="Previous API process stopped before "
                    "analysis completed. Upload again to retry.",
                    analysis_id=record.id,
                )
                connection.execute(
                    "UPDATE analyses SET status=?, completed_at=?, record_json=? WHERE id=?",
                    (record.status, record.completed_at, record.model_dump_json(), record.id),
                )
        return len(rows)

    def create_job(self, analysis_id: str, total: int) -> None:
        with self.connect() as connection:
            connection.execute(
                "INSERT INTO video_jobs VALUES (?, 'queued', 0, ?)", (analysis_id, total)
            )

    def update_job(self, analysis_id: str, stage: str, processed: int, total: int) -> None:
        with self.connect() as connection:
            connection.execute(
                "UPDATE video_jobs SET stage=?, processed_frames=?, total_frames=? "
                "WHERE analysis_id=?",
                (stage, processed, total, analysis_id),
            )

    def get_job(self, analysis_id: str) -> dict | None:
        with self.connect() as connection:
            row = connection.execute(
                "SELECT * FROM video_jobs WHERE analysis_id=?", (analysis_id,)
            ).fetchone()
        return dict(row) if row else None

    def fail_unfinished_job(self, record: AnalysisState) -> bool:
        """Reconcile a stopped queue job without overwriting a concurrently finished result."""
        if record.status != "failed":
            raise ValueError("Reconciliation requires a failed record.")
        with self.connect() as connection:
            cursor = connection.execute(
                "UPDATE analyses SET status=?, completed_at=?, record_json=? WHERE id=? "
                "AND status IN ('pending', 'processing')",
                (record.status, record.completed_at, record.model_dump_json(), record.id),
            )
            if cursor.rowcount:
                connection.execute(
                    "UPDATE video_jobs SET stage='failed' WHERE analysis_id=?", (record.id,)
                )
        return bool(cursor.rowcount)

    def save_report(self, identifier: str, created: str, digest: str, analysis_digest: str) -> None:
        with self.connect() as connection:
            connection.execute(
                "INSERT OR REPLACE INTO reports VALUES (?, ?, ?, ?)",
                (identifier, created, digest, analysis_digest),
            )

    def get_report(self, identifier: str) -> dict | None:
        with self.connect() as connection:
            row = connection.execute(
                "SELECT * FROM reports WHERE analysis_id=?", (identifier,)
            ).fetchone()
        return dict(row) if row else None
