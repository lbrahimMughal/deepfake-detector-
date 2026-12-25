# Deepfake Media Detector

[![License: Apache 2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB.svg)](https://www.python.org/)
[![Next.js 16](https://img.shields.io/badge/Next.js-16-black.svg)](apps/web)

An open-source, local-first app for reviewing possible **facial manipulation in images (JPG/PNG) and short videos (MP4)**.

It runs a real pretrained PyTorch model on your own machine. It finds faces, scores each face, keeps every sampled video frame, and produces downloadable JSON and PDF reports. Nothing is sent to the cloud.

> **This project is open source and we want your help.** The pipeline works end to end, but the detector is not yet a validated forensic tool. We need contributors for dataset evaluation, calibration, new models, UI work, tests and docs. See [Contributing](#contributing) and [Roadmap](#roadmap--help-wanted).

---

## Table of contents

- [What it does](#what-it-does)
- [Important limitations](#important-limitations)
- [Quick start](#quick-start)
- [How to use it](#how-to-use-it)
- [How it works](#how-it-works)
- [Configuration](#configuration)
- [Project structure](#project-structure)
- [Documentation](#documentation)
- [Contributing](#contributing)
- [Roadmap / help wanted](#roadmap--help-wanted)
- [Security and privacy](#security-and-privacy)
- [License and credits](#license-and-credits)

---

## What it does

- **Image analysis**: upload a JPG or PNG and get a separate score for every detected face.
- **Video analysis**: upload an MP4 (up to 60 seconds by default). A background worker samples frames, scores faces and reports progress while it runs.
- **Face inspection**: view the original media, face boxes, face crops, rejection reasons and raw model outputs.
- **Reports**: download the full analysis as JSON or a paginated PDF with input and model hashes.
- **History**: saved analyses stay in a local SQLite database across restarts.
- **CLI and API**: use the same pipeline from a terminal, from Python, or from HTTP endpoints.
- **One-command start**: a launcher starts Redis, the API, the worker and the web UI together.

Everything runs on CPU by default. No account, API key or internet connection is needed after the first setup.

## Important limitations

Read [docs/limitations.md](docs/limitations.md) before you trust any result.

- Scores are **uncalibrated review indicators**, not probabilities and not forensic proof.
- A high score does not prove manipulation. A low score does not prove authenticity.
- **No accuracy percentage is claimed.** The model has not been evaluated on a representative labeled dataset by this project.
- The included known AI-edited demo image gets a low score. This shows a real limitation of the checkpoint.
- Scope is facial visual manipulation only. Audio, landscapes and general AI-generated objects are out of scope.
- This is a local single-user tool. It has no authentication, encryption or automatic data retention.

## Quick start

**Requirements**

- Python 3.11 or 3.12 and [uv](https://docs.astral.sh/uv/getting-started/installation/)
- Node.js 20.9+ and pnpm 12.8.1 (`npm install -g pnpm@12.8.1`)
- Redis for video jobs: Docker, a native install, or the Windows helper script below

Run from the repository root:

```bash
# 1. Install dependencies
uv sync --locked
pnpm --dir apps/web install --frozen-lockfile

# 2. Download and verify the 73 MB model checkpoint
uv run python scripts/download_model.py

# 3. Optional: copy the settings template
cp .env.example .env

# 4. Start Redis for video jobs (pick one)
docker compose up -d redis
# Windows without Docker:
#   uv run python scripts/download_local_redis.py
#   uv run python scripts/run_local_redis.py

# 5. Start everything
uv run python scripts/start.py
```

Keep the launcher terminal open. Then open:

- Web UI: <http://127.0.0.1:3000>
- API docs: <http://127.0.0.1:8000/docs>

Check that all services are healthy from a second terminal:

```bash
uv run python scripts/status.py
```

**Demo files**

Small demo inputs are included in `data/demo/`. To rebuild or recreate them (including the optional AI-edited demo), run:

```bash
uv run python scripts/prepare_demo.py
uv run python scripts/prepare_video_demo.py
```

For a detailed Windows setup, separate-terminal commands, production builds and troubleshooting, see [docs/setup.md](docs/setup.md).

## How to use it

### Web UI

1. Open <http://127.0.0.1:3000>.
2. Choose **Image** or **Video**.
3. Upload your file, or use the included demo buttons.
4. Click **Analyze**.
5. Inspect every face and frame. Download the JSON or PDF report.

### Command line

```bash
uv run python detect_image.py data/demo/astronaut.png
uv run python detect_image.py data/demo/multiple_faces.png --json
uv run python detect_video.py data/demo/portrait_control.mp4
```

Exit codes: `0` at least one face was analyzed, `1` input/config/processing error, `2` no face found, `3` faces found but none analyzable.

### Python

```python
from app.inference.analyzer import Analyzer

analyzer = Analyzer()
result = analyzer.analyze_image("data/demo/astronaut.png")
```

### HTTP API

```bash
curl -F "file=@data/demo/astronaut.png;type=image/png" \
  http://127.0.0.1:8000/api/v1/analyze/image

curl -F "file=@data/demo/portrait_control.mp4;type=video/mp4" \
  http://127.0.0.1:8000/api/v1/analyze/video
```

Main endpoints:

| Endpoint | Purpose |
| --- | --- |
| `GET /health` | Checkpoint integrity and service status |
| `GET /api/v1/capabilities` | Upload limits and demo availability |
| `POST /api/v1/analyze/image` | Synchronous image upload |
| `POST /api/v1/analyze/video` | Queue a video job (HTTP 202) |
| `GET /api/v1/jobs/{id}` | Job status and sampled-frame progress |
| `GET /api/v1/analysis/{id}` | Full persisted result |
| `GET /api/v1/analysis?limit=20&offset=0` | Analysis history |
| `GET /api/v1/analysis/{id}/artifacts/{name}` | Original, crop, frame or JSON |
| `POST /api/v1/analysis/{id}/report` | Generate a PDF report |
| `GET /api/v1/analysis/{id}/report` | Download the PDF report |

See [docs/api.md](docs/api.md), [docs/jobs.md](docs/jobs.md) and [docs/reports.md](docs/reports.md) for details.

## How it works

```text
Browser / CLI / HTTP
  -> validate type, size and dimensions; hash the input with SHA-256
  -> keep the original file unchanged on local disk
  -> decode image, or validate MP4 and sample frames
  -> detect faces with pretrained MTCNN
  -> reject faces that fail size, confidence or blur checks
  -> crop, round-trip and normalize exactly as in the model training code
  -> run the hash-verified EfficientNet-B4 checkpoint (CPU PyTorch)
  -> store face/frame records, artifacts and SQLite metadata
  -> show results in the UI, JSON or PDF
```

- Images run synchronously in the API process.
- Videos are hashed and queued in Redis/RQ, then processed by a separate worker process.
- Every detected face keeps either its own score or its rejection reason. Scores of different people are never averaged.
- The video review score is the maximum analyzed face score in each frame. Per-frame statistics use the median, maximum, P90 and threshold-exceedance fraction.
- The checkpoint's SHA-256 is checked before inference. A missing or wrong checkpoint stops analysis; there is no random fallback.

Read more in [docs/architecture.md](docs/architecture.md), [docs/model.md](docs/model.md) and [docs/video.md](docs/video.md).

## Configuration

Copy `.env.example` to `.env` and edit values. Environment variables override the file. Common settings:

| Variable | Default | Meaning |
| --- | --- | --- |
| `MODEL_PATH` | `models/best_model.pt` | Local checkpoint path |
| `DEVICE` | `cpu` | Inference device (only CPU is tested) |
| `API_PORT` / `WEB_PORT` | `8000` / `3000` | Local service ports |
| `MAX_IMAGE_MB` | `20` | Image upload limit |
| `MAX_VIDEO_MB` | `100` | Video upload limit |
| `MAX_VIDEO_SECONDS` | `60` | Video duration limit |
| `VIDEO_SAMPLE_FPS` | `1` | Nominal video sample rate |
| `REVIEW_THRESHOLD` | `0.5` | Uncalibrated review flag |
| `REDIS_URL` | `redis://127.0.0.1:6379/0` | Redis connection |

See all variables in [.env.example](.env.example). For frontend-only settings, copy [apps/web/.env.example](apps/web/.env.example) to `apps/web/.env.local`.

## Project structure

```text
apps/web/                 Next.js, TypeScript, App Router, Tailwind CSS
services/api/app/         FastAPI, SQLite, inference, reports, RQ tasks
scripts/                  Setup, model download, launcher, status, evaluation
tests/                    Unit, integration, queue and report tests
data/demo/                Small demo images and videos
models/                   Local model checkpoint (ignored by Git)
detect_image.py           Image CLI
detect_video.py           Video CLI
docs/                     Architecture, model, API, evaluation and other guides
```

## Documentation

| Document | Content |
| --- | --- |
| [docs/setup.md](docs/setup.md) | Detailed setup, manual startup, production build, troubleshooting |
| [docs/architecture.md](docs/architecture.md) | How the components fit together |
| [docs/model.md](docs/model.md) | Model provenance, license, exact preprocessing |
| [docs/api.md](docs/api.md) | Image API, persistence and error format |
| [docs/video.md](docs/video.md) | Video sampling and aggregation |
| [docs/jobs.md](docs/jobs.md) | Redis/RQ background jobs |
| [docs/reports.md](docs/reports.md) | PDF report generation and hashes |
| [docs/frontend.md](docs/frontend.md) | Web interface behavior |
| [docs/demo.md](docs/demo.md) | Demo assets and how they were made |
| [docs/evaluation.md](docs/evaluation.md) | Evaluation protocol and metrics |
| [docs/limitations.md](docs/limitations.md) | Scientific scope and responsible use |
| [docs/validation.md](docs/validation.md) | Recorded test runs and checks |
| [CONTRIBUTING.md](CONTRIBUTING.md) | How to contribute |
| [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) | Community rules |
| [SECURITY.md](SECURITY.md) | How to report a security problem |

## Contributing

Contributions of all sizes are welcome: bug reports, docs fixes, tests, model work or UI ideas.

1. Read [CONTRIBUTING.md](CONTRIBUTING.md).
2. Open an issue or comment on an existing one so work is not duplicated.
3. Fork the repo, create a branch, make a focused change.
4. Run the checks for what you changed (see below).
5. Open a pull request with a clear description.

```bash
uv run ruff check services scripts tests detect_image.py detect_video.py
uv run ruff format --check services scripts tests detect_image.py detect_video.py
uv run pytest -q
pnpm --dir apps/web typecheck
pnpm --dir apps/web lint
```

Some tests need extra setup: queue tests need Redis, browser tests need all services running, and integration tests run real inference. See [CONTRIBUTING.md](CONTRIBUTING.md).

## Roadmap / help wanted

These areas need the most help:

- **Accuracy evaluation** on a clean, permission-cleared, source-disjoint dataset. We need a real benchmark and honest numbers.
- **Calibration** of scores so thresholds mean something.
- **Better models** and support for more manipulation types, including audio and full-video generation.
- **Identity tracking** across video frames.
- **Performance**: faster CPU inference and GPU support with validation.
- **Security hardening**: authentication, retention controls, encryption and safe multi-user deployment.
- **UI/UX**: clearer result views, score explanation, accessibility.
- **Docs and tests**: more coverage, clearer guides, sample datasets.

Open an issue with the `enhancement` label, or ask for a `good first issue`.

## Security and privacy

- Analysis runs locally. Uploaded media, face crops and reports stay on your machine.
- The prototype has no authentication or encryption. Run it on a trusted machine and keep it bound to loopback.
- Originals, crops and reports stay until you delete them manually.
- Do not use this tool to accuse, harass or make decisions about people. It is for research and education.
- To report a security problem, follow [SECURITY.md](SECURITY.md). Do not open a public issue for active vulnerabilities.

## License and credits

- Project code: [Apache License 2.0](LICENSE).
- Detection model: EfficientNet-B4 checkpoint by Honi Arora (`honi05`), MIT license. The source notice is in [docs/licenses/Honi05-MIT.txt](docs/licenses/Honi05-MIT.txt). See [docs/model.md](docs/model.md) for pinned revisions and hashes.
- Face detector: pretrained MTCNN from [facenet-pytorch](https://github.com/timesler/facenet-pytorch) (MIT).
- Demo portrait: public-domain NASA portrait of Eileen Collins, distributed through scikit-image.
- The training dataset (Celeb-DF v2) has its own separate terms.

This is an independent open-source project. It is not a forensic product and makes no legal or authenticity claims.
