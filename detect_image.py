"""Phase 1 CLI: real per-face PyTorch inference, with inspectable local artifacts."""

import argparse
import json
import logging
import sys
from pathlib import Path

from app.config import Settings
from app.errors import AnalysisError
from app.inference.analyzer import Analyzer
from pydantic import ValidationError


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Analyze facial manipulation; no forensic verdict."
    )
    parser.add_argument("image", type=Path, help="JPG/JPEG/PNG input")
    parser.add_argument("--json", action="store_true", help="Print full structured result")
    parser.add_argument("--no-save", action="store_true", help="Do not save original/crops/JSON")
    parser.add_argument("--device", choices=("cpu", "cuda"), help="Override DEVICE")
    arguments = parser.parse_args()
    try:
        settings = Settings.from_environment()
        if arguments.device:
            settings.device = arguments.device
        result = Analyzer(settings).analyze_image(arguments.image, save=not arguments.no_save)
        if arguments.json:
            print(result.model_dump_json(indent=2))
        else:
            print(f"File: {result.input['filename']}\nStatus: {result.status}")
            print(f"SHA-256: {result.input['sha256']}")
            print(f"Faces detected: {result.coverage['detected_faces']}")
            print(f"Faces analyzed: {result.coverage['analyzed_faces']}")
            for face in result.faces:
                print(f"\nFace {face.face_id} | bbox: {face.bbox}")
                print(f"Detector confidence: {face.detector_confidence:.6f}")
                if face.status == "completed":
                    print(f"Raw logit: {face.raw_logit:.8f}")
                    print(f"Manipulation score: {face.manipulation_score:.8f}")
                    print(f"Inference time: {face.inference_time_ms:.1f} ms")
                else:
                    print(f"Not analyzed: {face.reason}")
            if result.model:
                print(f"\nModel: {result.model['name']}")
                print(f"Checkpoint SHA-256: {result.model['checkpoint_sha256']}")
            print(f"Processing time: {result.processing_time_ms:.1f} ms")
            if not arguments.no_save:
                print(f"Artifacts: {settings.output_dir / result.id}")
            print(f"\n{result.notice}")
        return {"completed": 0, "no_face": 2, "insufficient_quality": 3}[result.status]
    except (AnalysisError, ValidationError, OSError) as exc:
        if arguments.json:
            print(json.dumps({"status": "failed", "error": str(exc)}))
        else:
            print(f"Analysis failed: {exc}", file=sys.stderr)
        return 1
    except Exception:
        logging.exception("Unexpected analysis failure")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
