import os

from celery import Celery
from cryptography.fernet import Fernet

from .runner import run_cases

url = os.environ["RUN_BROKER"]
worker = Celery("judge", broker=url, backend=url)
worker.conf.update(result_expires=120, worker_prefetch_multiplier=1)


@worker.task(name="evaluate", time_limit=60)
def evaluate(task, blob):
    return run_cases(
        task,
        Fernet(os.environ["RUN_KEY"].encode()).decrypt(blob.encode(), ttl=120).decode(),
    )
