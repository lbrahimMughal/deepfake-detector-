# Contributing

Thank you for helping improve Deepfake Media Detector. This project is open source and we welcome help from anyone, from first-time contributors to ML and web experts.

Please follow the [Code of Conduct](CODE_OF_CONDUCT.md) in all project spaces.

## Ways to contribute

- Report bugs and unclear docs with an issue.
- Improve docs, setup steps and error messages.
- Add or improve tests.
- Improve the model, preprocessing or evaluation.
- Work on the web UI, accessibility or performance.
- Share clear, permission-safe demo media.

## Before you start

1. Search existing issues and pull requests to avoid duplicate work.
2. For large changes (new model, new API shape, new UI flow), open an issue first and describe the plan.
3. Never upload private, copyrighted or unclear-license media. Use public-domain, synthetic or permission-cleared files only.
4. Never tune results to hide failures. Report scores and limitations honestly.

## Development setup

Requirements: Python 3.11 or 3.12, [uv](https://docs.astral.sh/uv/getting-started/installation/), Node.js 20.9+, pnpm 12.8.1, and Redis for video jobs.

```bash
uv sync --locked
pnpm --dir apps/web install --frozen-lockfile
uv run python scripts/download_model.py
cp .env.example .env
```

Start the full local stack:

```bash
docker compose up -d redis
uv run python scripts/start.py
```

Or see [docs/setup.md](docs/setup.md) for separate-terminal startup.

## Making a change

```bash
git checkout -b my-change
# make your edit
# run the relevant checks (below)
git add <files>
git commit -m "Short clear message"
```

Use small, focused commits. Keep unrelated changes out of the same pull request.

## Checks

Run the smallest checks that cover your change.

Backend:

```bash
uv run ruff check services scripts tests detect_image.py detect_video.py
uv run ruff format --check services scripts tests detect_image.py detect_video.py
uv run pytest -q
```

Full backend checks (need Redis for queue tests):

```bash
uv run pytest --run-integration --run-queue -q
```

Frontend:

```bash
pnpm --dir apps/web typecheck
pnpm --dir apps/web lint
pnpm --dir apps/web build
```

Browser tests (need the API, Redis, worker and frontend running):

```bash
pnpm --dir apps/web test:e2e
```

Notes:

- Integration tests run real inference. They do not require every manipulation to get a high score.
- Update `docs/` when behavior, setup or limits change.
- Add tests for new logic and bug fixes.
- Do not commit model weights, `data/` outputs, `.env` files, logs or generated media.

## Pull requests

A good pull request:

- Explains what changed and why.
- Links the related issue.
- Lists the checks you ran and their results.
- Notes anything you could not test.
- Keeps the diff small and readable.

We may ask for changes or edits before merge. Review is a discussion, not a rejection.

## Reporting bugs

Include:

- What you did and what you expected.
- What happened instead, with the exact error text.
- Your OS, Python, Node, pnpm and uv versions.
- Relevant lines from `data/logs/`.
- A public or synthetic input file if useful. Remove personal data first.

## Adding a model or dataset

- Document the source, license, pinned revision, SHA-256 and training provenance.
- Do not claim accuracy without a documented evaluation on source-disjoint labeled data.
- Keep dataset and model licenses separate.
- Do not commit large checkpoints to Git. Use the download script pattern in `scripts/download_model.py`.

## License

By contributing, you agree that your contributions are licensed under the [Apache License 2.0](LICENSE).
