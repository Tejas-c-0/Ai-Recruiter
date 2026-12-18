"""Create fresh local credentials once and launch the development stack."""

import base64
import secrets
import subprocess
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


if __name__ == "__main__":
    init()
    subprocess.run(["docker", "compose", "up", "--build"], check=True)
