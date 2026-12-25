# Evaluation

Actual inference and application workflows are demonstrated. Representative classifier accuracy has not been established. Software test counts are not accuracy measurements, and the included functional controls are not a benchmark.

## Labeled image command

```powershell
uv run python scripts/evaluate.py evaluation --threshold 0.5 --output data/evaluation.json
```

Provide JPG/JPEG/PNG files under evaluation/real and evaluation/fake. Each category must contain at least one file. Folder names supply labels; the script cannot certify their correctness. It verifies checkpoint integrity, runs actual inference and retains labeled per-face predictions, raw logits, input hashes, settings and runtime. Unsupported file extensions are outside the image evaluator's scope; video evaluation is future work.

The evaluation unit is an image containing exactly one detected and classified face. Multiple-face, no-face and rejected examples are excluded from classification metrics but remain in the total coverage denominator, with explicit reasons. Precision, recall and false positive rate use the usable-example confusion matrix. ROC AUC uses average ranks for tied scores. Undefined ratios or AUC with only one usable class remain null. Coverage is usable images / all selected images; per-class coverage is also reported. Runtime includes detection and inference after checkpoint loading.

Exact byte duplicates are rejected before inference. This does not establish source independence or detect near-duplicates. Document dataset origin/license, manipulation family, source video/identity groups, split provenance, demographics and compression conditions. Split source media before extracting frames. Never train/test with near-duplicate frames from one source; check identity leakage separately. Select thresholds on separate validation data, not this test set.

Calibration, confidence intervals, robustness and domain-stratified metrics require a suitable dataset and additional analysis. The known AI-edited NASA demo returns a low model score despite its known editing history. That is evidence of a limitation on one functional example, not a population error-rate estimate. Its static video is derived from the same image and must never count as independent evaluation examples.

Unit tests verify metric formulas using explicit numerical fixtures; those numbers are not application predictions. Integration tests exercise the evaluator using real model outputs and test multi-face exclusion and duplicate rejection. Any local tiny-fixture output is a plumbing smoke test and must not be published as detector performance.

