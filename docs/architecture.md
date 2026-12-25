# Architecture

The frontend sends multipart uploads to a loopback FastAPI process. Images use a synchronous reusable Analyzer behind an inference lock. Validated MP4s are hashed and preserved before a real Redis/RQ job is enqueued; a separate worker samples and analyzes frames. The browser polls persisted progress and results. There is no cloud runtime.

```text
Next.js / CLI
  -> validation and SHA-256
  -> unchanged local original
  -> image decode / FFmpeg validation and OpenCV sampled frames
  -> pretrained MTCNN face detection
  -> independent quality and limit decisions
  -> exact upstream crop, JPEG round-trip and normalization
  -> hash-verified EfficientNet-B4 PyTorch checkpoint inference
  -> full face/frame records, artifacts and SQLite persistence
  -> inspection UI / JSON / stored PDF
```

Analyzer.analyze_faces is shared by images and video frames. Detector/classifier load lazily within the Analyzer; no classifier runs for frames without usable faces. Every detected face retains a prediction or rejection reason. Face IDs are local indices, not identity assertions.

Video sampling retains frame numbers, decoder timestamps (explicitly marked if estimated), every attempted frame and frame-local faces. The review score is explicitly maximum analyzed face score per frame. A pure tested function calculates median/max/P90 and threshold fraction across usable frame maxima. All individual scores remain available.

SQLite uses WAL, indexed analyses and complete typed JSON records. Frame/face/prediction data remain structured within those records; separate cross-analysis tables are unnecessary for this prototype. video_jobs stores actual stage/sample counts. reports associates generation time, PDF hash and source-record hash with the analysis. Connections are closed after transactions and queries are parameterized.

API startup marks unfinished synchronous image requests interrupted. It leaves independently queued video records intact. Job polling reconciles Redis failure/cancellation/disappearance and jobs exceeding their timeout. Jobs are not automatically retried. Redis queue payloads use JSON. Windows uses a documented SimpleWorker workaround; Linux uses RQ process isolation. See [jobs](jobs.md). Run one API process and one worker for this local prototype.

Reconciliation marks a job failed only while its SQLite record remains pending or processing, then rereads the current result and progress. A worker completion that occurs during a Redis status query therefore cannot be overwritten by a stale failure update.

The one-terminal launcher checks readiness, reuses recognized services and starts missing ones. It retains handles for only its own child processes and stops those on exit. Read-only diagnostics verify checkpoint integrity, API version/CORS, frontend response, Redis and a registered local worker process. Worker process registration is a local readiness check, not a guarantee of production liveness. The upload interface retrieves configured limits and demo availability from a separate capabilities endpoint.

Originals, crops, frame images and JSON reside in generated UUID directories. Filenames exposed to the browser contain no local paths. Artifact routes require a persisted record, an allowlisted filename and resolved containment under storage. Temporary upload staging is cleaned after every request. PDFs are generated from completed stored results, paginate all scores and embed at most three top-frame thumbnails; report metadata survives restarts.

Deterministic algorithms and fixed seeds are enabled, CPU thread count is recorded and preprocessing uses no random augmentation. Repeatability is tested within tolerance, not guaranteed bit-for-bit across platforms. Missing/wrong-hash checkpoints stop inference, and no initialized/random substitute exists.

