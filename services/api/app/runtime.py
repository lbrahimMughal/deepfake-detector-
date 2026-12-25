"""Read-only local service diagnostics; no model inference or process creation."""

import ctypes
import json
import os
import socket
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from redis import Redis
from redis.exceptions import RedisError
from rq import Queue, Worker
from rq.serializers import JSONSerializer

from app import __version__
from app.config import MODEL_REPOSITORY, MODEL_SHA256, Settings
from app.media import sha256_file


def process_alive(identifier: int) -> bool:
    if identifier <= 0:
        return False
    if os.name == "nt":
        from ctypes import wintypes

        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        kernel.OpenProcess.restype = wintypes.HANDLE
        kernel.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        handle = kernel.OpenProcess(0x1000, False, identifier)
        if not handle:
            return False
        try:
            code = wintypes.DWORD()
            return bool(kernel.GetExitCodeProcess(handle, ctypes.byref(code)) and code.value == 259)
        finally:
            kernel.CloseHandle(handle)
    try:
        os.kill(identifier, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def queue_status(settings: Settings) -> dict:
    connection = Redis.from_url(settings.redis_url, socket_connect_timeout=2, socket_timeout=2)
    try:
        connection.ping()
        queue = Queue(settings.rq_queue, connection=connection, serializer=JSONSerializer)
        workers = Worker.all(queue=queue, serializer=JSONSerializer)
        rows = [
            {
                "name": worker.name,
                "pid": worker.pid,
                "state": str(worker.get_state()),
                "last_heartbeat": worker.last_heartbeat.isoformat()
                if worker.last_heartbeat
                else None,
                "local_process_alive": worker.hostname == socket.gethostname()
                and process_alive(worker.pid),
            }
            for worker in workers
        ]
        return {
            "reachable": True,
            "queue": settings.rq_queue,
            "queued_jobs": queue.count,
            "workers": rows,
        }
    except RedisError:
        return {"reachable": False, "queue": settings.rq_queue, "queued_jobs": None, "workers": []}
    finally:
        connection.close()


def api_status(settings: Settings) -> dict:
    url = f"http://127.0.0.1:{settings.api_port}"
    origin = f"http://127.0.0.1:{settings.web_port}"
    try:
        with urlopen(Request(url + "/health", headers={"Origin": origin}), timeout=3) as response:
            data = json.load(response)
            cors_allowed = response.headers.get("Access-Control-Allow-Origin") == origin
        recognized = isinstance(data, dict) and data.get("model") == MODEL_REPOSITORY
        ready = (
            recognized
            and data.get("version") == __version__
            and data.get("checkpoint_verified")
            and cors_allowed
        )
        return {
            "url": url,
            "reachable": True,
            "ready": bool(ready),
            "version": data.get("version") if recognized else None,
            "cors_allowed": cors_allowed,
        }
    except (OSError, ValueError, HTTPError, URLError):
        return {"url": url, "reachable": False, "ready": False, "version": None}


def web_status(settings: Settings) -> dict:
    url = f"http://127.0.0.1:{settings.web_port}"
    try:
        with urlopen(url, timeout=3) as response:
            html = response.read(256 * 1024).decode("utf-8", errors="replace")
        return {"url": url, "ready": "<title>Deepfake Detector | Media review</title>" in html}
    except (OSError, HTTPError, URLError):
        return {"url": url, "ready": False}


def inspect_runtime(settings: Settings) -> dict:
    try:
        checkpoint = (
            settings.model_path.is_file() and sha256_file(settings.model_path) == MODEL_SHA256
        )
    except OSError:
        checkpoint = False
    queue, api, web = queue_status(settings), api_status(settings), web_status(settings)
    worker_ready = any(worker["local_process_alive"] for worker in queue["workers"])
    return {
        "ready": bool(
            checkpoint and queue["reachable"] and worker_ready and api["ready"] and web["ready"]
        ),
        "checkpoint_verified": checkpoint,
        "api": api,
        "web": web,
        "redis": queue,
        "worker_ready": worker_ready,
    }
