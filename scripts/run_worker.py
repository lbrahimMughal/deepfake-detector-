import argparse
import logging

from app.config import Settings
from app.workers.worker import WorkerClass
from redis import Redis
from rq import Queue
from rq.serializers import JSONSerializer

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser()
    parser.add_argument("--burst", action="store_true", help="Exit after draining the queue.")
    arguments = parser.parse_args()
    settings = Settings.from_environment()
    connection = Redis.from_url(settings.redis_url)
    queue = Queue(settings.rq_queue, connection=connection, serializer=JSONSerializer)
    WorkerClass([queue], connection=connection, serializer=JSONSerializer).work(
        burst=arguments.burst
    )
