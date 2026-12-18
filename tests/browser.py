"""Optional Chrome regression. Build web first and pip install playwright."""

import os
import secrets
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx
from cryptography.fernet import Fernet
from playwright.sync_api import sync_playwright

from tests.test_resume import resume


def smoke():
    with tempfile.TemporaryDirectory() as tmp:
        key = secrets.token_hex()
        env = dict(
            os.environ,
            STAFF_KEY=key,
            LOCAL="1",
            DATA_KEY=Fernet.generate_key().decode(),
            PROVIDER="offline",
            EMBED_MODEL="",
            DATABASE_URL="sqlite:///" + str(Path(tmp) / "browser.db"),
        )
        url = "http://127.0.0.1:18722"
        proc = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "api.main:app", "--port", "18722"],
            env=env,
        )
        try:
            for _ in range(50):
                try:
                    if httpx.get(url + "/api/config").is_success:
                        break
                except httpx.TransportError:
                    pass
                time.sleep(0.2)
            if proc.poll() is not None:
                raise RuntimeError("Test server unavailable")
            with sync_playwright() as p:
                browser = p.chromium.launch(channel="chrome", headless=True)
                page = browser.new_page()
                page.goto(url)
                page.locator("input[type=file]").set_input_files(
                    dict(
                        name="example.docx",
                        mimeType="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                        buffer=resume(),
                    )
                )
                page.locator("input[type=checkbox]").check()
                page.get_by_text("Compare all roles").click()
                assert "Data Analyst" in page.locator(".match").first.inner_text()
                page.get_by_text("Submit application").click()
                page.get_by_text("Start test", exact=True).click()
                page.get_by_text("seconds remaining").wait_for()
                page.get_by_text("Recruiter", exact=True).click()
                page.locator("input[type=password]").fill(key)
                page.get_by_text("Sign in").click()
                page.locator("select[name=stage]").select_option("test")
                page.locator(".row").first.click()
                page.get_by_text("Evidence and history").wait_for()
                browser.close()
        finally:
            proc.terminate()
            proc.wait()
            if sys.platform == "win32":
                time.sleep(
                    1
                )  # Let the Windows venv launcher release child file handles.


if __name__ == "__main__":
    smoke()
