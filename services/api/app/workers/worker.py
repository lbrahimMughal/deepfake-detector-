import os

from rq import SimpleWorker, Worker
from rq.timeouts import TimerDeathPenalty


class WindowsWorker(SimpleWorker):
    """Local Windows prototype worker; jobs execute in this separate worker process."""

    death_penalty_class = TimerDeathPenalty


WorkerClass = WindowsWorker if os.name == "nt" else Worker
