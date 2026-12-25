import subprocess

from app.config import ROOT

if __name__ == "__main__":
    binaries = list((ROOT / "tools" / "redis").rglob("redis-server.exe"))
    if len(binaries) != 1:
        raise SystemExit("Run uv run python scripts/download_local_redis.py first (Windows only).")
    directory = ROOT / "data" / "redis"
    directory.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            str(binaries[0]),
            "--bind",
            "127.0.0.1",
            "--port",
            "6379",
            "--protected-mode",
            "yes",
            "--appendonly",
            "yes",
            "--appendfsync",
            "everysec",
            "--dir",
            ".",
            "--daemonize",
            "no",
        ],
        cwd=directory,
        check=True,
    )
