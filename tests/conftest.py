import os
import tempfile

from cryptography.fernet import Fernet

tmp = tempfile.TemporaryDirectory()
os.environ.update(
    DATA_KEY=Fernet.generate_key().decode(),
    DATABASE_URL="sqlite:///" + tmp.name + "/test.db",
    STAFF_KEY="test-only",
    LOCAL="1",
    PROVIDER="offline",
    SMTP_HOST="",
    SMTP_FROM="",
    SMTP_USER="",
    SMTP_PASSWORD="",
    SMTP_SECURITY="starttls",
    SMTP_PORT="587",
    PUBLIC_URL="",
    NO_JUDGE="0",
)


def pytest_sessionfinish(session, exitstatus):
    from api.db import engine

    engine.dispose()
