"""Durable intake. Requeue pending IDs periodically after broker downtime."""

import os
import time

from celery import Celery
from sqlalchemy import select

from .db import Application as App
from .db import Session, cipher, engine, record, remove, unpack
from .policy import advance
from .resume import extract, matches, parse

days = int(os.getenv("RETENTION_DAYS", "90"))
local = os.getenv("LOCAL") == "1"
broker = os.getenv("BROKER", "redis://redis:6379/0")
queue = Celery("relay", broker=broker, backend=broker)
queue.conf.update(
    task_ignore_result=True,
    worker_prefetch_multiplier=1,
    beat_schedule={"maintenance": {"task": "api.jobs.maintenance", "schedule": 600.0}},
)


@queue.task(acks_late=True, soft_time_limit=120, time_limit=135)
def screen(id):
    with Session(engine) as s:
        a = s.get(App, id)
        if not a or a.stage != "queued":
            return
        d = unpack(a.payload)
        try:
            p = parse(extract(cipher.decrypt(a.resume)))
            ranks = matches(p)
            match = next(m for m in ranks if m["role"] == a.role)
            d.update(profile=p, match=match, alternatives=ranks)
            advance(a, d, "resume", match["score"])
        except Exception:
            a.stage = "needs_input"
            d["reason"] = (
                "Screening unavailable. Request manual review or submit a readable file."
            )
        record(s, a, d, "screen", d.get("alternatives", d["reason"]))
        s.commit()


@queue.task
def maintenance():
    with Session(engine) as s:
        while batch := s.scalars(
            select(App).where(App.created < time.time() - days * 86400).limit(100)
        ).all():
            for a in batch:
                remove(s, a)
            s.commit()
        for id in s.scalars(
            select(App.id).where(App.stage == "queued", App.created < time.time() - 600)
        ):
            if local:
                screen(id)
            else:
                screen.delay(id)
