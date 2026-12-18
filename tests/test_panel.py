import time
from datetime import datetime, timezone

from fastapi.testclient import TestClient

from api import main
from tests.test_flow import staff


def test_panel(monkeypatch):
    with TestClient(main.app) as c:
        with main.Session(main.engine) as s:
            a = main.App(
                stage="recommended", role="qa", score=81, token=main.digest("candidate")
            )
            s.add(a)
            main.record(s, a, {"interview": 81}, "test", "recommended")
            s.commit()
            id = a.id
        url = "/api/staff/" + id
        me = "/api/me/" + id
        h = {"X-Token": "candidate"}

        def read():
            return c.get(me, headers=h).json()

        now = time.time()

        def invite(offset, headers=staff):
            return c.post(
                url + "/panel",
                headers=headers,
                json=dict(
                    when=datetime.fromtimestamp(now + offset, timezone.utc).isoformat(),
                    location="Room 2",
                ),
            )

        assert invite(60, h).status_code == 403
        assert invite(-3600).status_code == 409
        assert invite(3600).json()["stage"] == "panel"

        def respond(op, slot):
            return c.post(me, headers=h, json=dict(action=op, slot=slot))

        first = read()["panel"]["slot"]
        assert respond("reschedule", first).json()["panel_status"] == "reschedule"
        assert invite(7200).status_code == 200
        assert respond("confirm", first).status_code == 409
        slot = read()["panel"]["slot"]
        assert respond("confirm", slot).json()["panel_status"] == "confirmed"

        def complete():
            return c.post(
                url + "/feedback",
                headers=staff,
                json=dict(rating=4, notes="private staff observations", slot=slot),
            )

        assert complete().status_code == 409
        monkeypatch.setattr(main.time, "time", lambda: now + 7300)
        assert complete().json()["stage"] == "finalist"
        assert "private staff observations" not in c.get(me, headers=h).text
        assert (
            c.get(url, headers=staff).json()["details"]["panel_feedback"]["rating"] == 4
        )
        assert complete().status_code == 409
        assert (
            c.post(
                url, headers=staff, json=dict(decision="hire", reason="Panel completed")
            ).json()["stage"]
            == "hired"
        )
        c.post(me, headers=h, json=dict(action="delete"))
