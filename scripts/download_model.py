"""Download only the pinned public checkpoint, and verify its published SHA-256."""

import sys
import urllib.error
import urllib.request

from app.config import MODEL_FILENAME, MODEL_REPOSITORY, MODEL_REVISION, MODEL_SHA256, Settings
from app.media import sha256_file


def main() -> int:
    target = Settings.from_environment().model_path
    if target.is_file() and sha256_file(target) == MODEL_SHA256:
        print(f"Checkpoint already verified: {target}")
        return 0
    url = f"https://huggingface.co/{MODEL_REPOSITORY}/resolve/{MODEL_REVISION}/{MODEL_FILENAME}"
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(".download")
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "deepfake-phase1/0.1.0"})
        with urllib.request.urlopen(request, timeout=120) as response, temporary.open("wb") as out:
            while chunk := response.read(1024 * 1024):
                out.write(chunk)
        if sha256_file(temporary) != MODEL_SHA256:
            raise ValueError("Downloaded checkpoint SHA-256 does not match published identity.")
        temporary.replace(target)
        print(f"Verified checkpoint: {target}\nSHA-256: {MODEL_SHA256}")
        return 0
    except (OSError, urllib.error.URLError, ValueError) as exc:
        print(
            f"Download failed: {exc}\nManual URL: {url}\nRequired path: {target}", file=sys.stderr
        )
        return 1
    finally:
        temporary.unlink(missing_ok=True)


if __name__ == "__main__":
    raise SystemExit(main())
