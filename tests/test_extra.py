import httpx
from fastapi.testclient import TestClient

from api import ai, main
from api.jobs import maintenance
from api.reports import safe


def test_provider(monkeypatch):
    monkeypatch.setenv("MODEL", "test")
    monkeypatch.setattr(ai, "provider", "local")

    def response(*args, **kwargs):
        return httpx.Response(
            200,
            request=httpx.Request("POST", "http://localhost"),
            json={
                "choices": [{"message": {"content": '{"score":83,"reason":"clear"}'}}]
            },
        )

    monkeypatch.setattr(httpx, "post", response)
    assert ai.ask(ai.Mark, "swe", "Grade", {}).score == 83


def test_retention_and_consent():
    with TestClient(main.app) as c:
        file = ("bad.pdf", b"broken")
        assert (
            c.post(
                "/api/apply",
                files={"files": file},
                data={"role": "data", "consent": "false"},
            ).status_code
            == 409
        )
        r = c.post(
            "/api/apply",
            files={"files": file},
            data={"role": "data", "consent": "true"},
        ).json()[0]
        with main.Session(main.engine) as s:
            a = s.get(main.App, r["id"])
            assert a.stage == "needs_input"
            a.created = 0
            s.commit()
        maintenance()
        with main.Session(main.engine) as s:
            assert s.get(main.App, r["id"]) is None
    assert safe("=1+1") == "'=1+1"


def test_ollama_validation(monkeypatch):
    import pytest

    from api import exam

    monkeypatch.setenv("MODEL", "example")
    monkeypatch.setenv("NO_JUDGE", "1")
    monkeypatch.setattr(ai, "provider", "ollama")

    def fake(url, **kwargs):
        assert url.endswith("/api/chat")
        assert "score" in kwargs["json"]["format"]["properties"]
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={"message": {"content": '{"score":110,"reason":"Invalid"}'}},
        )

    monkeypatch.setattr(ai.httpx, "post", fake)
    e = exam.generate("qa", "mid")
    assert len(e["items"]) == 2
    with pytest.raises(ai.ProviderError):
        exam.grade("qa", e, {"written": "Example"}, 0)
