"""Encrypted records. Public columns support filtering without decrypting resumes."""

import hashlib
import json
import os
import secrets
import time

from cryptography.fernet import Fernet
from sqlalchemy import Float, ForeignKey, Integer, LargeBinary, String, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, deferred
from sqlalchemy.orm import mapped_column as col

cipher = Fernet(os.environ["DATA_KEY"].encode())
engine = create_engine(
    os.getenv("DATABASE_URL", "sqlite:///relay.db"), pool_pre_ping=True
)


class Base(DeclarativeBase):
    pass


def digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def pack(data):
    return cipher.encrypt(json.dumps(data).encode())


def unpack(blob):
    return json.loads(cipher.decrypt(blob))


class Application(Base):
    __tablename__ = "applications"
    id = col(String, primary_key=True, default=lambda: secrets.token_hex(16))
    token = col(String, unique=True, nullable=False)
    role = col(String, index=True)
    stage = col(String, index=True, default="queued")
    review: Mapped[bool] = col(default=False, index=True)
    score = col(Integer, index=True, default=0)
    created = col(Float, default=time.time, index=True)
    resume = deferred(col(LargeBinary))
    payload = col(LargeBinary)
    version = col(Integer, nullable=False)
    __mapper_args__ = {"version_id_col": version}


class Event(Base):
    __tablename__ = "events"
    id = col(Integer, primary_key=True)
    app = col(String, ForeignKey("applications.id", ondelete="CASCADE"), index=True)
    at = col(Float, default=time.time)
    detail = col(LargeBinary)


def record(s: Session, a: Application, d: dict, action: str, reason):
    a.payload = pack(d)
    s.flush()
    s.add(
        Event(
            app=a.id,
            detail=pack(
                dict(action=action, stage=a.stage, score=a.score, reason=reason)
            ),
        )
    )


def remove(s, a):
    s.query(Event).filter_by(app=a.id).delete()
    s.delete(a)
