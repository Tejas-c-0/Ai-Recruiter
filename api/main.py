"""Candidate capabilities and staff-only reporting API."""

import os
import secrets
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

from fastapi import (
    Depends,
    FastAPI,
    Form,
    Header,
    HTTPException,
    Query,
    Response,
    UploadFile,
)
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import AwareDatetime, BaseModel, Field, StringConstraints
from sqlalchemy import select
from sqlalchemy.orm.exc import StaleDataError

from . import ai, exam, interview, invitations
from .db import Application as App
from .db import Base, Event, Session, cipher, digest, engine, record, remove, unpack
from .jobs import days, local, screen
from .policy import advance, limits, next_stage
from .resume import extract, matches, parse, roles

staff_key = os.environ["STAFF_KEY"]
if not staff_key:
    raise RuntimeError("Set STAFF_KEY")


@asynccontextmanager
async def lifespan(app):
    Base.metadata.create_all(engine)
    if local and os.getenv("NO_JUDGE") == "1":
        from .jobs import maintenance

        maintenance()
    yield


app = FastAPI(title="Relay", lifespan=lifespan)


@app.exception_handler(ai.ProviderError)
async def service_error(request, exc):
    return JSONResponse({"detail": str(exc) + " Please retry."}, 503)


@app.exception_handler(StaleDataError)
async def conflict(request, exc):
    return JSONResponse({"detail": "Record changed. Refresh."}, 409)


@app.middleware("http")
async def privacy(request, call_next):
    response = await call_next(request)
    response.headers.update(
        {
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
            "X-Frame-Options": "DENY",
        }
    )
    return response


def session():
    with Session(engine, expire_on_commit=False) as s:
        yield s


def staff(authorization: str = Header("")):
    if not secrets.compare_digest(
        authorization.encode(), ("Bearer " + staff_key).encode()
    ):
        raise HTTPException(403, "Invalid staff key")


def check(ok, msg="Invalid stage"):
    if not ok:
        raise HTTPException(409, msg)


def load(s, id, token=None):
    a = s.get(App, id)
    if (
        not a
        or (token is not None and not secrets.compare_digest(a.token, digest(token)))
        or a.created < time.time() - days * 86400
    ):
        raise HTTPException(404, "Application unavailable")
    return a, unpack(a.payload)


def read(file):
    data = file.file.read(5000001)
    if not 0 < len(data) <= 5000000 or not file.filename.lower().endswith(
        (".pdf", ".docx")
    ):
        raise HTTPException(422, "PDF or DOCX up to 5 MB required")
    return data


@app.get("/api/config")
def config():
    return dict(
        roles=roles,
        provider=ai.provider,
        model=ai.identity()["model"],
        email_mode=invitations.mode(),
        days=days,
        limits=limits,
        practice_only=exam.practice_only(),
    )


@app.post("/api/match")
def match(file: UploadFile, consent: bool = Form()):
    check(consent, "Consent required")
    raw = read(file)
    try:
        return matches(parse(extract(raw)))
    except Exception:
        raise HTTPException(422, "Cannot read or match this file")


@app.post("/api/apply")
def apply(
    files: list[UploadFile],
    role: str = Form(),
    consent: bool = Form(),
    authorization: str = Header(""),
    s: Session = Depends(session),
):
    check(
        consent and role in roles and 1 <= len(files) <= 25,
        "Consent, role and 1–25 files required",
    )
    if len(files) > 1 or authorization:
        staff(authorization)
    receipts = []
    for file in files:
        token = secrets.token_urlsafe(32)
        a = App(role=role, resume=cipher.encrypt(read(file)), token=digest(token))
        s.add(a)
        record(
            s,
            a,
            {"consent_provider": ai.provider},
            "consent",
            dict(
                source="staff attestation" if authorization else "candidate",
                retention=days,
                provider=ai.provider,
            ),
        )
        receipts.append(dict(id=a.id, token=token, file=file.filename))
    s.commit()
    for receipt in receipts:
        if local:
            screen(receipt["id"])
        else:
            try:
                screen.apply_async(args=[receipt["id"]], retry=False)
            except Exception:
                break
    return receipts


def summary(a, d):
    p = d.get("profile", {})
    return dict(
        id=a.id,
        stage=a.stage,
        score=a.score,
        role=a.role,
        name=p.get("name", "Pending"),
        resume=d.get("match", {}).get("score"),
        test=d.get("test", {}).get("score"),
        interview=d.get("interview"),
        reason=d.get("reason"),
        review=d.get("review", False),
        panel_time=d.get("panel", {}).get("when"),
        panel_status=d.get("panel", {}).get("status"),
    )


def view(a, d):
    e = d.get("exam", {})
    return dict(
        summary(a, d),
        match=d.get("match"),
        question=d.get("question") if a.stage == "interview" else None,
        panel=d.get("panel") if a.stage == "panel" else None,
        exam={k: e[k] for k in ("items", "deadline") if k in e}
        if a.stage == "test"
        else None,
    )


@app.get("/api/me/{id}")
def status(id: str, x_token: str = Header(), s: Session = Depends(session)):
    return view(*load(s, id, x_token))


class Action(BaseModel):
    slot: str = ""
    action: Literal[
        "confirm",
        "reschedule",
        "start",
        "switch",
        "submit",
        "answer",
        "review",
        "delete",
    ]
    answers: dict[str, str] = Field(default_factory=dict, max_length=3)
    text: str = Field(default="", max_length=4000)
    question: str = ""


def judge(task, code):
    if not code.strip():
        return 0
    if local:
        from .runner import run_cases

        return run_cases(task, code)
    from cryptography.fernet import Fernet

    from .worker import worker

    encrypted = Fernet(os.environ["RUN_KEY"].encode()).encrypt(code.encode()).decode()
    return worker.send_task("evaluate", args=[task, encrypted], expires=120).get(
        timeout=75
    )


@app.post("/api/me/{id}")
def act(id: str, body: Action, x_token: str = Header(), s: Session = Depends(session)):
    a, d = load(s, id, x_token)
    op = body.action
    if op in ("start", "submit", "answer"):
        check(
            d.get("consent_provider", "offline") == ai.provider,
            "Grading provider changed. Please reapply with current consent.",
        )
        if op != "start" and d.get("exam", {}).get("grader"):
            check(
                d["exam"]["grader"] == ai.identity(),
                "Grader changed during assessment. Contact the hiring team.",
            )
    detail = op
    if op == "delete":
        remove(s, a)
        s.commit()
        return {"deleted": True}
    if op in ("confirm", "reschedule"):
        check(a.stage == "panel")
        panel = d["panel"]
        check(
            body.slot == panel["slot"], "Interview changed. Refresh before responding."
        )
        check(panel["status"] in ("invited", "confirmed"))
        if op == "confirm":
            check(
                panel["status"] == "invited" and panel["timestamp"] > time.time(),
                "This invitation has expired. Request a new time.",
            )
        panel["status"] = "confirmed" if op == "confirm" else "reschedule"
        detail = panel.copy()
    elif op == "review":
        check(
            a.stage in ("rejected", "needs_input", "declined") and not d.get("review")
        )
        a.review = d["review"] = True
    elif op == "start":
        check(a.stage == "test" and "exam" not in d)
        y = d["profile"]["years"]
        d["exam"] = exam.generate(
            a.role, "senior" if y >= 5 else "mid" if y >= 2 else "fresher"
        )
    elif op in ("submit", "switch"):
        check(a.stage == "test" and "exam" in d)
        e = d["exam"]
        if time.time() > e["deadline"]:
            advance(a, d, "test", 0)
            a.stage = "rejected"
            d["reason"] = detail = "Assessment time expired"
        elif op == "switch":
            check(len(e["switches"]) < 200)
            e["switches"].append(time.time())
        else:
            check(
                all(
                    k in ("written", "mcq", "code") and len(v) <= 8000
                    for k, v in body.answers.items()
                ),
                "Invalid answer",
            )
            try:
                if e.get("practice_only") or exam.practice_only():
                    if not e.get("practice_only") or body.answers.get("code"):
                        raise ValueError("Coding disabled")
                    passed = 0
                else:
                    passed = judge(e["task"], body.answers.get("code", ""))
            except Exception:
                raise HTTPException(503, "Code runner unavailable. No grade recorded.")
            body.answers["written"] = interview.clean(
                body.answers.get("written", ""), d["profile"]
            )
            d["answers"] = body.answers
            detail = d["test"] = exam.grade(a.role, e, body.answers, passed)
            advance(a, d, "test", detail["score"])
            if a.stage == "interview":
                interview.step(a.role, d)
    else:
        check(
            a.stage == "interview"
            and body.text.strip()
            and body.question == d.get("question")
        )
        if interview.step(a.role, d, body.text):
            advance(a, d, "interview", d["interview"])
        detail = d["transcript"][-1]
    record(s, a, d, op, detail)
    s.commit()
    return view(a, d)


auth = [Depends(staff)]


@app.get("/api/staff", dependencies=auth)
def listing(
    role: str = "",
    stage: str = "",
    minimum: int = 0,
    offset: int = Query(0, ge=0),
    format: Literal["json", "csv", "xlsx", "pdf", "labels"] = "json",
    s: Session = Depends(session),
):
    stmt = (
        select(App)
        .where(App.created >= time.time() - days * 86400, App.score >= minimum)
        .order_by(App.score.desc(), App.id)
    )
    if role:
        stmt = stmt.where(App.role == role)
    if stage == "review":
        stmt = stmt.where(App.review.is_(True))
    elif stage:
        stmt = stmt.where(App.stage == stage)
    if format == "json":
        return [
            summary(a, unpack(a.payload))
            for a in s.scalars(stmt.offset(offset).limit(51))
        ]
    from .reports import export

    return export(
        format,
        (
            summary(a, unpack(a.payload))
            for a in s.scalars(stmt.execution_options(yield_per=100))
        ),
    )


@app.post("/api/staff/check/grader", dependencies=auth)
def check_grader():
    check(ai.provider != "offline", "Choose a live provider in .env first.")
    start = time.monotonic()
    ai.ask(
        ai.Mark,
        "qa",
        "Check this synthetic answer. Give a 0-100 score and a brief reason.",
        {
            "question": "Why isolate a test?",
            "answer": "To prevent prior runs from changing the outcome.",
        },
    )
    return dict(**ai.identity(), seconds=round(time.monotonic() - start, 1))


@app.get("/api/staff/{id}", dependencies=auth)
def report(id: str, s: Session = Depends(session)):
    a, d = load(s, id)
    return dict(
        summary(a, d),
        details=d,
        history=[
            dict(at=e.at, **unpack(e.detail))
            for e in s.scalars(select(Event).filter_by(app=id).order_by(Event.id))
        ],
    )


class Invitation(BaseModel):
    recipient: str | None = Field(default=None, max_length=254)
    when: AwareDatetime
    location: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)
    ]
    minutes: Literal[15, 30, 45, 60, 90] = 30


class Feedback(BaseModel):
    slot: str
    rating: int = Field(ge=1, le=5)
    notes: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=3, max_length=2000)
    ]


@app.post("/api/staff/{id}/panel", dependencies=auth)
def invite(id: str, b: Invitation, s: Session = Depends(session)):
    """Invite or replace a slot. Candidate actions reference the precise invitation."""
    a, d = load(s, id)
    check(a.stage in ("recommended", "panel"))
    ts = b.when.timestamp()
    check(time.time() < ts, "Select a future interview time.")
    check(
        ts + b.minutes * 60 < a.created + days * 86400,
        "Interview exceeds application retention.",
    )
    previous = d.get("panel", {})
    addresses = list(
        dict.fromkeys(
            v for v in d.get("profile", {}).get("email", []) if invitations.valid(v)
        )
    )
    recipient = (
        b.recipient.strip()
        if b.recipient is not None
        else (addresses[0] if len(addresses) == 1 else "")
    )
    check(
        not recipient or invitations.valid(recipient),
        "Enter a single valid email address.",
    )
    panel = dict(
        uid=previous.get("uid", secrets.token_hex(16)),
        sequence=previous.get("sequence", -1) + 1,
        slot=secrets.token_hex(12),
        when=b.when.isoformat(),
        timestamp=ts,
        minutes=b.minutes,
        location=b.location,
        status="invited",
    )
    a.stage = "panel"
    d.update(panel=panel, reason="The hiring team has invited you to a live interview.")
    d["delivery"] = invitations.prepare(recipient, panel)
    record(s, a, d, "staff scheduled panel", panel)
    s.commit()
    return send_invite(s, a, d)


def send_invite(s, a, d):
    """Publish first. A mail failure must not undo an invitation."""
    mail = d["delivery"]
    if not mail["to"]:
        return dict(summary(a, d), delivery=mail["status"])
    invitations.deliver(a.role, d["panel"], mail)
    record(s, a, d, "invitation email", mail)
    s.commit()
    return dict(summary(a, d), delivery=mail["status"])


@app.get("/api/staff/{id}/invitation.eml", dependencies=auth)
def preview(id: str, s: Session = Depends(session)):
    a, d = load(s, id)
    check(a.stage == "panel" and d.get("delivery", {}).get("to"))
    msg = invitations.message(a.role, d["panel"], d["delivery"])
    return Response(
        msg.as_bytes(),
        media_type="message/rfc822",
        headers={"Content-Disposition": "attachment; filename=interview.eml"},
    )


class Retry(BaseModel):
    slot: str


@app.post("/api/staff/{id}/retry-email", dependencies=auth)
def retry_email(id: str, b: Retry, s: Session = Depends(session)):
    a, d = load(s, id)
    check(a.stage == "panel" and d["panel"]["slot"] == b.slot)
    check(d["panel"]["timestamp"] > time.time() and d["panel"]["status"] == "invited")
    mail = d.get("delivery", {})
    check(
        mail.get("status") in ("failed", "preview", "misconfigured")
        and invitations.mode() == "smtp",
        "Check email settings or refresh.",
    )
    mail["status"] = "pending"
    record(s, a, d, "retry invitation", b.slot)
    s.commit()
    return send_invite(s, a, d)


@app.post("/api/staff/{id}/feedback", dependencies=auth)
def feedback(id: str, b: Feedback, s: Session = Depends(session)):
    a, d = load(s, id)
    check(a.stage == "panel")
    panel = d["panel"]
    check(
        panel["slot"] == b.slot and panel["status"] != "reschedule",
        "Refresh the invitation first.",
    )
    check(time.time() >= panel["timestamp"], "The interview has not started yet.")
    panel["status"] = "completed"
    d["panel_feedback"] = b.model_dump()
    a.stage = "finalist"
    d["reason"] = "Live interview complete. Awaiting the hiring team's decision."
    record(s, a, d, "staff completed panel", d["panel_feedback"])
    s.commit()
    return summary(a, d)


class Decision(BaseModel):
    decision: Literal["override", "hire", "decline", "retry"]
    reason: str = Field(min_length=3, max_length=500)


@app.post("/api/staff/{id}", dependencies=auth)
def decide(id: str, b: Decision, s: Session = Depends(session)):
    a, d = load(s, id)
    if b.decision == "retry":
        check(a.stage == "needs_input")
        a.stage = "queued"
    elif b.decision == "override":
        check(a.stage == "rejected")
        a.stage = next_stage[d["round"]]
        if a.stage == "interview":
            check(
                d.get("consent_provider", "offline") == ai.provider,
                "Provider changed since consent.",
            )
            d.setdefault("answers", {})
            d.setdefault("test", dict(score=0, parts={}))
            interview.step(a.role, d)
    else:
        check(a.stage != "queued")
        a.stage = "hired" if b.decision == "hire" else "declined"
    a.review = False
    d.update(review=False, reason=b.reason)
    record(s, a, d, "staff " + b.decision, b.reason)
    s.commit()
    if a.stage == "queued":
        if local:
            screen(id)
        else:
            screen.delay(id)
    return summary(a, d)


if Path("web/dist").exists():
    app.mount("/", StaticFiles(directory="web/dist", html=True))
