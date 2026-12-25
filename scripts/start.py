"""Start the local prototype in one terminal; stop only children started by this launcher."""

import argparse
import os
import shutil
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

from app import __version__
from app.config import MODEL_SHA256, ROOT, Settings
from app.media import sha256_file
from app.runtime import api_status, inspect_runtime, queue_status, web_status


def occupied(port: int) -> bool:
    with socket.socket() as connection:
        connection.settimeout(0.3)
        return connection.connect_ex(("127.0.0.1", port)) == 0


def stop_owned(process: subprocess.Popen) -> None:
    if process.poll() is not None:
        return
    if os.name == "nt":
        # The exact PID belongs to this launcher. Kill its descendants, never by process name.
        subprocess.run(
            ["taskkill", "/PID", str(process.pid), "/T", "/F"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
    else:
        os.killpg(process.pid, signal.SIGTERM)
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        if os.name == "nt":
            process.kill()
        else:
            os.killpg(process.pid, signal.SIGKILL)
        process.wait(timeout=5)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check", action="store_true", help="Only check readiness; do not start services."
    )
    parser.add_argument(
        "--production", action="store_true", help="Serve an existing Next production build."
    )
    parser.add_argument(
        "--smoke-test", action="store_true", help="Start, verify and stop owned services."
    )
    arguments = parser.parse_args()
    settings = Settings.from_environment()
    if arguments.check:
        from status import main as status_main

        sys.argv = [sys.argv[0]]
        return status_main()
    if settings.api_port == settings.web_port:
        print("API_PORT and WEB_PORT must be different.")
        return 1
    if not settings.model_path.is_file() or sha256_file(settings.model_path) != MODEL_SHA256:
        print("Checkpoint missing or changed. Run: uv run python scripts/download_model.py")
        return 1
    pnpm = shutil.which("pnpm.cmd" if os.name == "nt" else "pnpm")
    if not pnpm or not (ROOT / "apps/web/node_modules/next").is_dir():
        print("Install pnpm and run: pnpm --dir apps/web install --frozen-lockfile")
        return 1
    if arguments.production and not (ROOT / "apps/web/.next/BUILD_ID").is_file():
        print("Production build missing. Run: pnpm --dir apps/web build")
        return 1
    if arguments.production:
        print("Production frontend uses the API URL chosen during pnpm build.", flush=True)
    api_url, web_url = (
        f"http://127.0.0.1:{settings.api_port}",
        f"http://127.0.0.1:{settings.web_port}",
    )
    environment = dict(os.environ)
    environment["NEXT_PUBLIC_API_URL"] = api_url
    origins = [item.strip() for item in settings.cors_origins.split(",") if item.strip()]
    environment["CORS_ORIGINS"] = ",".join(dict.fromkeys([*origins, web_url]))
    logs = ROOT / "data/logs"
    logs.mkdir(parents=True, exist_ok=True)
    children = []
    handles = []

    def start(name: str, command: list[str], cwd: Path = ROOT) -> None:
        output = (logs / f"{name}.log").open("ab", buffering=0)
        handles.append(output)
        options = (
            {"creationflags": subprocess.CREATE_NO_WINDOW}
            if os.name == "nt"
            else {"start_new_session": True}
        )
        process = subprocess.Popen(
            command, cwd=cwd, env=environment, stdout=output, stderr=subprocess.STDOUT, **options
        )
        children.append((name, process))
        print(f"Started {name}; log: data/logs/{name}.log", flush=True)

    def wait_for(name: str, ready) -> None:
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            for service, process in children:
                if process.poll() is not None:
                    raise RuntimeError(f"{service} stopped. Check data/logs/{service}.log.")
            if ready():
                return
            time.sleep(0.5)
        raise RuntimeError(f"{name} did not become ready. Check data/logs.")

    try:
        queue = queue_status(settings)
        if not queue["reachable"]:
            if settings.redis_url != "redis://127.0.0.1:6379/0":
                raise RuntimeError("Configured Redis is unavailable. Start that server first.")
            if occupied(6379):
                raise RuntimeError("Port 6379 is occupied by an unrecognized service.")
            binaries = (
                list((ROOT / "tools/redis").rglob("redis-server.exe")) if os.name == "nt" else []
            )
            executable = str(binaries[0]) if len(binaries) == 1 else shutil.which("redis-server")
            if not executable:
                raise RuntimeError(
                    "Start Redis with Docker or run scripts/download_local_redis.py on Windows."
                )
            storage = ROOT / "data/redis"
            storage.mkdir(parents=True, exist_ok=True)
            start(
                "redis",
                [
                    executable,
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
                storage,
            )
            wait_for("Redis", lambda: queue_status(settings)["reachable"])
        else:
            print("Reusing Redis.", flush=True)
        api = api_status(settings)
        if api["ready"]:
            print("Reusing API.", flush=True)
        elif occupied(settings.api_port):
            raise RuntimeError(
                f"API port is occupied. Restart the existing API to load version {__version__}."
            )
        else:
            start("api", [sys.executable, "scripts/run_api.py"])
            wait_for("API", lambda: api_status(settings)["ready"])
        if any(worker["local_process_alive"] for worker in queue_status(settings)["workers"]):
            print("Reusing local RQ worker.", flush=True)
        else:
            start("worker", [sys.executable, "scripts/run_worker.py"])
            wait_for(
                "Worker",
                lambda: any(
                    worker["local_process_alive"] for worker in queue_status(settings)["workers"]
                ),
            )
        if web_status(settings)["ready"]:
            print("Reusing frontend.", flush=True)
        elif occupied(settings.web_port):
            raise RuntimeError("Frontend port is occupied by an unrecognized service.")
        else:
            action = "start" if arguments.production else "dev"
            if os.name == "nt":
                environment.update(
                    DEEPFAKE_PNPM=pnpm,
                    DEEPFAKE_WEB_DIRECTORY=str(ROOT / "apps/web"),
                    DEEPFAKE_WEB_ACTION=action,
                    DEEPFAKE_WEB_PORT=str(settings.web_port),
                )
                command = [
                    "powershell.exe",
                    "-NoProfile",
                    "-NonInteractive",
                    "-Command",
                    "& $env:DEEPFAKE_PNPM --dir $env:DEEPFAKE_WEB_DIRECTORY "
                    "exec next $env:DEEPFAKE_WEB_ACTION --hostname 127.0.0.1 "
                    "--port $env:DEEPFAKE_WEB_PORT; exit $LASTEXITCODE",
                ]
            else:
                command = [
                    pnpm,
                    "--dir",
                    str(ROOT / "apps/web"),
                    "exec",
                    "next",
                    action,
                    "--hostname",
                    "127.0.0.1",
                    "--port",
                    str(settings.web_port),
                ]
            start("web", command)
            wait_for("Frontend", lambda: web_status(settings)["ready"])
        if not inspect_runtime(settings)["ready"]:
            raise RuntimeError("Services did not pass readiness checks. Run scripts/status.py.")
        print(f"Ready: {web_url}\nAPI docs: {api_url}/docs", flush=True)
        if arguments.smoke_test:
            print("Startup smoke test passed; stopping only services started here.", flush=True)
            return 0
        if not children:
            print("All services already running; nothing started or stopped.")
            return 0
        print("Leave this terminal open. Ctrl+C stops only services started here.", flush=True)
        while True:
            time.sleep(1)
            for name, process in children:
                if process.poll() is not None:
                    raise RuntimeError(f"{name} stopped. Check data/logs/{name}.log.")
    except KeyboardInterrupt:
        print("Stopping services started by this launcher.", flush=True)
        return 0
    except (OSError, RuntimeError) as exc:
        print(f"Startup failed: {exc}", flush=True)
        return 1
    finally:
        for _, process in reversed(children):
            stop_owned(process)
        for output in handles:
            output.close()


if __name__ == "__main__":
    raise SystemExit(main())
