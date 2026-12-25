# Background video jobs

MP4 uploads are validated, hashed and preserved before a real Redis/RQ job is queued. The API returns HTTP 202 with `job_id` and `analysis_id`. Poll `GET /api/v1/jobs/{id}` for queued, processing, completed or failed status and actual sampled-frame progress. The complete record remains in SQLite across API restarts. Failed jobs keep the original media and a safe error message.

`uv run python scripts/start.py` starts missing local services and
reuses working ones. `uv run python scripts/status.py` reports Redis availability,
queue length and registered local worker process status without creating jobs.

For separate terminals, start Redis and the worker:

```powershell
docker compose up -d redis
uv run python scripts/run_worker.py
```

If Docker is unavailable on Windows, an optional local community build is provided:

```powershell
uv run python scripts/download_local_redis.py
uv run python scripts/run_local_redis.py
```

The download script pins the [redis-windows 8.10.2 MSYS2 release](https://github.com/redis-windows/redis-windows/releases/tag/8.10.2) and checks its published SHA-256 before extraction. This is a community Windows port, not an official Redis Windows distribution. The archive and its bundled README remain under ignored `tools/redis`; consult the release repository and upstream Redis terms before redistributing binaries. Persistent AOF files stay under ignored `data/redis`. Redis binds to loopback only; this prototype is for a trusted local machine.

The Linux worker uses standard RQ process isolation. Windows uses `SimpleWorker` with `TimerDeathPenalty`, following [RQ's Windows testing instructions](https://python-rq.org/docs/testing/): the pinned SpawnWorker currently fails on Windows due to Unix-only process monitoring. Jobs still execute asynchronously in a separate worker process using the real Redis queue. As documented by [RQ](https://python-rq.org/docs/workers/), SimpleWorker has no periodic execution heartbeat or per-job process isolation. Use one worker for this local prototype and restart it after code changes. Job timeouts are 20 minutes; Python timer interruption can be delayed inside native inference code. The polling endpoint marks failed/stopped/canceled, missing, or overdue jobs failed. Re-upload to retry; automatic retries are deliberately disabled.

All queue payloads use JSON serialization. Model paths/configuration are local worker inputs; Redis credentials are excluded from records and queued configuration. Queue availability does not imply a worker is running: queued videos wait until a worker starts. Worker logs contain diagnostic exceptions; browser errors do not expose local paths.

Polling reconciles failures using a conditional SQLite update that only applies
to pending/processing analyses. If the worker finishes while polling checks Redis,
the completed result wins and is reloaded. Progress and terminal results cannot
be replaced by that stale failure check. Overdue recovery uses the same 20-minute
timeout as enqueueing, with a 60-second recovery grace period.

With Redis running, verify actual queue transitions and inference:

```powershell
uv run pytest tests/test_jobs.py --run-queue -q
```
