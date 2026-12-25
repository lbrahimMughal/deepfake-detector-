# Image and video review interface

Recommended startup after dependency/model preparation:

```text
uv run python scripts/start.py
```

This starts missing Redis, API, worker and frontend services, or reuses working
ones. See [setup](setup.md) for Redis setup, custom ports, production builds
and process ownership.

For separate terminals:

Start the API with `uv run python scripts/run_api.py`, then run:

```text
pnpm --dir apps/web install --frozen-lockfile
pnpm --dir apps/web dev
```

Open http://127.0.0.1:3000. Use the included portrait button if you have no image.
Click Analyze image to run real backend inference. Results display the original,
selected detection box, every completed/rejected face, separate model scores,
coverage, timings and collapsed reproducibility details. History reloads SQLite data.
About explains scientific limits. JSON/original downloads use safe API routes.

Configuration: copy `apps/web/.env.example` to `.env.local` to change the API URL;
the chosen origin must be in backend `CORS_ORIGINS`. Port 3000 is the default.

Before accepting a file, the interface retrieves configured byte/duration limits
and demo availability from `/api/v1/capabilities`. Missing demos are disabled.
Settings retrieval failures offer Retry connection. Unsupported or oversized
replacement files clear any previous selection, preventing submission of an
older file after a rejected selection.

Analysis retrieval failures also offer Retry connection. If a result has already
been retrieved, a transient polling failure preserves that result, shows a
connection message and retries. GET requests have a 15-second timeout; inference
uploads are not cut off by that retrieval timeout.

Checks:

```text
pnpm --dir apps/web typecheck
pnpm --dir apps/web lint
pnpm --dir apps/web build
pnpm --dir apps/web exec playwright install chromium
pnpm --dir apps/web test:e2e
```

Playwright automatically uses installed Microsoft Edge on Windows when present;
`PLAYWRIGHT_CHANNEL` can choose another installed channel. Browser tests exercised
real portrait uploads, image results, reload/history, the included demo, no-face
outcomes and mobile overflow. Three tests passed at the end of Phase 3. Typechecking,
ESLint and production build passed. No simulated model responses were used.

The screenshot `data/demo/frontend-analysis.png` was captured from an actual run.
System fonts, muted neutral surfaces and flat borders keep results readable; score
colors and detection boxes do not certify authenticity or manipulated pixels.

Phase 6 adds MP4 uploads, an included static portrait control video, actual RQ
progress polling, a video player, sampled-frame timeline, per-face crops/boxes,
coverage and documented aggregation statistics. Selecting a timestamp seeks the
original video and displays that frame. Unusable frames remain in the timeline.
Face IDs do not track a person's identity across frames. All five browser tests,
typechecking, lint and production build passed at the end of Phase 6. The browser
test also verified seeking to two seconds, persistence after reload and mobile
overflow. Start Redis and `uv run python scripts/run_worker.py` before video tests.

Phase 7 adds PDF generation/download for finished analyses, including inconclusive
outcomes. The optional known AI-edited portrait and derived static MP4 can be loaded
with **Use AI-edited demo** when their local files are present. Their low model scores
are retained. Final checks are recorded in [validation](validation.md).
