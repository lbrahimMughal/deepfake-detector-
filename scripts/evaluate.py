"""Evaluate a provenance-labeled, source-disjoint real/fake image directory."""

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter

from app.config import Settings
from app.errors import AnalysisError
from app.evaluation import classification_metrics
from app.inference.analyzer import Analyzer
from app.inference.model import ModelRunner
from app.media import sha256_file


def evaluate(directory: Path, settings: Settings, threshold: float) -> dict:
    files = []
    hashes = set()
    for label, name in enumerate(("real", "fake")):
        category = directory / name
        if not category.is_dir():
            raise ValueError(f"Dataset requires directory: {category}")
        images = sorted(
            path
            for path in category.rglob("*")
            if path.is_file() and path.suffix.lower() in {".jpg", ".jpeg", ".png"}
        )
        if not images:
            raise ValueError(f"No JPG/PNG examples in {category}")
        for path in images:
            digest = sha256_file(path)
            if digest in hashes:
                raise ValueError(
                    f"Duplicate image bytes detected: {path}. Remove duplicate examples."
                )
            hashes.add(digest)
            files.append((path, label, digest))
    # Fail loudly on checkpoint problems, rather than counting a broken model as skipped data.
    analyzer = Analyzer(settings)
    analyzer._runner = ModelRunner(settings.model_path, settings.device)
    started = perf_counter()
    predictions = []
    reproduction = {}
    for path, label, digest in files:
        row = {
            "file": path.relative_to(directory).as_posix(),
            "label": label,
            "sha256": digest,
            "score": None,
            "raw_logit": None,
        }
        try:
            result = analyzer.analyze_image(path, save=False)
        except AnalysisError as exc:
            # Invalid examples are visible, but checkpoint/inference failures abort evaluation.
            if not str(exc).startswith(
                ("Image", "Cannot decode", "Unsupported", "Empty", "File contents", "Animated")
            ):
                raise
            row.update(status="invalid_input", error=str(exc))
        else:
            if not reproduction:
                reproduction = {
                    "preprocessing": result.preprocessing,
                    "detector": result.detector,
                    "software": result.software,
                    "application_version": result.application_version,
                }
            row.update(
                status=result.status,
                detected_faces=len(result.faces),
                faces=[face.model_dump() for face in result.faces],
                processing_time_ms=result.processing_time_ms,
            )
            if len(result.faces) != 1:
                row["status"] = "excluded_multiple_faces" if result.faces else "no_face"
            elif result.faces[0].status == "completed":
                row.update(
                    score=result.faces[0].manipulation_score, raw_logit=result.faces[0].raw_logit
                )
        predictions.append(row)
    usable = [row for row in predictions if row["score"] is not None]
    metrics = classification_metrics(
        [row["label"] for row in usable], [row["score"] for row in usable], threshold
    )
    metrics.update(
        total_examples=len(predictions),
        coverage=len(usable) / len(predictions),
        runtime_seconds=perf_counter() - started,
        per_class_coverage={
            name: sum(row["label"] == label and row["score"] is not None for row in predictions)
            / sum(row["label"] == label for row in predictions)
            for label, name in enumerate(("real", "fake"))
        },
    )
    return {
        "created_at": datetime.now(UTC).isoformat(),
        "evaluation_unit": "Exactly one detected and analyzed face per image; "
        "multiple/no-face images excluded from classifier metrics but included in coverage",
        "metrics": metrics,
        "model": analyzer.model_metadata,
        "checkpoint_sha256": analyzer._runner.checkpoint_sha256,
        "configuration": settings.public_dict(),
        "predictions": predictions,
        "reproducibility": reproduction,
        "limitations": "Dataset labels supplied by directory names. Exact byte duplicates "
        "rejected; source/identity split provenance and near-duplicate checks require dataset "
        "curation. Metrics exclude unusable examples and do not imply calibrated probabilities.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("--threshold", type=float, default=0.5)
    parser.add_argument("--output", type=Path, default=Path("data/evaluation.json"))
    args = parser.parse_args()
    try:
        if not 0 <= args.threshold <= 1:
            raise ValueError("Threshold must be in [0, 1].")
        report = evaluate(args.dataset, Settings.from_environment(), args.threshold)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    except (AnalysisError, ValueError, OSError) as exc:
        print(f"Evaluation failed: {exc}")
        return 1
    print(json.dumps(report["metrics"], indent=2))
    print(f"Full labeled predictions: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
