"""Run with python -m tests.load. Temporary SQLite, in-process HTTP and screening."""

import os
import secrets
import tempfile
import time

from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from fpdf import FPDF


def run(n):
    with tempfile.TemporaryDirectory() as tmp:
        key = secrets.token_hex()
        os.environ.update(
            LOCAL="1",
            STAFF_KEY=key,
            DATA_KEY=Fernet.generate_key().decode(),
            DATABASE_URL="sqlite:///" + tmp + "/bench.db",
            PROVIDER="offline",
            EMBED_MODEL="",
        )
        from sqlalchemy import event

        from api.main import App, Session, app, engine

        @event.listens_for(engine, "connect")
        def configure(conn, _):
            conn.execute("PRAGMA synchronous=OFF")

        pdf = FPDF()
        pdf.add_page()
        pdf.set_font("Helvetica", size=11)
        pdf.multi_cell(
            0,
            6,
            "Applicant\nBuilt SQL dashboards using Excel Power BI Tableau statistics Python pandas\nSQL analyst experience\nBTech",
        )
        raw = bytes(pdf.output())
        start = time.monotonic()
        with TestClient(app) as c:
            for i in range(0, n, 25):
                r = c.post(
                    "/api/apply",
                    data=dict(role="data", consent=True),
                    headers={"Authorization": "Bearer " + key},
                    files=[
                        ("files", (str(j) + ".pdf", raw))
                        for j in range(i, min(n, i + 25))
                    ],
                )
                r.raise_for_status()
                if i % 1000 == 0:
                    print(i, time.monotonic() - start, flush=True)
            with Session(engine) as s:
                assert s.query(App).filter_by(stage="test").count() == n
        engine.dispose()
        print(n, round(time.monotonic() - start, 2))


if __name__ == "__main__":
    run(10000)
