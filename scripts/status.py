import argparse
import json

from app.config import Settings
from app.runtime import inspect_runtime


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Check local prototype services without changing them."
    )
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    result = inspect_runtime(Settings.from_environment())
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        for name, ready in [
            ("Checkpoint", result["checkpoint_verified"]),
            ("API", result["api"]["ready"]),
            ("Redis", result["redis"]["reachable"]),
            ("Local RQ worker", result["worker_ready"]),
            ("Frontend", result["web"]["ready"]),
        ]:
            print(f"{name}: {'ready' if ready else 'not ready'}")
        print(f"App: {result['web']['url']}")
        print(f"API: {result['api']['url']}/docs")
    return 0 if result["ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
