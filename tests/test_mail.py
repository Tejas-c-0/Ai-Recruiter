"""Synthetic applications only. The TLS listener never forwards messages."""

import socket
import ssl
import threading
import time
from datetime import datetime, timedelta, timezone
from email import policy
from email.parser import BytesParser

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from api import invitations as mail
from api import main
from tests.test_flow import staff


def test_automatic_invite_and_retry(monkeypatch):
    with TestClient(main.app) as c:
        with main.Session(main.engine) as s:
            a = main.App(
                stage="recommended",
                role="frontend",
                score=85,
                token=main.digest("private-credential"),
            )
            s.add(a)
            main.record(
                s,
                a,
                {"profile": {"email": ["demo@example.org"]}},
                "test",
                "recommended",
            )
            s.commit()
            id = a.id
        path = "/api/staff/" + id

        def schedule(**kw):
            return c.post(
                path + "/panel",
                headers=staff,
                json=dict(
                    when=datetime.fromtimestamp(
                        time.time() + 3600, timezone.utc
                    ).isoformat(),
                    location="Room 5",
                    **kw,
                ),
            )

        assert (
            schedule(recipient="a@example.org\nBcc: b@example.org").status_code == 409
        )
        assert schedule().json()["delivery"] == "preview"
        assert c.get(path + "/invitation.eml").status_code == 403
        raw = c.get(path + "/invitation.eml", headers=staff).content
        assert b"private-credential" not in raw
        msg = BytesParser(policy=policy.default).parsebytes(raw)
        assert msg["To"] == "demo@example.org"
        assert b"BEGIN:VEVENT" in next(msg.iter_attachments()).get_payload(decode=True)
        monkeypatch.setenv("SMTP_HOST", "localhost")
        monkeypatch.setenv("SMTP_FROM", "hr@example.org")
        monkeypatch.setattr(
            mail.smtplib, "SMTP", lambda *a, **kw: (_ for _ in ()).throw(OSError())
        )
        assert schedule().json()["delivery"] == "failed"
        data = c.get(path, headers=staff).json()["details"]
        assert data["panel"]["sequence"] == 1
        slot = data["panel"]["slot"]
        assert (
            c.post(
                path + "/retry-email", headers=staff, json={"slot": "old"}
            ).status_code
            == 409
        )

        def accept(role, panel, delivery):
            delivery.update(status="accepted")

        monkeypatch.setattr(mail, "deliver", accept)

        def retry():
            return c.post(path + "/retry-email", headers=staff, json={"slot": slot})

        assert retry().json()["delivery"] == "accepted"
        assert retry().status_code == 409
        c.post(
            "/api/me/" + id,
            headers={"X-Token": "private-credential"},
            json={"action": "delete"},
        )


def test_smtp_tls_loopback(tmp_path, monkeypatch):
    now = datetime.now(timezone.utc)
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "localhost")])
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(1)
        .not_valid_before(now - timedelta(minutes=5))
        .not_valid_after(now + timedelta(hours=1))
        .add_extension(
            x509.SubjectAlternativeName([x509.DNSName("localhost")]), critical=False
        )
        .sign(key, hashes.SHA256())
    )
    pem = tmp_path / "cert.pem"
    pem.write_bytes(
        cert.public_bytes(serialization.Encoding.PEM)
        + key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )
    server = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    server.load_cert_chain(pem)
    client = ssl.create_default_context(
        cadata=cert.public_bytes(serialization.Encoding.PEM).decode()
    )
    monkeypatch.setattr(mail.ssl, "create_default_context", lambda: client)
    inbox = []
    with socket.create_server(("127.0.0.1", 0)) as sock:
        sock.settimeout(8)

        def receive():
            with server.wrap_socket(sock.accept()[0], server_side=True) as conn:
                conn.settimeout(8)
                stream = conn.makefile("rb")
                conn.sendall(b"220 localhost ready\r\n")
                while line := stream.readline():
                    if line.startswith(b"quit"):
                        conn.sendall(b"221 bye\r\n")
                        break
                    if line.startswith(b"data"):
                        conn.sendall(b"354 mail\r\n")
                        for data in stream:
                            if data == b".\r\n":
                                break
                            inbox.append(data)
                    conn.sendall(b"250 ok\r\n")

        for k, v in dict(
            SMTP_HOST="localhost",
            SMTP_PORT=str(sock.getsockname()[1]),
            SMTP_FROM="staff@example.org",
            SMTP_SECURITY="ssl",
        ).items():
            monkeypatch.setenv(k, v)
        thread = threading.Thread(target=receive, daemon=True)
        thread.start()
        panel = dict(
            slot="test", minutes=45, location="Demo", timestamp=time.time() + 3600
        )
        delivery = mail.prepare("demo@example.org", panel)
        mail.deliver("qa", panel, delivery)
        thread.join(10)
        assert delivery["status"] == "accepted"
        assert b"interview.ics" in b"".join(inbox)
