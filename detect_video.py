import argparse
import sys
from pathlib import Path

from app.errors import AnalysisError
from app.inference.analyzer import Analyzer

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Sample MP4 frames for facial manipulation review."
    )
    parser.add_argument("video", type=Path)
    parser.add_argument("--no-save", action="store_true")
    arguments = parser.parse_args()
    try:
        result = Analyzer().analyze_video(arguments.video, save=not arguments.no_save)
        print(result.model_dump_json(indent=2))
        raise SystemExit({"completed": 0, "no_face": 2, "insufficient_quality": 3}[result.status])
    except (AnalysisError, OSError) as exc:
        print(f"Analysis failed: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
