# Setup guide

This guide installs and runs the project from a fresh clone. Commands run from the repository root.

## Requirements

- Python 3.11 or 3.12
- [uv](https://docs.astral.sh/uv/getting-started/installation/)
- Node.js 20.9+ and pnpm 12.8.1
- Redis for video jobs: Docker, a native install, or the Windows helper script
- A 64-bit OS; Windows and Linux were exercised

Install tools if they are missing:

**Windows (PowerShell)**

```powershell
winget install --exact --id OpenJS.NodeJS.LTS --source winget
powershell -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex"
npm.cmd install --global pnpm@12.8.1
uv python install 3.11
```

Close and reopen the terminal after installing tools.

**Linux / macOS**

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
npm install -g pnpm@12.8.1
uv python install 3.11
```

## 1. Install dependencies

```bash
uv sync --locked --python 3.11
pnpm --dir apps/web install --frozen-lockfile
cp .env.example .env
```

The lockfiles install the Python backend, CPU PyTorch, face detector, FFmpeg bundle, Next.js frontend and development tools. You do not need to install FFmpeg, CUDA or Python libraries by hand.

Skip the copy if you already customized `.env`.

## 2. Verify the model and demo files

```bash
uv run python scripts/download_model.py
uv run python scripts/prepare_demo.py
uv run python scripts/prepare_video_demo.py
```

The model script downloads the approximately 73 MB checkpoint if it is missing and checks its SHA-256. No account or API key is needed. Small demo files are already in `data/demo/`. The prepare scripts rebuild them and can recreate optional fixtures.

## 3. Start Redis

Video jobs need Redis.

**With Docker (any OS)**

```bash
docker compose up -d redis
```

**Linux (native)**

Install Redis with your package manager and start the service, or use the Docker option above.

**Windows without Docker**

```bash
uv run python scripts/download_local_redis.py
uv run python scripts/run_local_redis.py
```

Skip this step if a Redis service is already running on `127.0.0.1:6379`.

## 4. Start the application

One command starts Redis, the API, the video worker and the frontend. It reuses services that are already healthy.

```bash
uv run python scripts/start.py
```

Keep this terminal open. Open:

- Web UI: <http://127.0.0.1:3000>
- API docs: <http://127.0.0.1:8000/docs>

Press `Ctrl+C` to stop only the services that the launcher started. Logs are in `data/logs/`.

On later runs, use only `uv run python scripts/start.py`. Initial downloads need internet; after that, inference and storage stay local.

## 5. Check the services

From a second terminal in the project root:

```bash
uv run python scripts/status.py
uv run python detect_image.py data/demo/astronaut.png
```

`status.py` checks the checkpoint, API, frontend, Redis and worker. Exit code `0` means every check passed.

## Manual startup (four terminals)

Use this when you want each service in its own terminal:

1. Redis: `docker compose up redis`, or the Windows commands above.
2. API: `uv run python scripts/run_api.py`
3. Video worker: `uv run python scripts/run_worker.py`
4. Frontend: `pnpm --dir apps/web dev`

Restart the worker after you change Python code.

## Production frontend build

```bash
pnpm --dir apps/web build
uv run python scripts/start.py --production
```

Next.js embeds `NEXT_PUBLIC_API_URL` during the build. Set that variable before building if you use a custom API port. The development launcher sets it automatically.

Custom ports:

- Set `API_PORT` and `WEB_PORT` in `.env`.
- Update backend `CORS_ORIGINS` to match the frontend origin.
- Set `NEXT_PUBLIC_API_URL` in `apps/web/.env.local` for manual frontend startup.

## Optional development checks

```bash
uv run ruff check services scripts tests detect_image.py detect_video.py
uv run pytest -q
pnpm --dir apps/web typecheck
pnpm --dir apps/web lint
pnpm --dir apps/web build
```

Browser tests need the full stack running:

```bash
pnpm --dir apps/web exec playwright install chromium
pnpm --dir apps/web test:e2e
```

Playwright uses Microsoft Edge on Windows when it is installed.

## Troubleshooting

- **Missing or wrong checkpoint**: run `uv run python scripts/download_model.py`. Other weights are rejected.
- **Missing imports**: run `uv sync --locked` and use `uv run` from the root.
- **Video stays queued**: start Redis and `scripts/run_worker.py`.
- **Redis or Docker unavailable**: use a native Redis or the Windows helper.
- **Port already in use**: an earlier service may still run. Reuse it or stop that process.
- **Browser cannot reach the API**: check `NEXT_PUBLIC_API_URL` and `CORS_ORIGINS`.
- **Unsupported or corrupt media**: use a real JPG, PNG or MP4 file, not a renamed file.
- **No face or poor quality**: check the rejection reasons and try a clearer face. The result is inconclusive.
- **CUDA unavailable**: use the tested `DEVICE=cpu`.
- **No accuracy numbers**: the pipeline works, but the detector is not a validated forensic tool.

## Tool references

- [uv installation](https://docs.astral.sh/uv/getting-started/installation/)
- [uv Python versions](https://docs.astral.sh/uv/guides/install-python/)
- [pnpm installation](https://pnpm.io/installation)
- [WinGet](https://learn.microsoft.com/en-us/windows/package-manager/winget/)
