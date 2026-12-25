# Image API and later extensions

The image endpoints below remain synchronous. MP4 uploads now use
`POST /api/v1/analyze/video` (HTTP 202) and `GET /api/v1/jobs/{id}`; see [jobs](jobs.md).
Video originals, frames and crops use the same allowlisted artifact route.
`POST /api/v1/analysis/{id}/report` generates a persisted PDF; GET downloads it;
see [reports](reports.md). Local portrait/control-video and optional AI-edited demo
endpoints are available under `/api/v1/demo/`; see [demo provenance](demo.md).

Start `uv run python scripts/run_api.py` and visit http://127.0.0.1:8000/docs.
This server binds to localhost, uses the verified pretrained model, and requires no cloud runtime.
Uploads use multipart field `file`, as in the [FastAPI file-upload API](https://fastapi.tiangolo.com/tutorial/request-files/).

Configuration: `API_PORT`, `DATABASE_PATH`, `UPLOAD_DIR`, `OUTPUT_DIR`, image limits and
the existing model settings. `CORS_ORIGINS` is a comma-separated explicit allowlist,
implemented with [FastAPI CORS middleware](https://fastapi.tiangolo.com/tutorial/cors/).
No wildcard credentials or public hosting is configured.

All accepted inputs are hashed before inference. Originals remain unchanged at
`OUTPUT_DIR/<uuid>/original.<extension>`. Crops and `analysis.json` are retained beside
the original. `UPLOAD_DIR` contains temporary staging, removed when a request finishes.
No filesystem paths are returned to clients. Metadata and results persist in SQLite.

## Endpoints and states

| Endpoint | Behavior |
| --- | --- |
| GET /health | Checkpoint hash verification and model-loaded state |
| GET /api/v1/capabilities | Configured image/video limits and known demo availability; no local paths or credentials |
| POST /api/v1/analyze/image | Validated JPG/JPEG/PNG upload and actual per-face inference |
| GET /api/v1/analysis/{id} | Persisted completed, inconclusive, processing or failed record |
| GET /api/v1/analysis | Paginated history, newest first; limit 1–100 and offset |
| GET /api/v1/analysis/{id}/artifacts/{name} | Only artifact names retained in that analysis |

States: pending, processing, completed, no_face, insufficient_quality, failed.
No-face/quality states produce no invented predictions. Successful JSON preserves
the CLI schema, with a completion time and declared input MIME type added.

Capabilities contain `image.max_upload_bytes`, `image.max_dimension`,
`image.max_pixels`, `video.max_upload_bytes`, `video.max_duration_seconds`,
`video.sample_fps` and the `demos` availability flags `portrait`, `video`,
`edited_portrait`, `edited_video`. The upload interface uses these settings;
backend validation remains authoritative.

Errors use `{"error": {"code": "...", "message": "...", "analysis_id": null}}`.
On an inference failure, the 503 error includes a real analysis ID whose failed record
can be retrieved. Invalid uploads are rejected before creating an analysis record.
Detailed model/storage exceptions remain in local logs, not public error messages.

## Persistence, security and privacy

The single Analysis table indexes ID, timestamp and SHA-256 and retains the full typed
result as JSON. This preserves separate face predictions without a speculative ORM.
Restarting retains completed results. Pending/processing records from a stopped API
are marked failed; retry requires a fresh upload. Use one API process, not multiple workers.

Extension, declared MIME, decoded format, dimensions, file bytes and complete multipart
bytes are checked. The body ceiling includes 64 KiB multipart overhead and also applies
without Content-Length. Generated names and allowlisted resolved paths prevent traversal.
Files are decoded as images, never executed. This local prototype has no authentication,
automatic retention or encrypted storage; manually remove records/media when no longer needed.

## Validation

51 backend tests passed at the end of Phase 2, including actual checkpoint inference,
original/crop/JSON retrieval, process-restart persistence, rejected MIME/signatures,
oversize and chunked uploads, no-face results, failed-model persistence and CORS behavior.
A live server upload of the included portrait returned one numeric face score; stopping
and restarting Uvicorn retained that result and its original bytes.
