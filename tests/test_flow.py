from fastapi.testclient import TestClient

from api import main
from tests.test_resume import resume

staff = {"Authorization": "Bearer test-only"}


def test_pipeline(monkeypatch):
    monkeypatch.setattr(main, "judge", lambda task, code: 3)
    with TestClient(main.app) as c:
        f = ("example.docx", resume())
        assert (
            c.post("/api/match", files={"file": f}, data={"consent": "true"}).json()[0][
                "role"
            ]
            == "data"
        )
        r = c.post(
            "/api/apply", files={"files": f}, data={"role": "data", "consent": "true"}
        ).json()[0]
        me = "/api/me/" + r["id"]
        url = "/api/staff/" + r["id"]
        h = {"X-Token": r["token"]}
        assert c.get(url).status_code == 403
        assert c.get(me, headers={"X-Token": "wrong"}).status_code == 404

        def act(action, **kwargs):
            res = c.post(me, headers=h, json=dict(action=action, **kwargs))
            assert res.status_code == 200, res.text
            return res.json()

        assert "key" not in act("start")["exam"]
        act("switch")
        e = c.get(url, headers=staff).json()["details"]["exam"]
        result = act(
            "submit", answers={"mcq": e["key"], "written": e["rubric"], "code": "test"}
        )
        for _ in range(5):
            result = act(
                "answer", question=result["question"], text="worked on testing " * 13
            )
        assert result["stage"] == "recommended"
        assert (
            c.post(
                url, headers=staff, json=dict(decision="hire", reason="review complete")
            ).json()["stage"]
            == "hired"
        )
        for fmt in ["csv", "xlsx", "pdf", "labels"]:
            res = c.get("/api/staff?format=" + fmt, headers=staff)
            assert res.status_code == 200 and res.content
        act("delete")
        assert c.get(url, headers=staff).status_code == 404


def test_review():
    with TestClient(main.app) as c:
        r = c.post(
            "/api/apply",
            files={"files": ("test.docx", resume())},
            data={"role": "swe", "consent": "true"},
        ).json()[0]
        assert c.post(
            "/api/me/" + r["id"],
            headers={"X-Token": r["token"]},
            json={"action": "review"},
        ).json()["review"]
        assert (
            c.post(
                "/api/staff/" + r["id"],
                headers=staff,
                json=dict(decision="override", reason="transferable skills"),
            ).json()["stage"]
            == "test"
        )


def test_local_practice(monkeypatch):
    monkeypatch.setenv("NO_JUDGE", "1")

    def forbidden(*args):
        raise AssertionError("Practice mode must never call the code runner")

    monkeypatch.setattr(main, "judge", forbidden)
    with TestClient(main.app) as c:
        r = c.post(
            "/api/apply",
            files={"files": ("demo.docx", resume())},
            data={"role": "data", "consent": "true"},
        ).json()[0]
        path = "/api/me/" + r["id"]
        h = {"X-Token": r["token"]}
        exam = c.post(path, headers=h, json={"action": "start"}).json()["exam"]
        assert {item["id"] for item in exam["items"]} == {"mcq", "written"}
        e = c.get("/api/staff/" + r["id"], headers=staff).json()["details"]["exam"]
        result = c.post(
            path,
            headers=h,
            json={
                "action": "submit",
                "answers": {"mcq": e["key"], "written": e["rubric"]},
            },
        ).json()
        assert result["test"] == 100 and result["stage"] == "interview"
        c.post(path, headers=h, json={"action": "delete"})
