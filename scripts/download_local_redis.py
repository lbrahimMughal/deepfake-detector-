"""Optional verified portable Windows Redis; Docker/native Redis remain supported."""

import urllib.request
import zipfile

from app.config import ROOT
from app.media import sha256_file

URL = "https://github.com/redis-windows/redis-windows/releases/download/8.10.2/Redis-8.10.2-Windows-x64-msys2.zip"
SHA256 = "7c8cebd50347eaa1d9e784da842ed47a4f33394637835531d6614777b950ee85"

if __name__ == "__main__":
    target = ROOT / "tools" / "redis"
    target.mkdir(parents=True, exist_ok=True)
    archive = target / "redis.zip"
    if not archive.is_file() or sha256_file(archive) != SHA256:
        with urllib.request.urlopen(URL, timeout=120) as response, archive.open("wb") as output:
            while chunk := response.read(1024 * 1024):
                output.write(chunk)
    if sha256_file(archive) != SHA256:
        raise SystemExit("Portable Redis archive checksum mismatch.")
    with zipfile.ZipFile(archive) as bundle:
        for item in bundle.infolist():
            destination = (target / item.filename).resolve()
            if (
                not destination.is_relative_to(target.resolve())
                or item.file_size > 128 * 1024 * 1024
            ):
                raise SystemExit("Unsafe portable Redis archive entry.")
        bundle.extractall(target)
    print("Portable Windows Redis 8.10.2 verified and extracted. Run scripts/run_local_redis.py.")
