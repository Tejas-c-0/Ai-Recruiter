"""Create fresh local credentials once and launch the development stack."""

import argparse
import base64
import os
import secrets
import shutil
import subprocess
import sys
from pathlib import Path


def init():
    env = Path(".env")
    if not env.exists():
        with env.open("x") as out:
            out.write(Path(".env.example").read_text() + "\n")
            for name in ("DATA_KEY", "RUN_KEY"):
                out.write(
                    name
                    + "="
                    + base64.urlsafe_b64encode(secrets.token_bytes(32)).decode()
                    + "\n"
                )
            for name in ("POSTGRES_PASSWORD", "STAFF_KEY"):
                out.write(name + "=" + secrets.token_hex(32) + "\n")
        env.chmod(0o600)


def run(*args):
    subprocess.run(args, check=True)


def local_start():
    """Keep dependencies, caches and demo data on the checkout drive."""
    root = Path(".local").resolve()
    tmp = root / "tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    os.environ.update(
        TMP=str(tmp),
        TEMP=str(tmp),
        TMPDIR=str(tmp),
        UV_CACHE_DIR=str(root / "uv"),
        PIP_CACHE_DIR=str(root / "pip"),
        npm_config_cache=str(root / "npm"),
    )
    npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
    if not npm or not shutil.which("node"):
        sys.exit(
            "Local mode requires Node.js and npm. Install Node.js LTS and reopen the terminal."
        )
    venv = root / "venv"
    py = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    requirements = Path("requirements.txt")
    stamp = root / "installed.txt"
    uv = shutil.which("uv")
    if (
        not py.exists()
        or not stamp.exists()
        or stamp.read_bytes() != requirements.read_bytes()
    ):
        print("Setting up the Python environment in .local ...", flush=True)
        if not py.exists():
            if uv:
                run(uv, "venv", venv, "--python", sys.executable)
            else:
                run(sys.executable, "-m", "venv", venv)
        if uv:
            run(uv, "pip", "install", "--python", py, "-r", requirements)
        else:
            run(py, "-m", "ensurepip")
            run(py, "-m", "pip", "install", "-r", requirements)
        stamp.write_bytes(requirements.read_bytes())
    lock = Path("web/package-lock.json")
    marker = root / "npm-lock.json"
    if (
        not Path("web/node_modules/esbuild").exists()
        or not marker.exists()
        or marker.read_bytes() != lock.read_bytes()
    ):
        run(npm, "--prefix", "web", "ci")
        marker.write_bytes(lock.read_bytes())
    run(npm, "--prefix", "web", "run", "build")
    # Only copy the supported service settings from this checkout.
    values = {}
    for line in Path(".env").read_text(encoding="utf-8-sig").splitlines():
        name, _, value = line.partition("=")
        if name in (
            "DATA_KEY",
            "STAFF_KEY",
            "RETENTION_DAYS",
            "RESUME_PASS",
            "TEST_PASS",
            "INTERVIEW_PASS",
            "MINUTES",
            "MODEL",
            "MODEL_URL",
            "MODEL_KEY",
            "PROVIDER",
            "QUESTION_SOURCE",
            "SMTP_HOST",
            "SMTP_PORT",
            "SMTP_FROM",
            "SMTP_USER",
            "SMTP_PASSWORD",
            "SMTP_SECURITY",
            "PUBLIC_URL",
        ):
            values[name] = value.strip().strip(chr(34) + chr(39))
    if not all(values.get(k) for k in ("DATA_KEY", "STAFF_KEY")):
        sys.exit(
            "Missing DATA_KEY or STAFF_KEY in .env. Restore the original keys before starting."
        )
    os.environ.update(values)
    os.environ.update(
        LOCAL="1",
        NO_JUDGE="1",
        PROVIDER=values.get("PROVIDER", "offline"),
        EMBED_MODEL="",
        DATABASE_URL="sqlite:///.local/practice.db",
    )
    print(
        f"Relay at http://127.0.0.1:8000 (SQLite, {os.environ['PROVIDER']}, no code execution). Ctrl+C stops the server.",
        flush=True,
    )
    run(py, "-m", "uvicorn", "api.main:app", "--host", "127.0.0.1", "--port", "8000")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--local",
        action="store_true",
        help="Run with SQLite and configured grading without Docker",
    )
    mode.add_argument("--docker", action="store_true", help="Require Docker Compose")
    args = parser.parse_args()
    os.chdir(Path(__file__).resolve().parent)
    init()
    docker = shutil.which("docker")
    if args.docker and not docker:
        sys.exit(
            "Docker CLI missing. Install Docker Desktop or run python start.py --local."
        )
    if args.local or not docker:
        if not args.local:
            print("Docker CLI not found. Starting local practice instead.", flush=True)
        local_start()
    else:
        run(docker, "compose", "up", "--build")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except (OSError, subprocess.CalledProcessError) as exc:
        sys.exit(
            f"Startup failed: {exc}. For Docker errors, start Docker Desktop or try python start.py --local."
        )
