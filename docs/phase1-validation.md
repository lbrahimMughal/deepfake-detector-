# Phase 1 validation record

This is the historical feasibility-spike record. The completed image/video application
and later phases are validated in [validation.md](validation.md).

Validated locally on Windows x64 with Python 3.11.9, PyTorch 2.6.0+cpu,
torchvision 0.21.0+cpu, facenet-pytorch 2.5.3 and the checked-in `uv.lock`.
These observations demonstrate implementation behavior, not detection accuracy.

## Commands run

Environment establishment used `uv venv .venv --python 3.11`, CPU PyTorch installation,
dependency installation and an editable package installation. The final reproducible
environment was then checked with these commands:

```text
uv lock
uv sync --locked
uv run python scripts/download_model.py
uv run python scripts/prepare_demo.py
uv run ruff check .
uv run ruff format --check .
uv run python -m pytest --run-integration -q
uv run python -m compileall -q services/api/app scripts detect_image.py
```

Results: **33 tests passed**; Ruff lint and formatting passed; Python compilation passed.
All five actual pretrained-model integration tests ran, rather than being skipped.
The model download script verified the existing checkpoint's published SHA-256.

## Actual CLI observations

```text
uv run python detect_image.py data/demo/astronaut.png
```

The initial run detected one face and executed CPU model inference:

```text
Raw logit: -6.69773197
Manipulation score: 0.00123219
Classifier inference time: 91.2 ms
Processing time: 714.9 ms
```

Timings are observations on this machine, not promised latency. The score is an
uncalibrated model output, not a ground-truth assessment of the portrait.
Saved example artifacts are in
`data/jobs/ce13726a-d7a1-4392-b3a1-b507c0a055d1/`, including original bytes,
the classifier crop and full `analysis.json`.

Each following command was executed through a subprocess; JSON and exit codes were
parsed and asserted, and a local summary was saved as `data/demo/cli-validation.json`:

```text
uv run python detect_image.py data/demo/astronaut.png --json --no-save
uv run python detect_image.py data/demo/multiple_faces.png --json --no-save
uv run python detect_image.py data/demo/no_face.png --json --no-save
uv run python detect_image.py data/demo/small_face.png --json --no-save
uv run python detect_image.py data/demo/corrupt.png --json --no-save
```

| Input | Observed result | Exit code |
| --- | --- | --- |
| astronaut.png | completed; 1 detected/1 analyzed face | 0 |
| multiple_faces.png | completed; 2 independent predictions | 0 |
| no_face.png | no_face; no scores | 2 |
| small_face.png | insufficient_quality; retained face, null score | 3 |
| corrupt.png | failed; explicit decoding error | 1 |

A separate portrait run with `MODEL_PATH=models/missing-test-checkpoint.pt` returned
structured `failed` JSON and exit 1. Unit tests also check unsupported formats and
refusal of a wrong checkpoint hash before deserialization.

## Created source files

The original workspace was empty. All implementation files were created:

```text
.env.example
.gitignore
README.md
pyproject.toml
uv.lock
detect_image.py
apps/web/.gitkeep
models/.gitkeep
data/.gitkeep
scripts/download_model.py
scripts/prepare_demo.py
services/api/app/__init__.py
services/api/app/config.py
services/api/app/errors.py
services/api/app/media.py
services/api/app/schemas.py
services/api/app/inference/__init__.py
services/api/app/inference/analyzer.py
services/api/app/inference/face_detector.py
services/api/app/inference/model.py
services/api/app/inference/preprocessing.py
tests/conftest.py
tests/test_media.py
tests/test_inference_units.py
tests/test_integration.py
docs/architecture.md
docs/model.md
docs/demo.md
docs/evaluation.md
docs/limitations.md
docs/phase1-validation.md
docs/licenses/Honi05-MIT.txt
```

Local `.venv`, checkpoint, demo assets and generated analysis artifacts are gitignored.
Git was initialized; no commit was created. No manual checkpoint/dataset configuration
is required to repeat this Phase 1 demonstration in the current workspace.

## Outstanding scope

No labeled manipulated-media accuracy evaluation or CUDA validation was performed.
The authentic/manipulated/video eight-test full-product definition of done is deferred
to the later requested phases. FastAPI, Next.js, MP4 processing, database persistence,
background jobs and PDF reports are not implemented in Phase 1.
