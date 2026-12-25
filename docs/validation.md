# Working prototype validation

Validated on 2026-10-04, application versions 0.7.0 and 0.7.1, Windows, Python 3.11.9,
CPU PyTorch 2.6.0+cpu, the pinned pretrained checkpoint and an actual local Redis
server. These are functional/software checks, not detector accuracy estimates.

## Version 0.7.1 reliability and startup checks

| Check | Result |
| --- | --- |
| `uv run pytest --run-integration --run-queue -q` | 81 passed in 33.08 seconds |
| `pnpm --dir apps/web test:e2e` | 13 passed in 23.7 seconds |
| Ruff lint and formatting | Passed; 47 Python files formatted |
| Frontend TypeScript and ESLint | Passed |
| `pnpm --dir apps/web build` | Production build passed after the final frontend change |
| Live status CLI | Checkpoint, version 0.7.1 API/CORS, frontend, Redis and local worker checks passed |
| Production launcher smoke test | Started API, real RQ worker and production frontend on port 3101; verified readiness and stopped its own services |
| Repeated launcher invocation | Reused healthy services without creating duplicates or stopping them |

The smoke test left the previously running Redis and port-3000 frontend intact.
Normal one-terminal startup then started the API and worker while reusing those
services. The launcher saves child-service output in ignored `data/logs`.

New database tests check that polling failure reconciliation cannot overwrite a
completed record and that unfinished failures preserve progress counts. API tests
check configured capabilities without exposing storage paths. Browser tests check
custom upload limits, clearing a rejected replacement selection, settings outage
recovery (including tab changes) and retrieval recovery for an actual saved
analysis. These tests deliberately abort network retrieval and vary capabilities
configuration; classifier predictions and queue behavior remain real.

The first browser run passed 11 tests and exposed two retry-test setup failures:
React development effects made duplicate requests, so failing only the first
request immediately restored connectivity. The corrected tests hold the network
outage until the error is visible, restore connectivity and exercise Retry.
The full 13-test rerun passed. Backend and browser inference suites ran sequentially.

## Version 0.7.0 completed-phase checks

| Check | Result |
| --- | --- |
| `uv run pytest --run-integration --run-queue -q` | 76 passed in 26.95 seconds |
| `pnpm --dir apps/web test:e2e` | 10 passed in 25.7 seconds |
| Ruff lint | Passed |
| Ruff formatting | All 43 Python files formatted |
| Frontend TypeScript and ESLint | Passed |
| `pnpm --dir apps/web build` | Production build passed |
| `uv sync --locked` | Passed |
| `pnpm --dir apps/web install --frozen-lockfile` | Passed |
| Live health | HTTP 200, version 0.7.0, verified checkpoint, CPU model loaded |

The final backend and browser suites ran sequentially. A concurrent rerun produced
queue/PDF request timing failures. Isolated queue and PDF checks passed; after saving
background service output to local log files, the full sequential checks passed.
This record establishes the stated local setup, not high-load or production reliability.
The developer-started API and worker logs are in ignored `data/api.log` and
`data/worker.log`; ordinary terminal startup commands remain those in README.

## Required workflows

| Definition-of-done workflow | Observed behavior |
| --- | --- |
| Authentic portrait upload | Real face detection, raw model logit and numeric uncalibrated score; independent crop and original shown |
| Known manipulated portrait | Documented AI-edited fixture runs actual inference, shows its low score and exports PDF; no forced fake label |
| Short MP4 | Real Redis/RQ job, sampled timestamps at 0/1/2 seconds, three usable frames, all per-face results, timeline and statistics |
| No-face image | Explicit `no_face`, no classifier score; no definitive verdict |
| Unsupported/corrupted input | API validation errors and browser upload error without a fabricated result |
| Input SHA-256 | Preserved unchanged bytes match the stored hash; safe artifact download verified |
| Analysis PDF | Input/checkpoint identity, preprocessing, coverage, raw outputs, frame thumbnails and limitations verified by PDF extraction |
| Restart | SQLite analysis/report metadata and original artifacts remain retrievable; queued videos survive API restart |

Additional checks cover rejected small faces, separate selectable results for two
faces, model-load errors, MIME/extension mismatches, byte/dimension/duration limits,
multipart limits without Content-Length, artifact path traversal, CORS, failed RQ
jobs, report integrity/idempotency and long-table PDF pagination. Browser checks
verify timestamp seeking, mobile overflow, history/reload and included demos.

## Evaluation and demonstration interpretation

The evaluator CLI ran against a two-image original/known-edit fixture directory and
produced real labeled predictions, metrics and reproduction settings. Those two
correlated examples only verify metric plumbing; their numbers are not valid estimates
of population performance. Undefined ratios remain null. Unit tests independently
check confusion counts, tied-score ROC AUC and invalid data, and an actual-inference
test checks multi-face exclusion and duplicate rejection.

The known edited image score was approximately 0.002675; its derived static video also
had low scores. The application preserves this limitation. These assets demonstrate
inference on edited inputs; they do not establish reliable manipulation detection or
temporal generalization. A representative permission-cleared, source-disjoint evaluation
dataset is still required before making any accuracy claim. See [evaluation](evaluation.md)
and [demo provenance, generation prompt and preparation](demo.md).

No API predictions, queues or model responses were simulated. Explicit numerical
fixtures in unit tests validate formulas only. CUDA, production concurrency, audio
deepfake detection, calibration and reliable identity tracking remain unverified or
outside this prototype's scope.
