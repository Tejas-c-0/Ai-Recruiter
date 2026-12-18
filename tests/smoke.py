"""Run against a fresh Compose stack with synthetic data only."""

import io
import time
from pathlib import Path

import httpx
from docx import Document


def smoke():
    key = next(
        line.split("=", 1)[1]
        for line in Path(".env").read_text().splitlines()
        if line.startswith("STAFF_KEY=")
    )
    staff = {"Authorization": "Bearer " + key}
    doc = Document()
    doc.add_paragraph("Smoke Test")
    doc.add_paragraph(
        "Built SQL dashboards in Excel Power BI Tableau Python pandas statistics"
    )
    doc.add_paragraph("BTech SQL analyst experience")
    f = io.BytesIO()
    doc.save(f)
    with httpx.Client(base_url="http://127.0.0.1:8000/api/", timeout=90) as c:
        for _ in range(60):
            try:
                if c.get("config").is_success:
                    break
            except httpx.TransportError:
                pass
            time.sleep(2)
        r = (
            c.post(
                "apply",
                files={"files": ("check.docx", f.getvalue())},
                data={"role": "data", "consent": "true"},
            )
            .raise_for_status()
            .json()[0]
        )
        me = "me/" + r["id"]
        h = {"X-Token": r["token"]}
        try:
            for _ in range(60):
                status = c.get(me, headers=h).raise_for_status().json()
                if status["stage"] != "queued":
                    break
                time.sleep(1)
            assert status["stage"] == "test"
            c.post(me, headers=h, json={"action": "start"}).raise_for_status()
            e = (
                c.get("staff/" + r["id"], headers=staff)
                .raise_for_status()
                .json()["details"]["exam"]
            )
            answers = {
                "mcq": e["key"],
                "written": e["rubric"],
                "code": "def solve(x):\n y=[v for v in x if v is not None]\n return sum(y)/len(y) if y else 0",
            }
            status = (
                c.post(me, headers=h, json=dict(action="submit", answers=answers))
                .raise_for_status()
                .json()
            )
            assert status["test"] == 100 and status["stage"] == "interview"
        finally:
            c.post(me, headers=h, json={"action": "delete"}).raise_for_status()


if __name__ == "__main__":
    smoke()
